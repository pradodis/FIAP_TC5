"""
Semi-Anotador Assistido por YOLO (v2 — com Zoom & Pan)
========================================================

Usa o modelo YOLO treinado para PRÉ-ANOTAR diagramas reais, e permite
revisão/correção manual rápida via interface gráfica (OpenCV).

O modelo atual detecta ~30% dos componentes. Este script:
  1. Roda YOLO + OCR para gerar anotações iniciais automáticas
  2. Mostra cada imagem com as detecções pré-anotadas
  3. Permite CORRIGIR, REMOVER e ADICIONAR bounding boxes
  4. Salva no formato YOLO para treinamento direto

Features:
  • Zoom com scroll do mouse (até 8x)
  • Pan arrastando com botão direito
  • Minimap no canto inferior-direito
  • Coordenadas precisas independente do zoom
  • Fit-to-window automático ao abrir

Uso:
  python semi_annotator.py --input real_diagrams/
  python semi_annotator.py --input real_diagrams/ --output real_dataset/
  python semi_annotator.py --input real_diagrams/ --conf 0.20
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch

# PyTorch 2.6+ compatibility
try:
    original_load = torch.load
    def patched_load(f, *args, **kwargs):
        kwargs['weights_only'] = False
        return original_load(f, *args, **kwargs)
    torch.load = patched_load
except Exception:
    pass

from config import COMPONENT_CLASSES, get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)


# ══════════════════════════════════════════════════════════════════════
# Cores por classe (para visualização)
# ══════════════════════════════════════════════════════════════════════

def class_color(cls_id: int) -> Tuple[int, int, int]:
    """Cor BGR única para cada classe."""
    colors = [
        (0, 255, 0), (255, 0, 0), (0, 0, 255), (255, 255, 0),
        (255, 0, 255), (0, 255, 255), (128, 255, 0), (255, 128, 0),
        (128, 0, 255), (0, 128, 255), (255, 0, 128), (0, 255, 128),
        (200, 200, 0), (0, 200, 200), (200, 0, 200), (128, 128, 0),
        (0, 128, 128), (128, 0, 128), (100, 200, 100), (200, 100, 100),
        (100, 100, 200), (150, 150, 0), (0, 150, 150), (150, 0, 150),
        (180, 120, 60), (60, 180, 120), (120, 60, 180), (80, 80, 80),
    ]
    return colors[cls_id % len(colors)]


# ══════════════════════════════════════════════════════════════════════
# Anotação
# ══════════════════════════════════════════════════════════════════════

class Annotation:
    """Uma bounding box com classe."""
    def __init__(self, cls_id: int, x1: int, y1: int, x2: int, y2: int,
                 confidence: float = 1.0, source: str = "manual"):
        self.cls_id = cls_id
        self.x1 = min(x1, x2)
        self.y1 = min(y1, y2)
        self.x2 = max(x1, x2)
        self.y2 = max(y1, y2)
        self.confidence = confidence
        self.source = source  # "yolo", "manual", "corrected"

    @property
    def class_name(self) -> str:
        if 0 <= self.cls_id < len(COMPONENT_CLASSES):
            return COMPONENT_CLASSES[self.cls_id]
        return "unknown"

    def to_yolo(self, img_w: int, img_h: int) -> str:
        """Formato YOLO: cls xc yc w h (normalizado 0-1)."""
        xc = ((self.x1 + self.x2) / 2) / img_w
        yc = ((self.y1 + self.y2) / 2) / img_h
        bw = abs(self.x2 - self.x1) / img_w
        bh = abs(self.y2 - self.y1) / img_h
        return f"{self.cls_id} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}"


# ══════════════════════════════════════════════════════════════════════
# Viewport — gerencia zoom e pan
# ══════════════════════════════════════════════════════════════════════

class Viewport:
    """Viewport com zoom e pan sobre uma imagem grande.

    Converte entre coordenadas da tela (pixels na janela fixa) e
    coordenadas da imagem original. Mantém a precisão do mouse
    independente do nível de zoom.

    O truque: NÃO usamos cv2.WINDOW_NORMAL (que faz scaling interno
    e bagunça as coordenadas). Em vez disso, usamos WINDOW_AUTOSIZE
    e geramos nós mesmos um buffer exatamente do tamanho da janela,
    recortando e escalando a região visível da imagem.
    """

    def __init__(self, img_w: int, img_h: int,
                 win_w: int = 1600, win_h: int = 900):
        self.img_w = img_w
        self.img_h = img_h
        self.win_w = win_w
        self.win_h = win_h

        # Limites de zoom
        self.min_zoom = 0.05
        self.max_zoom = 10.0

        # Calcular zoom para fit-to-window
        self.fit_zoom = min(win_w / img_w, win_h / img_h)
        self.zoom = self.fit_zoom

        # Offset em pixels da imagem (canto top-left visível)
        self.offset_x = 0.0
        self.offset_y = 0.0

        # Centralizar
        self._center()

    def _center(self):
        """Centraliza a imagem na viewport."""
        visible_w = self.win_w / self.zoom
        visible_h = self.win_h / self.zoom
        self.offset_x = (self.img_w - visible_w) / 2.0
        self.offset_y = (self.img_h - visible_h) / 2.0

    def _clamp_offset(self):
        """Permite navegar um pouco além das bordas para conforto."""
        margin = 100  # pixels de margem extra
        visible_w = self.win_w / self.zoom
        visible_h = self.win_h / self.zoom
        self.offset_x = max(-margin, min(self.offset_x,
                                         self.img_w - visible_w + margin))
        self.offset_y = max(-margin, min(self.offset_y,
                                         self.img_h - visible_h + margin))

    def screen_to_image(self, sx: int, sy: int) -> Tuple[int, int]:
        """Converte coordenadas da tela → coordenadas da imagem."""
        ix = int(sx / self.zoom + self.offset_x)
        iy = int(sy / self.zoom + self.offset_y)
        return ix, iy

    def image_to_screen(self, ix: float, iy: float) -> Tuple[int, int]:
        """Converte coordenadas da imagem → coordenadas da tela."""
        sx = int((ix - self.offset_x) * self.zoom)
        sy = int((iy - self.offset_y) * self.zoom)
        return sx, sy

    def zoom_at(self, sx: int, sy: int, factor: float):
        """Zoom centrado no ponto do mouse (coordenadas de tela)."""
        # Onde o cursor aponta na imagem ANTES do zoom
        ix = sx / self.zoom + self.offset_x
        iy = sy / self.zoom + self.offset_y

        # Aplicar zoom com clamp
        new_zoom = max(self.min_zoom, min(self.zoom * factor, self.max_zoom))
        self.zoom = new_zoom

        # Reposicionar offset para manter o mesmo ponto da imagem sob o cursor
        self.offset_x = ix - sx / self.zoom
        self.offset_y = iy - sy / self.zoom
        self._clamp_offset()

    def pan(self, dx_screen: int, dy_screen: int):
        """Pan em pixels de tela."""
        self.offset_x -= dx_screen / self.zoom
        self.offset_y -= dy_screen / self.zoom
        self._clamp_offset()

    def fit_to_window(self):
        """Resetar zoom para caber na janela."""
        self.zoom = self.fit_zoom
        self._center()

    def render(self, img: np.ndarray) -> np.ndarray:
        """Renderiza a viewport: recorta a região visível e escala para
        o tamanho da janela. Retorna sempre (win_h, win_w, 3)."""
        canvas = np.full((self.win_h, self.win_w, 3), 40, dtype=np.uint8)

        # Região visível na imagem (float para precisão)
        src_x0 = self.offset_x
        src_y0 = self.offset_y
        src_x1 = src_x0 + self.win_w / self.zoom
        src_y1 = src_y0 + self.win_h / self.zoom

        # Clampar ao tamanho da imagem
        crop_x0 = max(0, int(src_x0))
        crop_y0 = max(0, int(src_y0))
        crop_x1 = min(self.img_w, int(np.ceil(src_x1)))
        crop_y1 = min(self.img_h, int(np.ceil(src_y1)))

        if crop_x0 >= crop_x1 or crop_y0 >= crop_y1:
            return canvas

        # Recortar
        crop = img[crop_y0:crop_y1, crop_x0:crop_x1]

        # Tamanho na tela
        out_w = max(1, int((crop_x1 - crop_x0) * self.zoom))
        out_h = max(1, int((crop_y1 - crop_y0) * self.zoom))

        # Interpolação adaptativa
        if self.zoom > 2.0:
            interp = cv2.INTER_NEAREST
        elif self.zoom > 1.0:
            interp = cv2.INTER_LINEAR
        else:
            interp = cv2.INTER_AREA

        resized = cv2.resize(crop, (out_w, out_h), interpolation=interp)

        # Posição na canvas (onde colar)
        dst_x = max(0, int((crop_x0 - src_x0) * self.zoom))
        dst_y = max(0, int((crop_y0 - src_y0) * self.zoom))

        # Colar com clipping
        paste_w = min(resized.shape[1], self.win_w - dst_x)
        paste_h = min(resized.shape[0], self.win_h - dst_y)

        if paste_w > 0 and paste_h > 0:
            canvas[dst_y:dst_y + paste_h,
                   dst_x:dst_x + paste_w] = resized[:paste_h, :paste_w]

        return canvas

    @property
    def zoom_percent(self) -> int:
        """Zoom relativo ao fit (100% = cabe na tela)."""
        return int(self.zoom / self.fit_zoom * 100)

    @property
    def absolute_zoom_percent(self) -> int:
        """Zoom absoluto (100% = 1 pixel imagem = 1 pixel tela)."""
        return int(self.zoom * 100)


# ══════════════════════════════════════════════════════════════════════
# Semi-Anotador
# ══════════════════════════════════════════════════════════════════════

class SemiAnnotator:
    """Anotador interativo assistido por YOLO com zoom e pan."""

    WIN_W = 1600
    WIN_H = 950

    def __init__(
        self,
        model_path: str,
        input_dir: str,
        output_dir: str,
        conf: float = 0.20,
        use_gpu: bool = True,
    ):
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.conf = conf
        self.use_gpu = use_gpu and torch.cuda.is_available()

        # Carregar modelo YOLO
        from ultralytics import YOLO
        self.model = YOLO(model_path)
        self.class_names = COMPONENT_CLASSES

        # Estado da UI
        self.annotations: List[Annotation] = []
        self.selected_idx: int = -1
        self.current_class: int = 0

        # Estado de interação com mouse
        self.drawing = False
        self.draw_start_img: Tuple[int, int] = (0, 0)  # em coords da IMAGEM
        self.draw_current_screen: Tuple[int, int] = (0, 0)
        self.panning = False
        self.pan_last: Tuple[int, int] = (0, 0)

        # Imagem e viewport
        self.img: Optional[np.ndarray] = None
        self.img_h: int = 0
        self.img_w: int = 0
        self.viewport: Optional[Viewport] = None

        # Progresso
        self.progress_file = self.output_dir / ".annotation_progress.json"

        # Flag para forçar redraw
        self._needs_redraw = True

    # ------------------------------------------------------------------
    # YOLO pre-annotation
    # ------------------------------------------------------------------

    def predict(self, image_path: str) -> List[Annotation]:
        """Roda YOLO e retorna anotações pré-geradas."""
        results = self.model.predict(
            source=image_path,
            conf=self.conf,
            iou=0.45,
            imgsz=832,
            verbose=False,
        )

        annotations = []
        if results and len(results) > 0:
            result = results[0]
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                cls_id = int(box.cls[0])
                conf_val = float(box.conf[0])
                annotations.append(Annotation(
                    cls_id=cls_id,
                    x1=int(x1), y1=int(y1),
                    x2=int(x2), y2=int(y2),
                    confidence=conf_val,
                    source="yolo",
                ))
        return annotations

    # ------------------------------------------------------------------
    # Renderização
    # ------------------------------------------------------------------

    def render_frame(self) -> np.ndarray:
        """Renderiza frame completo: imagem + anotações + HUD + minimap."""
        # Desenhar anotações sobre cópia da imagem (coordenadas originais)
        annotated = self.img.copy()
        self._draw_annotations_on(annotated)

        # Aplicar viewport (crop + zoom → buffer do tamanho da janela)
        canvas = self.viewport.render(annotated)

        # Desenhar retângulo de desenho ativo (em coords de tela)
        if self.drawing:
            color = class_color(self.current_class)
            sx1, sy1 = self.viewport.image_to_screen(*self.draw_start_img)
            sx2, sy2 = self.draw_current_screen
            cv2.rectangle(canvas, (sx1, sy1), (sx2, sy2), color, 2)
            cls_name = self.class_names[self.current_class]
            cv2.putText(canvas, cls_name,
                        (min(sx1, sx2) + 4, min(sy1, sy2) - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        # HUD e Minimap (desenhados na canvas/tela, não na imagem)
        self._draw_hud(canvas)
        self._draw_minimap(canvas)

        return canvas

    def _draw_annotations_on(self, img: np.ndarray):
        """Desenha todas as anotações na imagem (coordenadas originais)."""
        for i, ann in enumerate(self.annotations):
            color = class_color(ann.cls_id)
            thickness = 3 if i == self.selected_idx else 2

            if ann.source == "yolo" and ann.confidence < 0.40:
                self._draw_dashed_rect(img, (ann.x1, ann.y1),
                                       (ann.x2, ann.y2), color, thickness)
            else:
                cv2.rectangle(img, (ann.x1, ann.y1),
                              (ann.x2, ann.y2), color, thickness)

            # Highlight se selecionado
            if i == self.selected_idx:
                cv2.rectangle(img, (ann.x1 - 2, ann.y1 - 2),
                              (ann.x2 + 2, ann.y2 + 2), (255, 255, 255), 1)

            # Label
            label = f"[{i}] {ann.class_name}"
            if ann.source == "yolo":
                label += f" ({ann.confidence:.0%})"

            font_scale = 0.5
            font_thick = 1
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX,
                                          font_scale, font_thick)
            cv2.rectangle(img, (ann.x1, ann.y1 - th - 6),
                          (ann.x1 + tw + 4, ann.y1), color, -1)
            cv2.putText(img, label, (ann.x1 + 2, ann.y1 - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, font_scale,
                        (255, 255, 255), font_thick)

    def _draw_hud(self, canvas: np.ndarray):
        """Desenha HUD informativo no topo da tela."""
        hud_h = 72
        overlay = canvas[0:hud_h, :].copy()
        cv2.rectangle(overlay, (0, 0), (canvas.shape[1], hud_h), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.85, canvas[0:hud_h, :], 0.15, 0,
                        canvas[0:hud_h, :])

        # Linha 1 — estado
        cls_name = self.class_names[self.current_class]
        info = (f"Boxes: {len(self.annotations)}  |  "
                f"Classe: [{self.current_class}] {cls_name}  |  "
                f"Zoom: {self.viewport.zoom_percent}% "
                f"({self.viewport.absolute_zoom_percent}% abs)")
        if self.selected_idx >= 0 and self.selected_idx < len(self.annotations):
            sel = self.annotations[self.selected_idx]
            info += f"  |  Sel: [{self.selected_idx}] {sel.class_name}"
        cv2.putText(canvas, info, (10, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

        # Linha 2 — controles mouse
        line2 = ("[LClick+Drag] Box   [RClick+Drag] Pan   "
                 "[Scroll] Zoom   [D] Delete   [C] Class   [</>] Prev/Next class")
        cv2.putText(canvas, line2, (10, 44),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.40, (180, 180, 180), 1)

        # Linha 3 — controles teclado
        line3 = ("[S] Save+Next   [N] Skip   [A] Accept all   "
                 "[R] Reset   [F] Fit   [1] 100%   [Q] Quit")
        cv2.putText(canvas, line3, (10, 62),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.40, (180, 180, 180), 1)

    def _draw_minimap(self, canvas: np.ndarray):
        """Desenha minimap no canto inferior-direito."""
        mm_w, mm_h = 200, 150
        margin = 10
        x0 = canvas.shape[1] - mm_w - margin
        y0 = canvas.shape[0] - mm_h - margin

        # Thumbnail
        thumb = cv2.resize(self.img, (mm_w, mm_h), interpolation=cv2.INTER_AREA)
        thumb = (thumb * 0.5).astype(np.uint8)

        # Anotações no minimap
        sx = mm_w / self.img_w
        sy = mm_h / self.img_h
        for ann in self.annotations:
            color = class_color(ann.cls_id)
            pt1 = (int(ann.x1 * sx), int(ann.y1 * sy))
            pt2 = (int(ann.x2 * sx), int(ann.y2 * sy))
            cv2.rectangle(thumb, pt1, pt2, color, 1)

        # Retângulo da viewport (região visível)
        vp = self.viewport
        vx1 = int(max(0, vp.offset_x) * sx)
        vy1 = int(max(0, vp.offset_y) * sy)
        vw = int((vp.win_w / vp.zoom) * sx)
        vh = int((vp.win_h / vp.zoom) * sy)
        vx2 = min(mm_w - 1, vx1 + vw)
        vy2 = min(mm_h - 1, vy1 + vh)
        cv2.rectangle(thumb, (vx1, vy1), (vx2, vy2), (0, 255, 255), 2)

        # Borda
        cv2.rectangle(thumb, (0, 0), (mm_w - 1, mm_h - 1), (120, 120, 120), 1)

        # Colar
        canvas[y0:y0 + mm_h, x0:x0 + mm_w] = thumb

    @staticmethod
    def _draw_dashed_rect(img, pt1, pt2, color, thickness=2, dash_len=10):
        """Retângulo tracejado para detecções de baixa confiança."""
        x1, y1 = pt1
        x2, y2 = pt2
        edges = [
            ((x1, y1), (x2, y1)),   # top
            ((x1, y2), (x2, y2)),   # bottom
            ((x1, y1), (x1, y2)),   # left
            ((x2, y1), (x2, y2)),   # right
        ]
        for (xa, ya), (xb, yb) in edges:
            length = max(abs(xb - xa), abs(yb - ya))
            for s in range(0, length, dash_len * 2):
                e = min(s + dash_len, length)
                if xa == xb:  # vertical
                    cv2.line(img, (xa, min(ya, yb) + s),
                             (xa, min(ya, yb) + e), color, thickness)
                else:  # horizontal
                    cv2.line(img, (min(xa, xb) + s, ya),
                             (min(xa, xb) + e, ya), color, thickness)

    # ------------------------------------------------------------------
    # Mouse callback
    # ------------------------------------------------------------------

    def on_mouse(self, event: int, x: int, y: int, flags: int, param) -> None:
        """Callback do mouse — zoom, pan, e criação de boxes."""

        # ── Scroll = Zoom centrado no cursor ──
        if event == cv2.EVENT_MOUSEWHEEL:
            if flags > 0:
                self.viewport.zoom_at(x, y, 1.20)
            else:
                self.viewport.zoom_at(x, y, 1.0 / 1.20)
            self._needs_redraw = True
            return

        # ── Botão direito = Pan ──
        if event == cv2.EVENT_RBUTTONDOWN:
            self.panning = True
            self.pan_last = (x, y)
            return

        if event == cv2.EVENT_MOUSEMOVE and self.panning:
            dx = x - self.pan_last[0]
            dy = y - self.pan_last[1]
            self.viewport.pan(dx, dy)
            self.pan_last = (x, y)
            self._needs_redraw = True
            return

        if event == cv2.EVENT_RBUTTONUP:
            self.panning = False
            return

        # ── Botão esquerdo = Selecionar ou Desenhar box ──
        if event == cv2.EVENT_LBUTTONDOWN:
            ix, iy = self.viewport.screen_to_image(x, y)
            # Verificar se clicou em anotação existente
            clicked = self._find_annotation_at(ix, iy)
            if clicked >= 0:
                self.selected_idx = clicked
                self._needs_redraw = True
                return
            # Iniciar desenho de nova box
            self.drawing = True
            self.draw_start_img = (ix, iy)
            self.draw_current_screen = (x, y)
            return

        if event == cv2.EVENT_MOUSEMOVE and self.drawing:
            self.draw_current_screen = (x, y)
            self._needs_redraw = True
            return

        if event == cv2.EVENT_LBUTTONUP and self.drawing:
            self.drawing = False
            ix, iy = self.viewport.screen_to_image(x, y)

            # Tamanho mínimo: 10px na imagem original
            dx = abs(ix - self.draw_start_img[0])
            dy = abs(iy - self.draw_start_img[1])
            if dx > 10 and dy > 10:
                # Clampar às bordas
                x1 = max(0, min(self.draw_start_img[0], self.img_w))
                y1 = max(0, min(self.draw_start_img[1], self.img_h))
                x2 = max(0, min(ix, self.img_w))
                y2 = max(0, min(iy, self.img_h))

                ann = Annotation(
                    cls_id=self.current_class,
                    x1=x1, y1=y1, x2=x2, y2=y2,
                    source="manual",
                )
                self.annotations.append(ann)
                self.selected_idx = len(self.annotations) - 1
                print(f"  + [{self.selected_idx}] {ann.class_name} "
                      f"({ann.x1},{ann.y1})->({ann.x2},{ann.y2})")
            self._needs_redraw = True

    def _find_annotation_at(self, x: int, y: int) -> int:
        """Retorna índice da anotação sob o cursor (mais interna primeiro)."""
        best = -1
        best_area = float("inf")
        for i, ann in enumerate(self.annotations):
            if ann.x1 <= x <= ann.x2 and ann.y1 <= y <= ann.y2:
                area = (ann.x2 - ann.x1) * (ann.y2 - ann.y1)
                if area < best_area:
                    best_area = area
                    best = i
        return best

    # ------------------------------------------------------------------
    # Pipeline principal
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Executa o pipeline de semi-anotação."""
        exts = ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.bmp")
        files = []
        for ext in exts:
            files.extend(self.input_dir.glob(ext))
        files.sort()

        if not files:
            print(f"Nenhuma imagem em: {self.input_dir}")
            return

        done = self._load_progress()
        remaining = [f for f in files if f.name not in done]

        print()
        print("=" * 65)
        print("  SEMI-ANOTADOR ASSISTIDO POR YOLO  v2 (Zoom & Pan)")
        print("=" * 65)
        print(f"  Imagens:   {len(files)} total, {len(remaining)} restantes")
        print(f"  Modelo:    YOLO (conf >= {self.conf})")
        print(f"  Classes:   {len(self.class_names)}")
        print(f"  Janela:    {self.WIN_W}x{self.WIN_H} (fixa)")
        print(f"  Saida:     {self.output_dir}")
        print()
        print("  CONTROLES:")
        print("  ────────────────────────────────────────────────────────")
        print("  Mouse esq + drag   Desenhar bounding box")
        print("  Mouse dir + drag   PAN (arrastar imagem)")
        print("  Scroll do mouse    ZOOM in/out (centrado no cursor)")
        print("  Click em box       Selecionar box existente")
        print("  F                  Fit: resetar zoom (caber na tela)")
        print("  1                  Zoom 100% (1:1 pixel)")
        print("  D                  Deletar box selecionada")
        print("  C                  Mudar classe da box selecionada")
        print("  < ou ,             Classe anterior")
        print("  > ou .             Proxima classe")
        print("  A                  Aceitar todas deteccoes YOLO")
        print("  R                  Reset (remover todas)")
        print("  S                  Salvar e avancar")
        print("  N                  Pular (nao salvar)")
        print("  Q                  Sair")
        print("  ────────────────────────────────────────────────────────")
        print()

        for img_idx, img_path in enumerate(remaining):
            print(f"\n[{img_idx + 1}/{len(remaining)}] {img_path.name}")

            self.img = cv2.imread(str(img_path))
            if self.img is None:
                print("  [ERRO] Nao foi possivel carregar")
                continue

            self.img_h, self.img_w = self.img.shape[:2]
            print(f"  Resolucao: {self.img_w}x{self.img_h}")

            # Criar viewport
            self.viewport = Viewport(self.img_w, self.img_h,
                                     self.WIN_W, self.WIN_H)

            # Pre-anotar com YOLO
            print("  Rodando YOLO...", end=" ", flush=True)
            self.annotations = self.predict(str(img_path))
            high_conf = sum(1 for a in self.annotations if a.confidence >= 0.40)
            low_conf = len(self.annotations) - high_conf
            print(f"{len(self.annotations)} deteccoes "
                  f"({high_conf} alta conf, {low_conf} baixa conf)")

            self.selected_idx = -1
            self.drawing = False
            self.panning = False
            self._needs_redraw = True

            # Janela AUTOSIZE = pixel-perfect, sem scaling interno do OpenCV
            win_name = "Annotator"
            cv2.namedWindow(win_name, cv2.WINDOW_AUTOSIZE)
            cv2.setMouseCallback(win_name, self.on_mouse)

            while True:
                if self._needs_redraw:
                    frame = self.render_frame()
                    cv2.imshow(win_name, frame)
                    self._needs_redraw = False

                key = cv2.waitKey(30) & 0xFF

                if key == 255:
                    continue  # Nenhuma tecla

                if key == ord("s"):
                    self._save_annotation(img_path)
                    self._mark_done(img_path.name)
                    print(f"  -> Salvo: {len(self.annotations)} boxes")
                    break

                elif key == ord("n"):
                    print("  -> Pulado")
                    break

                elif key == ord("q"):
                    cv2.destroyAllWindows()
                    print("\n  Anotacao encerrada.")
                    self._print_summary()
                    return

                elif key == ord("d"):
                    if 0 <= self.selected_idx < len(self.annotations):
                        removed = self.annotations.pop(self.selected_idx)
                        print(f"  x Removida: [{self.selected_idx}] "
                              f"{removed.class_name}")
                        self.selected_idx = min(
                            self.selected_idx, len(self.annotations) - 1)
                        self._needs_redraw = True

                elif key == ord("c"):
                    if 0 <= self.selected_idx < len(self.annotations):
                        self._show_class_picker()
                        self._needs_redraw = True

                elif key == ord("a"):
                    print(f"  -> Todas {len(self.annotations)} deteccoes aceitas")

                elif key == ord("r"):
                    self.annotations.clear()
                    self.selected_idx = -1
                    print("  -> Reset: todas as boxes removidas")
                    self._needs_redraw = True

                elif key == ord("f"):
                    self.viewport.fit_to_window()
                    self._needs_redraw = True
                    print(f"  Fit: zoom = {self.viewport.zoom_percent}%")

                elif key == ord("1"):
                    # Zoom 100% (1 pixel imagem = 1 pixel tela)
                    cx, cy = self.WIN_W // 2, self.WIN_H // 2
                    # Guardar posição central
                    cix, ciy = self.viewport.screen_to_image(cx, cy)
                    self.viewport.zoom = 1.0
                    self.viewport.offset_x = cix - self.WIN_W / 2.0
                    self.viewport.offset_y = ciy - self.WIN_H / 2.0
                    self.viewport._clamp_offset()
                    self._needs_redraw = True
                    print(f"  Zoom: 100% absoluto "
                          f"({self.viewport.zoom_percent}% relativo)")

                elif key in (ord(","), ord("<")):
                    self.current_class = \
                        (self.current_class - 1) % len(self.class_names)
                    self._needs_redraw = True

                elif key in (ord("."), ord(">")):
                    self.current_class = \
                        (self.current_class + 1) % len(self.class_names)
                    self._needs_redraw = True

            cv2.destroyAllWindows()

        print()
        self._print_summary()

    # ------------------------------------------------------------------
    # Seletor de classe
    # ------------------------------------------------------------------

    def _show_class_picker(self):
        """Mostra seletor de classe no terminal."""
        print("\n  Escolha a nova classe:")
        for i, cls in enumerate(self.class_names):
            current = self.annotations[self.selected_idx].cls_id
            marker = " <--" if i == current else ""
            print(f"    [{i:2d}] {cls}{marker}")
        try:
            idx = int(input("  Classe (numero): "))
            if 0 <= idx < len(self.class_names):
                old = self.annotations[self.selected_idx].class_name
                self.annotations[self.selected_idx].cls_id = idx
                self.annotations[self.selected_idx].source = "corrected"
                print(f"  -> {old} -> {self.class_names[idx]}")
        except (ValueError, EOFError):
            pass

    # ------------------------------------------------------------------
    # Salvamento YOLO
    # ------------------------------------------------------------------

    def _save_annotation(self, img_path: Path) -> None:
        """Salva imagem + labels no formato YOLO."""
        img_dir = self.output_dir / "images" / "train"
        lbl_dir = self.output_dir / "labels" / "train"
        img_dir.mkdir(parents=True, exist_ok=True)
        lbl_dir.mkdir(parents=True, exist_ok=True)

        dst_img = img_dir / img_path.name
        if not dst_img.exists():
            shutil.copy2(str(img_path), str(dst_img))

        lbl_file = lbl_dir / (img_path.stem + ".txt")
        with open(lbl_file, "w") as f:
            for ann in self.annotations:
                f.write(ann.to_yolo(self.img_w, self.img_h) + "\n")

    # ------------------------------------------------------------------
    # Progresso
    # ------------------------------------------------------------------

    def _load_progress(self) -> set:
        if self.progress_file.exists():
            with open(self.progress_file, "r") as f:
                return set(json.load(f))
        return set()

    def _mark_done(self, filename: str) -> None:
        done = self._load_progress()
        done.add(filename)
        self.progress_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.progress_file, "w") as f:
            json.dump(list(done), f)

    def _print_summary(self) -> None:
        """Imprime resumo do que foi anotado."""
        img_dir = self.output_dir / "images" / "train"
        lbl_dir = self.output_dir / "labels" / "train"

        n_imgs = len(list(img_dir.glob("*"))) if img_dir.exists() else 0
        n_lbls = len(list(lbl_dir.glob("*.txt"))) if lbl_dir.exists() else 0

        total_boxes = 0
        class_counts: Dict[int, int] = {}
        if lbl_dir.exists():
            for lbl_file in lbl_dir.glob("*.txt"):
                with open(lbl_file) as f:
                    for line in f:
                        parts = line.strip().split()
                        if parts:
                            cls_id = int(parts[0])
                            class_counts[cls_id] = \
                                class_counts.get(cls_id, 0) + 1
                            total_boxes += 1

        print("=" * 55)
        print("  RESUMO DA ANOTACAO")
        print("=" * 55)
        print(f"  Imagens anotadas: {n_imgs}")
        print(f"  Labels gerados:   {n_lbls}")
        print(f"  Total boxes:      {total_boxes}")
        print()

        if class_counts:
            print("  Por classe:")
            for cls_id in sorted(class_counts.keys()):
                name = (self.class_names[cls_id]
                        if cls_id < len(self.class_names) else "?")
                print(f"    {name:25s}: {class_counts[cls_id]}")

        print()
        print("  Proximo passo:")
        print("    python merge_and_retrain.py")
        print("=" * 55)


# ══════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Semi-anotador de diagramas assistido por YOLO "
                    "(v2 com Zoom & Pan)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  # Anotar com modelo padrao:
  python semi_annotator.py --input real_diagrams/

  # Threshold mais baixo (mais deteccoes para corrigir):
  python semi_annotator.py --input real_diagrams/ --conf 0.15

  # Saida customizada:
  python semi_annotator.py --input real_diagrams/ --output meu_dataset/
        """,
    )
    parser.add_argument("--input", default="real_diagrams",
                        help="Pasta com diagramas para anotar")
    parser.add_argument("--output", default="real_dataset",
                        help="Pasta de saida (formato YOLO)")
    parser.add_argument("--model",
                        default="models/component_detector/weights/best.pt",
                        help="Caminho do modelo YOLO")
    parser.add_argument("--conf", type=float, default=0.20,
                        help="Threshold minimo de confianca (padrao: 0.20)")
    parser.add_argument("--gpu", action="store_true", default=True,
                        help="Usar GPU")

    args = parser.parse_args()

    if not Path(args.model).exists():
        print(f"[ERRO] Modelo nao encontrado: {args.model}")
        print("  Treine primeiro: python train_gpu_optimized.py")
        sys.exit(1)

    if not Path(args.input).exists():
        print(f"[ERRO] Pasta nao encontrada: {args.input}")
        print("  Baixe diagramas: python download_diagrams.py --guide")
        sys.exit(1)

    annotator = SemiAnnotator(
        model_path=args.model,
        input_dir=args.input,
        output_dir=args.output,
        conf=args.conf,
        use_gpu=args.gpu,
    )
    annotator.run()


if __name__ == "__main__":
    main()
