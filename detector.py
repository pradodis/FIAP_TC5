"""
Detector de Componentes em Diagramas de Arquitetura
====================================================

Pipeline híbrido:
  1. **YOLO (primário)** — detecta ícones/componentes via modelo treinado.
  2. **OCR (complementar)** — associa texto (label) ao bbox YOLO mais próximo.
  3. **Heurística (fallback)** — quando não há modelo YOLO, usa detecção por
     cor (HSV) + formas (contornos) + OCR para identificar componentes.

O fluxo é controlado pela presença ou ausência de ``model_path``:
  • Se ``model_path`` aponta para um ``best.pt`` válido ➜ pipeline YOLO+OCR.
  • Caso contrário ➜ pipeline heurístico legado (OCR + cor + shapes).
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch

# PyTorch 2.6+ compatibility: monkey patch para aceitar pesos antigos da Ultralytics
try:
    import torch.serialization
    original_load = torch.load
    
    def patched_load(f, *args, **kwargs):
        kwargs['weights_only'] = False
        return original_load(f, *args, **kwargs)
    
    torch.load = patched_load
except Exception:
    pass


def get_gpu_info() -> Dict[str, any]:
    """Retorna informações sobre GPU/CUDA disponível."""
    info = {
        "pytorch_version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cuda_version": torch.version.cuda,
        "cudnn_version": torch.backends.cudnn.version() if torch.cuda.is_available() else None,
        "device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
        "device_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    }
    return info

from config import (
    CANONICAL_NAMES,
    COMPONENT_CLASSES,
    COMPONENT_DATABASE,
    CONTAINER_TITLES,
    CONTAINER_TYPES,
    ICONS_DIR,
    NOISE_PHRASES,
    OCR_CORRECTIONS,
    REGION_PATTERNS,
    HeuristicConfig,
    LLMConfig,
    OCRConfig,
    YOLOConfig,
    get_logger,
)

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Dataclass de saída
# ---------------------------------------------------------------------------

class Component:
    """Componente detectado no diagrama de arquitetura."""

    def __init__(
        self,
        name: str,
        component_type: str,
        bbox: Tuple[int, int, int, int],
        confidence: float = 1.0,
    ):
        self.name = name
        self.component_type = component_type
        self.bbox = bbox  # (x, y, w, h)
        self.confidence = confidence
        self.connections: List[Component] = []

    def __repr__(self) -> str:
        return (
            f"Component(name={self.name!r}, type={self.component_type!r}, "
            f"conf={self.confidence:.2f})"
        )


# ═══════════════════════════════════════════════════════════════════════════
# Detector principal
# ═══════════════════════════════════════════════════════════════════════════

class ArchitectureDetector:
    """Detecta componentes de arquitetura em imagens de diagramas.

    Parameters
    ----------
    model_path : str
        Caminho para pesos YOLO treinados (``best.pt``). Se vazio ou
        inexistente, o detector opera em modo heurístico (fallback).
    use_gpu : bool
        Tentar usar GPU (CUDA) para inferência.
    use_llm_review : bool
        Ativar revisão LLM para corrigir erros de OCR.
    llm_model : str
        Nome do modelo Ollama para revisão LLM.
    """

    def __init__(
        self,
        model_path: str = "",
        use_gpu: bool = True,
        use_llm_review: bool = False,
        llm_model: str = "qwen2.5:14b",
        force_cpu: bool = False,
    ):
        # GPU diagnostics
        gpu_info = get_gpu_info()
        if force_cpu:
            self.use_gpu = False
            logger.info("GPU desabilitado via force_cpu=True")
        else:
            self.use_gpu = use_gpu and torch.cuda.is_available()
            if use_gpu and not torch.cuda.is_available():
                logger.warning(
                    "GPU solicitado mas não disponível. PyTorch: %s | CUDA: %s | cuDNN: %s | Devices: %d",
                    gpu_info["pytorch_version"],
                    gpu_info["cuda_version"],
                    gpu_info["cudnn_version"],
                    gpu_info["device_count"],
                )
        self.ocr_cfg = OCRConfig()
        self.heuristic_cfg = HeuristicConfig()
        self.yolo_cfg = YOLOConfig(model_path=model_path)

        # OCR reader
        import easyocr
        self.reader = easyocr.Reader(
            self.ocr_cfg.languages, gpu=self.use_gpu
        )
        self.ocr_results: list = []

        # YOLO model (se disponível)
        self.yolo_model = self._load_yolo_model()

        # LLM reviewer (opcional)
        self.llm_reviewer = None
        self.use_llm_review = use_llm_review
        if use_llm_review:
            self._init_llm(llm_model)

        # Knowledge-base de componentes
        self.component_database = COMPONENT_DATABASE

        # Template matching icons (lazy loaded)
        self._icon_templates: Optional[Dict] = None
        # Container OCR indices (set durante deteção hierárquica)
        self._container_ocr_indices: set = set()

        device_str = f"GPU ({gpu_info['device_name']})" if self.use_gpu else "CPU"
        logger.info(
            "Detector inicializado — modo=%s  device=%s  llm=%s",
            "YOLO" if self.yolo_model else "Heurístico",
            device_str,
            self.use_llm_review,
        )

    # ------------------------------------------------------------------
    # Inicialização
    # ------------------------------------------------------------------

    def _load_yolo_model(self):
        """Carrega modelo YOLO se o caminho for válido."""
        path = self.yolo_cfg.model_path
        if not path or not os.path.isfile(path):
            if path:
                logger.warning("Modelo YOLO não encontrado: %s — usando fallback heurístico", path)
            return None
        try:
            from ultralytics import YOLO
            model = YOLO(path)
            logger.info("Modelo YOLO carregado: %s", path)
            return model
        except Exception as exc:
            logger.error("Erro ao carregar YOLO: %s", exc)
            return None

    def _init_llm(self, llm_model: str) -> None:
        try:
            from llm_reviewer import LLMReviewer
            llm_config = LLMConfig(model=llm_model)
            reviewer = LLMReviewer(config=llm_config)
            if reviewer.is_available():
                self.llm_reviewer = reviewer
                logger.info("LLM Review ativado: %s", llm_model)
            else:
                logger.warning("LLM não acessível — continuando sem review")
                self.use_llm_review = False
        except Exception as exc:
            logger.warning("Erro ao inicializar LLM: %s", exc)
            self.use_llm_review = False

    # ═══════════════════════════════════════════════════════════════════
    # API pública
    # ═══════════════════════════════════════════════════════════════════

    def detect_components(self, image_path: str) -> List[Component]:
        """Detecta componentes no diagrama.

        Pipeline hierárquico em 4 passes:
          Pass 1 — Containers (VPC, Subnet, AZ) via OCR + contornos
          Pass 2 — Componentes via YOLO/heurística (excluindo labels de container)
          Pass 3 — Template matching (refina unknown/baixa confiança)
          Pass 4 — LLM correção final (valida coerência nome↔tipo)
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Não foi possível carregar: {image_path}")

        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        # OCR global (usado por todos os passes)
        logger.info("Executando OCR na imagem…")
        self.ocr_results = self._run_ocr(img_rgb)
        logger.info("OCR: %d textos detectados", len(self.ocr_results))

        # LLM OCR spell-check (corrige typos ANTES da classificação)
        if self.use_llm_review and self.llm_reviewer:
            self.ocr_results = self._apply_llm_ocr_correction(self.ocr_results)

        # ── Pass 1: Hierárquico — detectar containers e marcar OCR ──
        self._container_ocr_indices = set()
        containers = self._detect_container_regions(img)

        # ── Pass 2: Componentes (YOLO ou heurístico) ──
        if self.yolo_model is not None:
            components = self._detect_yolo(image_path, img)
        else:
            components = self._detect_heuristic(img, img_rgb)

        # Merge containers + componentes
        components = containers + components

        # ── Pass 3: Template matching — refinar unknown/baixa confiança ──
        components = self._apply_template_matching(components, img)

        # LLM review (opcional — classificação individual)
        if self.use_llm_review and self.llm_reviewer:
            components = self._apply_llm_review(components)

        # Limpar nomes OCR para relatórios profissionais
        components = self._clean_component_names(components)

        # Reclassificar após limpeza — nomes limpos casam melhor com keywords
        components = self._reclassify_after_cleanup(components)

        # ── Pass 4: LLM correção final — validar coerência nome↔tipo ──
        if self.use_llm_review and self.llm_reviewer:
            components = self._apply_llm_final_correction(components)

        # Deduplicar componentes com mesmo tipo/nome e bbox próximo
        components = self._deduplicate_components(components)

        # Filtro final de artefatos
        components = self._remove_artifacts(components, img)

        logger.info("Total detectados: %d componentes", len(components))
        return components

    # ═══════════════════════════════════════════════════════════════════
    # Pipeline 1 — YOLO + OCR
    # ═══════════════════════════════════════════════════════════════════

    def _detect_yolo(self, image_path: str, img_bgr: np.ndarray) -> List[Component]:
        """Detecção via YOLOv8 + associação de labels por OCR."""
        logger.info("Executando detecção YOLO…")
        results = self.yolo_model.predict(
            source=image_path,
            conf=self.yolo_cfg.confidence,
            iou=self.yolo_cfg.iou_threshold,
            imgsz=self.yolo_cfg.img_size,
            verbose=False,
        )

        components: List[Component] = []
        if not results or len(results) == 0:
            logger.warning("YOLO não retornou detecções — usando fallback heurístico")
            img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
            return self._detect_heuristic(img_bgr, img_rgb)

        result = results[0]
        names = result.names  # {int: str}

        for box in result.boxes:
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])

            x, y, w, h = int(x1), int(y1), int(x2 - x1), int(y2 - y1)
            comp_type = names.get(cls_id, "unknown")

            # Associar label OCR mais próximo
            label = self._find_nearest_label((x, y, w, h))

            # OCR-guided reclassification: se YOLO diz um tipo genérico
            # mas OCR identifica algo mais específico, usar o OCR
            if label:
                ocr_type = self._classify_component(label)
                comp_type = self._refine_type_with_ocr(
                    comp_type, ocr_type, label
                )

            components.append(
                Component(
                    name=label or comp_type.replace("_", " ").title(),
                    component_type=comp_type,
                    bbox=(x, y, w, h),
                    confidence=conf,
                )
            )

        components = self._remove_overlapping(components)
        logger.info("YOLO: %d componentes após NMS", len(components))
        # OCR fallback — detectar componentes que o YOLO n\u00e3o pegou
        ocr_extra = self._ocr_fallback_detection(components, img_bgr)
        if ocr_extra:
            logger.info("OCR fallback: +%d componentes adicionados", len(ocr_extra))
            components.extend(ocr_extra)
        return components

    def _find_nearest_label(
        self, bbox: Tuple[int, int, int, int], max_dist: float = 150.0
    ) -> Optional[str]:
        """Encontra texto OCR associado a um bbox YOLO.

        Junta textos OCR que estão DENTRO ou muito perto do bbox,
        pois labels multi-linha (ex: "Application\\nLoad\\nBalancer")
        geram múltiplos fragmentos OCR.

        **Prioridade espacial**: em diagramas de arquitetura, o label do
        componente fica quase sempre ABAIXO do ícone.  Textos laterais
        ou acima geralmente pertencem a outro componente/container.
        Usamos um score ponderado que favorece fortemente a posição
        "abaixo e horizontalmente alinhado".
        """
        bx, by, bw, bh = bbox
        cx, cy = bx + bw / 2, by + bh / 2
        bottom_y = by + bh  # borda inferior do ícone

        # Coletar candidatos com score de relevância
        # (score, ty, text)  — score menor = melhor
        candidates: List[Tuple[float, float, str]] = []

        for idx, (ocr_bbox, text, conf) in enumerate(self.ocr_results):
            # Skip OCR de containers (já tratados no Pass 1 hierárquico)
            if idx in getattr(self, '_container_ocr_indices', set()):
                continue
            if self._is_noise(text):
                continue
            tx, ty = self._ocr_center(ocr_bbox)
            dist = np.sqrt((tx - cx) ** 2 + (ty - cy) ** 2)

            # --- Zona 1: DENTRO do bbox (margem pequena) ---
            margin = 30
            inside = (bx - margin <= tx <= bx + bw + margin and
                      by - margin <= ty <= by + bh + margin)

            # --- Zona 2: ABAIXO do bbox e alinhado horizontalmente ---
            below = (ty > bottom_y and
                     ty < bottom_y + max_dist and
                     bx - bw * 0.5 <= tx <= bx + bw * 1.5)

            # --- Zona 3: ACIMA ou lateral (penalizar) ---
            above = ty < by
            lateral_far = abs(tx - cx) > bw

            if not (inside or below or dist < max_dist * 0.6):
                continue

            # Calcular score ponderado (menor = mais relevante)
            if inside:
                score = dist * 0.5          # Texto dentro: leve desconto
            elif below:
                # Quanto mais centrado e perto da borda inferior, melhor
                h_offset = abs(tx - cx) / max(bw, 1)
                v_dist = ty - bottom_y
                score = v_dist * 0.3 + h_offset * 40  # Forte preferência
            elif above:
                score = dist * 2.5          # Penalizar texto acima
            elif lateral_far:
                score = dist * 2.0          # Penalizar texto lateral distante
            else:
                score = dist * 1.0          # Neutro

            candidates.append((score, ty, text))

        if not candidates:
            return None

        if len(candidates) == 1:
            return candidates[0][2]

        # Selecionar os melhores candidatos (score baixo)
        candidates.sort(key=lambda x: x[0])
        best_score = candidates[0][0]

        # Incluir candidatos com score próximo ao melhor (faixa de ~60%)
        score_threshold = best_score + max(40.0, best_score * 0.6)
        selected = [(ty, text) for sc, ty, text in candidates
                     if sc <= score_threshold]

        # Ordenar por posição vertical (top→bottom) e concatenar
        selected.sort(key=lambda x: x[0])
        combined = " ".join(t[1] for t in selected)

        # Se o texto combinado é muito longo, usar apenas o melhor
        if len(combined) > 60:
            return candidates[0][2]

        return combined

    def _ocr_fallback_detection(
        self,
        yolo_components: List[Component],
        img_bgr: np.ndarray,
    ) -> List[Component]:
        """Detecta componentes via OCR que o YOLO n\u00e3o encontrou.

        Para cada texto OCR que pode ser classificado como componente,
        verifica se j\u00e1 existe uma detec\u00e7\u00e3o YOLO pr\u00f3xima. Se n\u00e3o, cria
        um Component a partir do texto + bbox OCR.
        """
        extra: List[Component] = []

        # Agrupar textos OCR próximos que formam um único label
        # (ex: "Application" + "Load" + "Balancer" em linhas separadas)
        grouped_ocr = self._group_multiline_ocr(self.ocr_results)

        for g_bbox, g_text, g_conf in grouped_ocr:
            if self._is_noise(g_text):
                continue

            # Classificar o texto
            comp_type = self._classify_component(g_text)
            if comp_type in ("unknown", "application") or comp_type in CONTAINER_TYPES:
                continue  # Só adicionar se for um tipo útil (containers já no Pass 1)

            # Calcular bbox do texto OCR agrupado
            xs = [p[0] for p in g_bbox]
            ys = [p[1] for p in g_bbox]
            tx1, ty1 = int(min(xs)), int(min(ys))
            tx2, ty2 = int(max(xs)), int(max(ys))
            tw, th = tx2 - tx1, ty2 - ty1

            # Expandir bbox: ícones normalmente estão ACIMA do texto
            expand_up = max(th * 2, 80)
            expand_sides = max(tw // 3, 25)
            fx1 = max(0, tx1 - expand_sides)
            fy1 = max(0, ty1 - expand_up)
            fx2 = min(img_bgr.shape[1], tx2 + expand_sides)
            fy2 = min(img_bgr.shape[0], ty2 + 10)
            fw, fh = fx2 - fx1, fy2 - fy1

            # Verificar se já existe detecção YOLO próxima
            ocr_cx = (fx1 + fx2) / 2
            ocr_cy = (fy1 + fy2) / 2
            already_detected = False

            for comp in yolo_components:
                cx, cy, cw, ch = comp.bbox
                comp_cx = cx + cw / 2
                comp_cy = cy + ch / 2

                # Verificar se o label OCR está perto de um componente JÁ
                # detectado do MESMO tipo — se sim, é provável que seja o
                # label desse componente (já coberto).
                dist = np.sqrt((ocr_cx - comp_cx) ** 2 + (ocr_cy - comp_cy) ** 2)

                # Threshold adaptativo: componentes maiores têm labels mais longe
                comp_diag = np.sqrt(cw ** 2 + ch ** 2)
                prox_threshold = max(120, comp_diag * 0.8)

                if dist < prox_threshold:
                    already_detected = True
                    break

                # Verificar overlap entre bboxes
                ix1 = max(fx1, cx)
                iy1 = max(fy1, cy)
                ix2 = min(fx2, cx + cw)
                iy2 = min(fy2, cy + ch)
                if ix2 > ix1 and iy2 > iy1:
                    inter = (ix2 - ix1) * (iy2 - iy1)
                    area_ocr = fw * fh
                    if inter / max(area_ocr, 1) > 0.15:
                        already_detected = True
                        break

            if already_detected:
                continue

            # Evitar duplicatas no próprio fallback
            dup = False
            for ec in extra:
                ex, ey, ew, eh = ec.bbox
                d = np.sqrt(((fx1 + fw/2) - (ex + ew/2)) ** 2 +
                            ((fy1 + fh/2) - (ey + eh/2)) ** 2)
                if d < 80:
                    dup = True
                    break
            if dup:
                continue

            logger.info("  OCR fallback: '%s' → %s", g_text, comp_type)
            extra.append(Component(
                name=g_text,
                component_type=comp_type,
                bbox=(fx1, fy1, fw, fh),
                confidence=g_conf * 0.7,
            ))

        return extra

    def _group_multiline_ocr(
        self, ocr_results: list,
    ) -> List[Tuple[list, str, float]]:
        """Agrupa fragmentos OCR em linhas adjacentes que formam um label.

        Em diagramas AWS, um label como 'Application Load Balancer' aparece
        em 3 linhas OCR separadas.  Este método junta fragmentos que estão:
        - Verticalmente adjacentes (gap < altura_do_texto * 1.5)
        - Horizontalmente alinhados (overlap de centro > 50%)
        """
        if not ocr_results:
            return []

        # Extrair info de cada OCR result
        items = []
        for ocr_bbox, text, conf in ocr_results:
            t = text.strip()
            if not t or self._is_noise(t):
                continue
            xs = [p[0] for p in ocr_bbox]
            ys = [p[1] for p in ocr_bbox]
            items.append({
                "bbox": ocr_bbox,
                "text": t,
                "conf": conf,
                "cx": (min(xs) + max(xs)) / 2,
                "cy": (min(ys) + max(ys)) / 2,
                "x1": min(xs), "x2": max(xs),
                "y1": min(ys), "y2": max(ys),
                "h": max(ys) - min(ys),
                "w": max(xs) - min(xs),
                "used": False,
            })

        # Ordenar por posição vertical
        items.sort(key=lambda it: it["y1"])

        grouped: List[Tuple[list, str, float]] = []

        for i, item in enumerate(items):
            if item["used"]:
                continue
            # Iniciar um grupo com este item
            group_texts = [item["text"]]
            group_bbox_pts = list(item["bbox"])
            group_conf = item["conf"]
            last_y2 = item["y2"]
            last_cx = item["cx"]
            last_w = item["w"]
            item["used"] = True

            # Procurar itens adjacentes abaixo
            for j in range(i + 1, len(items)):
                if items[j]["used"]:
                    continue
                nxt = items[j]
                v_gap = nxt["y1"] - last_y2
                h_shift = abs(nxt["cx"] - last_cx)
                max_gap = max(item["h"] * 1.8, 20)
                max_h_shift = max(last_w * 0.7, 40)

                if 0 <= v_gap <= max_gap and h_shift <= max_h_shift:
                    group_texts.append(nxt["text"])
                    group_bbox_pts.extend(nxt["bbox"])
                    group_conf = min(group_conf, nxt["conf"])
                    last_y2 = nxt["y2"]
                    last_cx = (last_cx + nxt["cx"]) / 2
                    last_w = max(last_w, nxt["w"])
                    nxt["used"] = True
                elif nxt["y1"] - last_y2 > max_gap * 2:
                    break  # Muito longe verticalmente

            combined_text = " ".join(group_texts)
            # Construir bbox envolvente
            all_xs = [p[0] for p in group_bbox_pts]
            all_ys = [p[1] for p in group_bbox_pts]
            envelope = [
                [min(all_xs), min(all_ys)],
                [max(all_xs), min(all_ys)],
                [max(all_xs), max(all_ys)],
                [min(all_xs), max(all_ys)],
            ]
            grouped.append((envelope, combined_text, group_conf))

        return grouped

    @staticmethod
    def _cross_scale_nms(
        boxes: List[Tuple], iou_threshold: float = 0.45
    ) -> List[Tuple]:
        """NMS entre detecções de múltiplas escalas.

        Mantém a detecção de maior confiança quando há overlap.
        """
        if not boxes:
            return []

        # Ordenar por confiança (maior primeiro)
        sorted_boxes = sorted(boxes, key=lambda b: b[5], reverse=True)
        kept = []

        for box in sorted_boxes:
            x1, y1, x2, y2 = box[:4]
            area = (x2 - x1) * (y2 - y1)

            is_dup = False
            for kept_box in kept:
                kx1, ky1, kx2, ky2 = kept_box[:4]

                # Calcular IoU
                ix1 = max(x1, kx1)
                iy1 = max(y1, ky1)
                ix2 = min(x2, kx2)
                iy2 = min(y2, ky2)

                if ix2 > ix1 and iy2 > iy1:
                    inter = (ix2 - ix1) * (iy2 - iy1)
                    k_area = (kx2 - kx1) * (ky2 - ky1)
                    union = area + k_area - inter
                    iou = inter / max(union, 1)

                    if iou > iou_threshold:
                        is_dup = True
                        break

            if not is_dup:
                kept.append(box)

        return kept

    # ═══════════════════════════════════════════════════════════════════
    # Pipeline 2 — Heurístico (fallback)
    # ═══════════════════════════════════════════════════════════════════

    def _detect_heuristic(
        self, img_bgr: np.ndarray, img_rgb: np.ndarray
    ) -> List[Component]:
        """Detecção por cores + contornos + OCR (sem modelo treinado)."""
        logger.info("Modo heurístico — detectando caixas coloridas…")
        colored_boxes = self._detect_colored_boxes(img_bgr)
        logger.info("Caixas coloridas: %d", len(colored_boxes))

        shapes = self._detect_shapes(img_bgr)
        logger.info("Shapes detectados: %d", len(shapes))

        components = self._associate_text_to_boxes(
            colored_boxes, shapes, img_rgb
        )
        components = self._remove_overlapping(components)
        return components

    # --- Detecção de caixas coloridas (HSV) ---

    def _detect_colored_boxes(self, img_bgr: np.ndarray) -> List[Dict]:
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        cfg = self.heuristic_cfg
        h_img, w_img = img_bgr.shape[:2]
        boxes: List[Dict] = []

        for cr in cfg.color_ranges:
            if cr["name"] == "red":
                mask1 = cv2.inRange(hsv, np.array(cr["lower1"]), np.array(cr["upper1"]))
                mask2 = cv2.inRange(hsv, np.array(cr["lower2"]), np.array(cr["upper2"]))
                mask = cv2.bitwise_or(mask1, mask2)
            else:
                mask = cv2.inRange(hsv, np.array(cr["lower"]), np.array(cr["upper"]))

            kernel = np.ones((2, 2), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            for cnt in contours:
                area = cv2.contourArea(cnt)
                if area < cfg.min_box_area:
                    continue

                x, y, w, h = cv2.boundingRect(cnt)

                # Filtrar containers grandes
                if cr["name"] == "blue":
                    if w > w_img * 0.35 or h > h_img * 0.25:
                        continue
                if w > w_img * cfg.max_box_width_ratio or h > h_img * cfg.max_box_height_ratio:
                    continue

                # Filtrar círculos numerados (exceto laranja = ALB)
                perim = cv2.arcLength(cnt, True)
                circ = 4 * np.pi * area / (perim * perim) if perim > 0 else 0
                ar = w / max(1, h)
                is_orange = cr["name"] == "orange"

                if not is_orange and circ > 0.80 and 0.65 <= ar <= 1.50 and area < 6000:
                    continue

                if w < cfg.min_box_width or h < cfg.min_box_height:
                    continue

                # Margem
                m = cfg.bbox_margin
                x, y, w, h = x + m, y + m, w - 2 * m, h - 2 * m
                if w < 30 or h < 20:
                    continue

                rect_area = w * h
                rect_ratio = area / rect_area if rect_area > 0 else 0
                if rect_ratio < cfg.min_rectangularity:
                    if not (is_orange and circ > 0.60 and area > 3000):
                        continue

                boxes.append({
                    "bbox": (x, y, w, h),
                    "area": area,
                    "color": cr["name"],
                })

        return boxes

    # --- Detecção de shapes (contornos Canny) ---

    def _detect_shapes(self, img_bgr: np.ndarray) -> List[Dict]:
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        cfg = self.heuristic_cfg
        shapes: List[Dict] = []

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < cfg.min_shape_area:
                continue

            x, y, w, h = cv2.boundingRect(cnt)
            if w < cfg.min_shape_dimension or h < cfg.min_shape_dimension:
                continue
            if area > img_bgr.shape[0] * img_bgr.shape[1] * 0.5:
                continue

            ar = float(w) / h if h > 0 else 0
            if ar > cfg.max_aspect_ratio or ar < cfg.min_aspect_ratio:
                continue

            perim = cv2.arcLength(cnt, True)
            circ = 4 * np.pi * area / (perim * perim) if perim > 0 else 0
            if circ < 0.06:
                continue

            rect_ratio = area / (w * h) if w * h > 0 else 0
            if rect_ratio < 0.30:
                continue

            shapes.append({
                "bbox": (x, y, w, h),
                "area": area,
                "aspect_ratio": ar,
            })

        return shapes

    # --- Associação texto ↔ ícone ---

    def _associate_text_to_boxes(
        self,
        boxes: List[Dict],
        shapes: List[Dict],
        img_rgb: np.ndarray,
    ) -> List[Component]:
        """Associa OCR a caixas coloridas/shapes para formar componentes."""
        components: List[Component] = []
        used_ocr: set = set()
        cfg = self.heuristic_cfg

        # CAMADA 1 — caixas coloridas + texto próximo
        for box in boxes:
            bx, by, bw, bh = box["bbox"]
            bcx, bcy = bx + bw / 2, by + bh / 2

            best_text = None
            best_score = -1.0
            best_idx = None

            for idx, (ocr_bbox, text, conf) in enumerate(self.ocr_results):
                if idx in used_ocr or self._is_noise(text):
                    continue
                tx, ty = self._ocr_center(ocr_bbox)
                dist = np.sqrt((tx - bcx) ** 2 + (ty - bcy) ** 2)

                # Dentro
                if bx <= tx <= bx + bw and by <= ty <= by + bh:
                    score = len(text) * conf * 10 + 30
                # Abaixo
                elif ty > by + bh and ty - (by + bh) < cfg.text_below_max_dist and abs(tx - bcx) < bw + 60:
                    dy = ty - (by + bh)
                    score = len(text) * conf * 10 - dy * 2
                # Acima
                elif ty < by and by - ty < cfg.text_above_max_dist and abs(tx - bcx) < bw + 40:
                    dy = by - ty
                    # Proteção: ícone pequeno não captura texto distante/largo
                    tw = self._ocr_width(ocr_bbox)
                    if bw * bh < 15000 and (dy > 45 or tw > bw * 2.8):
                        continue
                    score = len(text) * conf * 10 - dy * 3
                else:
                    continue

                if score > best_score:
                    best_score = score
                    best_text = text
                    best_idx = idx

            if best_text:
                comp_type = self._classify_component(best_text.lower())
                components.append(Component(
                    name=best_text,
                    component_type=comp_type,
                    bbox=box["bbox"],
                    confidence=best_score / 100.0 if best_score > 0 else 0.6,
                ))
                if best_idx is not None:
                    used_ocr.add(best_idx)

        # CAMADA 2 — OCR classificável + shape mais próximo (ícones sem cor)
        for idx, (ocr_bbox, text, conf) in enumerate(self.ocr_results):
            if idx in used_ocr or self._is_noise(text):
                continue
            comp_type = self._classify_component(text.lower())
            if comp_type == "unknown":
                continue

            tx, ty = self._ocr_center(ocr_bbox)

            # Verificar se não está dentro de componente existente
            inside = any(
                cx <= tx <= cx + cw and cy <= ty <= cy + ch
                for c in components
                for cx, cy, cw, ch in [c.bbox]
            )
            if inside:
                continue

            # Encontrar shape próximo
            icon = self._nearest_shape((tx, ty), shapes, img_rgb.shape)
            if icon is None:
                continue

            sx, sy, sw, sh = icon
            components.append(Component(
                name=text,
                component_type=comp_type,
                bbox=(max(0, sx - 6), max(0, sy - 6), sw + 12, sh + 12),
                confidence=float(conf),
            ))
            used_ocr.add(idx)

        return components

    def _nearest_shape(
        self,
        point: Tuple[float, float],
        shapes: List[Dict],
        img_shape: tuple,
        max_dist: float = 220.0,
    ) -> Optional[Tuple[int, int, int, int]]:
        px, py = point
        best = None
        best_d = max_dist
        for s in shapes:
            sx, sy, sw, sh = s["bbox"]
            if sw > 240 or sh > 240:
                continue
            cx, cy = sx + sw / 2, sy + sh / 2
            d = np.sqrt((px - cx) ** 2 + (py - cy) ** 2)
            if d < best_d:
                best_d = d
                best = (sx, sy, sw, sh)
        return best

    # ═══════════════════════════════════════════════════════════════════
    # OCR
    # ═══════════════════════════════════════════════════════════════════

    def _run_ocr(self, img_rgb: np.ndarray) -> list:
        """OCR multi-pass com deduplicação e filtro de ruído."""
        all_results: list = []

        for mag in self.ocr_cfg.mag_ratios:
            try:
                results = self.reader.readtext(
                    img_rgb,
                    detail=1,
                    paragraph=False,
                    mag_ratio=mag,
                    text_threshold=self.ocr_cfg.text_threshold,
                    low_text=self.ocr_cfg.low_text,
                    link_threshold=self.ocr_cfg.link_threshold,
                )
                all_results.extend(results)
            except TypeError:
                results = self.reader.readtext(img_rgb, detail=1)
                all_results.extend(results)
            except Exception as exc:
                logger.warning("OCR mag=%.1f falhou: %s", mag, exc)

        # Deduplicar
        filtered: list = []
        for bbox, text, conf in all_results:
            if not text or not self._is_valid_text(text, conf):
                continue
            text = self._correct_ocr(text)
            if not text:
                continue

            center = self._ocr_center(bbox)
            dup = False
            for i, (eb, et, ec) in enumerate(filtered):
                ec2 = self._ocr_center(eb)
                if np.sqrt((center[0] - ec2[0]) ** 2 + (center[1] - ec2[1]) ** 2) < self.ocr_cfg.dedup_distance_px:
                    if conf > ec:
                        filtered[i] = (bbox, text, conf)
                    dup = True
                    break
            if not dup:
                filtered.append((bbox, text, conf))

        return filtered

    # ═══════════════════════════════════════════════════════════════════
    # Helpers — texto
    # ═══════════════════════════════════════════════════════════════════

    @staticmethod
    def _ocr_center(bbox) -> Tuple[float, float]:
        xs = [p[0] for p in bbox]
        ys = [p[1] for p in bbox]
        return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

    @staticmethod
    def _ocr_width(bbox) -> float:
        xs = [p[0] for p in bbox]
        return max(xs) - min(xs)

    @staticmethod
    def _is_valid_text(text: str, confidence: float) -> bool:
        t = text.strip()
        if not t:
            return False
        if len(t) <= 2 and not re.match(r"^[a-zA-Z0-9]+$", t):
            return False
        alnum = sum(c.isalnum() for c in t)
        if len(t) > 0 and alnum / len(t) < 0.6:
            return False
        if len(t) >= 3 and len(set(t)) == 1:
            return False
        if len(t) <= 4 and confidence < 0.4:
            return False
        return True

    @staticmethod
    def _correct_ocr(text: str) -> str:
        if not text:
            return text
        low = text.lower()
        for wrong, right in OCR_CORRECTIONS.items():
            if wrong in low:
                text = re.sub(re.escape(wrong), right, text, flags=re.IGNORECASE)
        return text.strip(".,;:!?-_+=[]{}()|\\'\"/`~")

    @staticmethod
    def _is_noise(text: str) -> bool:
        t = " ".join(str(text).lower().split())
        if not t:
            return True
        if t.isdigit() and len(t) <= 2:
            return True
        # Dígitos isolados como "1", "2" — círculos numerados em diagramas
        if re.match(r'^\d{1,2}$', t):
            return True
        if any(p in t for p in REGION_PATTERNS):
            return True
        if t in CONTAINER_TITLES:
            return True
        for phrase in NOISE_PHRASES:
            if phrase in t:
                return True
        if t in {"http", "https"}:
            return True
        if "documentation" in t and "portal" not in t and "developer" not in t:
            return True
        return False

    def _classify_component(self, text: str) -> str:
        text_norm = " ".join(text.lower().split())
        # Match exato
        for comp_type, keywords in self.component_database.items():
            if text_norm in keywords:
                return comp_type
        # Substring — com word-boundary para keywords curtas (≤ 3 chars)
        # Evita false-positives como "az" matchando "amazon"
        for comp_type, keywords in self.component_database.items():
            for kw in keywords:
                if len(kw) <= 3:
                    # Word-boundary: keyword curta precisa ser palavra isolada
                    if re.search(r'\b' + re.escape(kw) + r'\b', text_norm):
                        return comp_type
                else:
                    if kw in text_norm:
                        return comp_type
        return "unknown"

    # Tipos genéricos que o YOLO frequentemente confunde (catch-all)
    _GENERIC_YOLO_TYPES = {
        "cloud_service", "compute", "cdn", "unknown", "application",
        "availability_zone",
    }

    # Tipos de alta confiança no OCR — quando o texto claramente
    # identifica o componente, preferir OCR mesmo quando YOLO
    # diz outro tipo específico
    _HIGH_CONFIDENCE_OCR_TYPES = {
        "load_balancer", "database", "cache", "waf", "monitoring",
        "security", "backup", "auto_scaling", "message_queue",
        "container", "api", "developer_portal", "logic_apps",
        "email", "cdn", "storage",
    }

    def _refine_type_with_ocr(
        self, yolo_type: str, ocr_type: str, label: str,
    ) -> str:
        """Refina a classificação YOLO usando o texto OCR associado.

        Estratégia:
        1. YOLO genérico (cloud_service, compute, etc.) + OCR específico → OCR
        2. YOLO específico + OCR específico diferente + OCR alta confiança → OCR
        3. YOLO específico + OCR não classificou → YOLO
        """
        # Se OCR não classificou nada útil, manter YOLO
        if ocr_type in ("unknown", "application"):
            return yolo_type

        # Se YOLO e OCR concordam, manter
        if yolo_type == ocr_type:
            return yolo_type

        # Se YOLO deu tipo genérico, preferir OCR
        if yolo_type in self._GENERIC_YOLO_TYPES:
            logger.info(
                "  OCR reclassifica: '%s' %s → %s",
                label, yolo_type, ocr_type,
            )
            return ocr_type

        # Se OCR identificou tipo de alta confiança (texto inequívoco),
        # preferir OCR mesmo quando YOLO discorda
        if ocr_type in self._HIGH_CONFIDENCE_OCR_TYPES:
            logger.info(
                "  OCR override: '%s' %s → %s (OCR alta confiança)",
                label, yolo_type, ocr_type,
            )
            return ocr_type

        # Caso contrário, manter YOLO
        return yolo_type

    # ═══════════════════════════════════════════════════════════════════
    # NMS / Overlap
    # ═══════════════════════════════════════════════════════════════════

    def _remove_overlapping(self, components: List[Component]) -> List[Component]:
        if len(components) <= 1:
            return components

        cfg = self.heuristic_cfg
        filtered: List[Component] = []

        for i, c1 in enumerate(components):
            contained = False
            x1, y1, w1, h1 = c1.bbox
            a1 = w1 * h1

            for j, c2 in enumerate(components):
                if i == j:
                    continue
                x2, y2, w2, h2 = c2.bbox
                a2 = w2 * h2

                # IoU
                ix1 = max(x1, x2)
                iy1 = max(y1, y2)
                ix2 = min(x1 + w1, x2 + w2)
                iy2 = min(y1 + h1, y2 + h2)
                if ix2 <= ix1 or iy2 <= iy1:
                    continue
                inter = (ix2 - ix1) * (iy2 - iy1)

                # Inscrito
                if inter / a1 > cfg.overlap_containment and a1 < a2:
                    contained = True
                    break

                # Bordas coincidentes
                border_match = sum([
                    abs(x1 - x2) < 8,
                    abs((x1 + w1) - (x2 + w2)) < 8,
                    abs(y1 - y2) < 8,
                    abs((y1 + h1) - (y2 + h2)) < 8,
                ])
                if border_match >= 3 and c1.confidence < c2.confidence:
                    contained = True
                    break

            if not contained:
                filtered.append(c1)

        return filtered

    # ═══════════════════════════════════════════════════════════════════
    # LLM review
    # ═══════════════════════════════════════════════════════════════════

    def _apply_llm_review(self, components: List[Component]) -> List[Component]:
        if not components or not self.llm_reviewer:
            return components
        logger.info("Aplicando revisão LLM de tipos…")
        try:
            results = self.llm_reviewer.review_batch(components)
            for comp, res in zip(components, results):
                if res.changed:
                    logger.info("  LLM tipo: '%s' %s → %s (conf=%.0f%%)",
                                comp.name, comp.component_type,
                                res.suggested_type, res.confidence * 100)
                    comp.component_type = res.suggested_type
        except Exception as exc:
            logger.warning("Erro LLM review: %s", exc)
        return components

    # ═══════════════════════════════════════════════════════════════════
    # Limpeza de nomes para relatórios
    # ═══════════════════════════════════════════════════════════════════

    @staticmethod
    def _clean_component_names(components: List[Component]) -> List[Component]:
        """Limpa nomes OCR para exibição profissional nos relatórios.

        Pipeline de limpeza:
        1. Aplica correções OCR ao nome (mesmas do pipeline de classificação)
        2. Remove caracteres espúrios de bordas
        3. Tenta mapear para nome canônico de serviço cloud
        4. Se não encontrar canônico, faz title-case inteligente
        5. Remove prefixos/sufixos de ruído restantes
        """
        for comp in components:
            original = comp.name
            name = comp.name.strip()

            # 1. Aplicar correções OCR
            low = name.lower()
            for wrong, right in OCR_CORRECTIONS.items():
                if wrong in low:
                    name = re.sub(re.escape(wrong), right, name, flags=re.IGNORECASE)
                    low = name.lower()

            # 2. Remover caracteres espúrios
            name = name.strip(".,;:!?-_+=[]{}()|\\'\"/`~# ")
            # Remover letras soltas no início/fim (artifacts OCR como "K " ou " E")
            name = re.sub(r'^[a-zA-Z]\s+', '', name)
            name = re.sub(r'\s+[a-zA-Z]$', '', name)

            # 3. Tentar nome canônico
            lookup = " ".join(name.lower().split())
            canonical = CANONICAL_NAMES.get(lookup)
            if canonical:
                comp.name = canonical
            else:
                # Tentar substring match em CANONICAL_NAMES
                found = False
                for key, canon in CANONICAL_NAMES.items():
                    if key in lookup or lookup in key:
                        comp.name = canon
                        found = True
                        break
                if not found:
                    # 4. Title case inteligente (preservar siglas)
                    words = name.split()
                    cleaned = []
                    _SIGLAS = {
                        "rds", "ec2", "ecs", "eks", "elb", "alb", "nlb",
                        "s3", "sqs", "sns", "ses", "vpc", "iam", "kms",
                        "waf", "cdn", "api", "http", "https", "sql",
                        "dax", "mfa", "ssl", "tls", "dns", "tcp", "udp",
                    }
                    for w in words:
                        if w.lower() in _SIGLAS:
                            cleaned.append(w.upper())
                        elif w.isupper() and len(w) <= 4:
                            cleaned.append(w)
                        else:
                            cleaned.append(w.capitalize())
                    comp.name = " ".join(cleaned)

            if comp.name != original:
                logger.debug("  Nome limpo: '%s' → '%s'", original, comp.name)

        return components

    def _reclassify_after_cleanup(self, components: List[Component]) -> List[Component]:
        """Reclassifica componentes 'unknown' usando o nome já limpo.

        Após _clean_component_names, nomes como 'Amazon ElastiCache' ou
        'AWS KMS' estão legíveis e devem casar com keywords do COMPONENT_DATABASE.
        """
        for comp in components:
            if comp.component_type not in ("unknown", "application", "cloud_service"):
                continue
            new_type = self._classify_component(comp.name)
            if new_type not in ("unknown", "application"):
                logger.info("  Reclassificado: '%s' %s → %s",
                            comp.name, comp.component_type, new_type)
                comp.component_type = new_type
        return components

    @staticmethod
    def _deduplicate_components(components: List[Component]) -> List[Component]:
        """Remove componentes duplicados (mesmo tipo + bbox próximo).

        Quando o YOLO detecta o mesmo ícone em duas escalas, ou o OCR
        fallback cria um componente que já existe, ficam duplicatas.
        Mantém o de maior confiança.
        """
        if len(components) <= 1:
            return components

        # Ordenar por confiança decrescente — manter o melhor
        indexed = sorted(enumerate(components),
                         key=lambda ic: ic[1].confidence, reverse=True)
        keep = []
        removed = set()

        for i, comp_i in indexed:
            if i in removed:
                continue
            keep.append(comp_i)
            xi, yi, wi, hi = comp_i.bbox
            ci_cx, ci_cy = xi + wi / 2, yi + hi / 2

            for j, comp_j in indexed:
                if j in removed or j == i:
                    continue
                # Mesmo tipo ou ambos unknown
                same_type = (comp_i.component_type == comp_j.component_type)
                same_name = (comp_i.name.lower() == comp_j.name.lower())
                if not (same_type or same_name):
                    continue

                xj, yj, wj, hj = comp_j.bbox
                cj_cx, cj_cy = xj + wj / 2, yj + hj / 2
                dist = np.sqrt((ci_cx - cj_cx) ** 2 + (ci_cy - cj_cy) ** 2)

                # Threshold proporcional ao tamanho médio dos componentes
                avg_size = (wi + hi + wj + hj) / 4
                threshold = max(100, avg_size * 0.8)

                if dist < threshold:
                    logger.debug("  Dedup: removido '%s' (%s) dist=%.0f de '%s'",
                                 comp_j.name, comp_j.component_type,
                                 dist, comp_i.name)
                    removed.add(j)

        if removed:
            logger.info("Deduplicação: removidos %d componentes duplicados", len(removed))
        return keep

    # ═══════════════════════════════════════════════════════════════════
    # Pass 1 hierárquico: detecção de containers
    # ═══════════════════════════════════════════════════════════════════

    def _detect_container_regions(
        self, img_bgr: np.ndarray,
    ) -> List[Component]:
        """Pass 1 hierárquico: detecta containers e marca OCR de containers.

        Containers (VPC, Subnet, AZ, Resource Group) são retângulos grandes
        com labels de texto. Este método:
        1. Identifica textos OCR que classificam como container
        2. Marca esses índices em ``_container_ocr_indices`` para que
           não contaminem a associação de labels em Pass 2
        3. Tenta encontrar o retângulo do container via contornos
        4. Cria Components de tipo container
        """
        h_img, w_img = img_bgr.shape[:2]
        containers: List[Component] = []

        # Agrupar OCR multi-linha (containers podem ter nomes de 2+ palavras)
        grouped = self._group_multiline_ocr(self.ocr_results)

        for g_bbox, g_text, g_conf in grouped:
            if self._is_noise(g_text):
                continue
            comp_type = self._classify_component(g_text)
            if comp_type not in CONTAINER_TYPES:
                continue

            # Marcar todos os OCR individuais que contribuíram para este grupo
            xs = [p[0] for p in g_bbox]
            ys = [p[1] for p in g_bbox]
            g_x1, g_y1 = min(xs), min(ys)
            g_x2, g_y2 = max(xs), max(ys)

            for idx, (ocr_bbox, text, conf) in enumerate(self.ocr_results):
                ox, oy = self._ocr_center(ocr_bbox)
                if (g_x1 - 15 <= ox <= g_x2 + 15 and
                        g_y1 - 15 <= oy <= g_y2 + 15):
                    self._container_ocr_indices.add(idx)

            # Encontrar retângulo do container
            text_rect = (int(g_x1), int(g_y1),
                         int(g_x2 - g_x1), int(g_y2 - g_y1))
            container_rect = self._find_container_rect(img_bgr, text_rect)

            if container_rect is None:
                container_rect = text_rect

            containers.append(Component(
                name=g_text,
                component_type=comp_type,
                bbox=container_rect,
                confidence=g_conf * 0.8,
            ))

        # Marcar OCR individuais de container (textos que não agruparam)
        for idx, (ocr_bbox, text, conf) in enumerate(self.ocr_results):
            if idx in self._container_ocr_indices:
                continue
            if self._is_noise(text):
                continue
            comp_type = self._classify_component(text)
            if comp_type in CONTAINER_TYPES:
                self._container_ocr_indices.add(idx)

        if containers:
            logger.info(
                "Hierárquico Pass 1: %d containers, %d OCR indices marcados",
                len(containers), len(self._container_ocr_indices),
            )

        return containers

    def _find_container_rect(
        self,
        img_bgr: np.ndarray,
        text_bbox: Tuple[int, int, int, int],
    ) -> Optional[Tuple[int, int, int, int]]:
        """Encontra o retângulo de container que contém o texto dado.

        Busca contornos grandes e retangulares que envolvem o texto,
        priorizando o menor retângulo que contenha o label do container.
        Suporta bordas tracejadas (dashed) via dilatação morfológica.
        """
        h_img, w_img = img_bgr.shape[:2]
        tx, ty, tw, th = text_bbox
        tcx, tcy = tx + tw / 2, ty + th / 2

        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 30, 100)

        # Dilatar para conectar bordas tracejadas (dashed borders)
        kernel = np.ones((5, 5), np.uint8)
        dilated = cv2.dilate(edges, kernel, iterations=2)

        contours, _ = cv2.findContours(
            dilated, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE,
        )

        best: Optional[Tuple[int, int, int, int]] = None
        best_area = float("inf")
        min_area = w_img * h_img * 0.02  # Pelo menos 2% da imagem

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < min_area or area > w_img * h_img * 0.9:
                continue

            x, y, w, h = cv2.boundingRect(cnt)
            rect_area = w * h
            if rect_area == 0:
                continue

            # Deve ser suficientemente retangular
            if area / rect_area < 0.4:
                continue

            # Deve conter o texto
            if not (x <= tcx <= x + w and y <= tcy <= y + h):
                continue

            # Preferir o menor container que contenha o texto
            if rect_area < best_area:
                best_area = rect_area
                best = (x, y, w, h)

        return best

    # ═══════════════════════════════════════════════════════════════════
    # Pass 3: Template matching
    # ═══════════════════════════════════════════════════════════════════

    def _load_icon_templates(
        self,
    ) -> Dict[str, List[Tuple[np.ndarray, Optional[np.ndarray], str]]]:
        """Carrega ícones de referência de ``icons_classified/`` para template matching.

        Retorna dict mapeando tipo_componente → [(gray_img, mask, filename), ...].
        Apenas ícones oficiais (prefixo ``Arch_``, ``Res_``, ou nomes conhecidos)
        são carregados, limitados a 5 por tipo para performance.
        """
        templates: Dict[str, list] = {}

        if not os.path.isdir(ICONS_DIR):
            logger.warning("Diretório de ícones não encontrado: %s", ICONS_DIR)
            return templates

        _OFFICIAL_PREFIXES = (
            "Arch_", "Res_", "Public-", "Private-",
            "Virtual-", "AWS-",
        )

        for comp_type in os.listdir(ICONS_DIR):
            type_dir = os.path.join(ICONS_DIR, comp_type)
            if not os.path.isdir(type_dir):
                continue

            type_templates: list = []
            for fname in sorted(os.listdir(type_dir)):
                if not fname.lower().endswith(".png"):
                    continue
                # Apenas ícones oficiais (não sintéticos de treino)
                if not any(fname.startswith(p) for p in _OFFICIAL_PREFIXES):
                    continue

                fpath = os.path.join(type_dir, fname)
                img = cv2.imread(fpath, cv2.IMREAD_UNCHANGED)
                if img is None:
                    continue

                # Converter para grayscale
                if len(img.shape) == 3 and img.shape[2] == 4:
                    gray = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY)
                    mask = img[:, :, 3]
                elif len(img.shape) == 3:
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    mask = None
                else:
                    gray = img
                    mask = None

                type_templates.append((gray, mask, fname))
                if len(type_templates) >= 5:
                    break

            if type_templates:
                templates[comp_type] = type_templates

        total = sum(len(v) for v in templates.values())
        logger.info(
            "Template matching: %d tipos, %d templates carregados",
            len(templates), total,
        )
        return templates

    def _apply_template_matching(
        self,
        components: List[Component],
        img_bgr: np.ndarray,
    ) -> List[Component]:
        """Pass 3: refina componentes unknown/baixa confiança via template matching.

        Para cada componente com tipo ``unknown`` ou confiança < 0.5,
        recorta a região do bbox e compara com ícones de referência de
        ``icons_classified/`` usando ``cv2.matchTemplate`` em múltiplas escalas.
        """
        # Lazy load templates
        if self._icon_templates is None:
            self._icon_templates = self._load_icon_templates()

        if not self._icon_templates:
            return components

        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        h_img, w_img = gray.shape[:2]

        refined = 0
        for comp in components:
            # Apenas refinar unknown/low-conf
            if (comp.component_type not in ("unknown", "application", "cloud_service")
                    and comp.confidence >= 0.5):
                continue

            x, y, w, h = comp.bbox
            # Expandir região para matching
            margin = max(25, int(max(w, h) * 0.3))
            rx1 = max(0, x - margin)
            ry1 = max(0, y - margin)
            rx2 = min(w_img, x + w + margin)
            ry2 = min(h_img, y + h + margin)

            region = gray[ry1:ry2, rx1:rx2]
            if region.shape[0] < 30 or region.shape[1] < 30:
                continue

            best_type: Optional[str] = None
            best_score = 0.55  # Threshold mínimo

            for comp_type, templates in self._icon_templates.items():
                for tmpl_gray, tmpl_mask, tmpl_name in templates:
                    for scale in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
                        th, tw = tmpl_gray.shape[:2]
                        new_h = int(th * scale)
                        new_w = int(tw * scale)

                        if (new_h >= region.shape[0]
                                or new_w >= region.shape[1]
                                or new_h < 10 or new_w < 10):
                            continue

                        scaled = cv2.resize(tmpl_gray, (new_w, new_h))

                        try:
                            result = cv2.matchTemplate(
                                region, scaled, cv2.TM_CCOEFF_NORMED,
                            )
                            _, max_val, _, _ = cv2.minMaxLoc(result)

                            if max_val > best_score:
                                best_score = max_val
                                best_type = comp_type
                        except cv2.error:
                            continue

            if best_type:
                logger.info(
                    "  Template match: '%s' %s → %s (score=%.2f)",
                    comp.name, comp.component_type, best_type, best_score,
                )
                comp.component_type = best_type
                refined += 1

        if refined:
            logger.info("Template matching: %d componentes refinados", refined)

        return components

    # ═══════════════════════════════════════════════════════════════════
    # Pass 4: LLM correção final
    # ═══════════════════════════════════════════════════════════════════

    def _apply_llm_final_correction(
        self, components: List[Component],
    ) -> List[Component]:
        """Pass 4: LLM valida coerência nome↔tipo no conjunto completo.

        Envia a lista inteira ao LLM para detectar combinações implausíveis
        (ex.: subnet chamado 'Application Load Balancer') e corrigir.
        """
        if not components or not self.llm_reviewer:
            return components

        logger.info("LLM correção final: validando %d componentes…", len(components))

        comp_lines = []
        for i, c in enumerate(components):
            comp_lines.append(
                f"{i}. name='{c.name}', type='{c.component_type}'"
            )

        system_prompt = (
            "You are an expert in cloud architecture diagrams (AWS, Azure, GCP). "
            "You receive a list of components detected automatically from a diagram. "
            "Each has a name (from OCR) and a classified type.\n\n"
            "Some name↔type combinations may be WRONG. For example:\n"
            "- A component typed 'subnet' but named 'Application Load Balancer' is wrong\n"
            "- A component typed 'database' but named 'CloudWatch' is wrong\n"
            "- A component typed 'unknown' should be classified if the name is recognizable\n\n"
            "Review ALL components. For each that needs correction, suggest the right type "
            f"from: {COMPONENT_CLASSES}\n\n"
            "Respond ONLY with JSON:\n"
            '{"corrections": [{"index": <0-based>, "corrected_type": "<type>", '
            '"reason": "<brief>"}]}'
        )

        prompt = (
            "Components detected in architecture diagram:\n"
            + "\n".join(comp_lines)
            + "\n\nIdentify any implausible name↔type combinations."
        )

        try:
            parsed = self.llm_reviewer._call_llm(
                prompt, system_prompt=system_prompt,
            )
        except Exception as exc:
            logger.warning("Erro na correção final LLM: %s", exc)
            return components

        if not parsed or "corrections" not in parsed:
            logger.info("  LLM: nenhuma correção sugerida")
            return components

        applied = 0
        for corr in parsed["corrections"]:
            idx = corr.get("index", -1)
            new_type = corr.get("corrected_type", "")
            if (0 <= idx < len(components)
                    and new_type in COMPONENT_CLASSES
                    and new_type != components[idx].component_type):
                logger.info(
                    "  LLM correção: '%s' %s → %s (%s)",
                    components[idx].name,
                    components[idx].component_type,
                    new_type,
                    corr.get("reason", ""),
                )
                components[idx].component_type = new_type
                applied += 1

        logger.info("LLM correção final: %d correções aplicadas", applied)
        return components

    # ═══════════════════════════════════════════════════════════════════
    # Filtro final de artefatos
    # ═══════════════════════════════════════════════════════════════════

    @staticmethod
    def _remove_artifacts(
        components: List[Component],
        img_bgr: np.ndarray,
    ) -> List[Component]:
        """Remove artefatos visuais que não são componentes reais.

        Filtros aplicados:
        1. Círculos numerados (ícones "1", "2", "3"… usados para legendas)
        2. Bboxes muito pequenos (ruído de detecção)
        3. Componentes cujo nome é puramente numérico
        4. Bboxes que cobrem >40% da imagem (provavelmente containers/fundo)
        5. Componentes com nome vazio ou genérico sem significado
        """
        h_img, w_img = img_bgr.shape[:2]
        img_area = h_img * w_img
        filtered: List[Component] = []
        removed = 0

        for comp in components:
            x, y, w, h = comp.bbox
            comp_area = w * h
            name_clean = comp.name.strip()

            # 1. Nome puramente numérico (círculos numerados)
            if re.match(r'^\d{1,3}$', name_clean):
                logger.debug("  Artefato removido (numérico): '%s'", name_clean)
                removed += 1
                continue

            # 2. Bbox muito pequeno (< 400px²)
            if comp_area < 400:
                logger.debug("  Artefato removido (muito pequeno): '%s' %dx%d",
                             name_clean, w, h)
                removed += 1
                continue

            # 3. Bbox cobre >40% da imagem (container/fundo) — exceto containers
            if (comp_area > img_area * 0.40
                    and comp.component_type not in (
                        "vpc", "subnet", "availability_zone",
                        "resource_group", "cloud_service")):
                logger.debug("  Artefato removido (muito grande): '%s' %.0f%%",
                             name_clean, comp_area / img_area * 100)
                removed += 1
                continue

            # 4. Nome vazio ou single char
            if len(name_clean) <= 1:
                logger.debug("  Artefato removido (nome vazio): '%s'", name_clean)
                removed += 1
                continue

            # 5. Componente com tipo e nome genéricos sem valor analítico
            if (comp.component_type == "unknown"
                    and len(name_clean) <= 3
                    and not re.match(r'^[A-Z]{2,3}$', name_clean)):
                logger.debug("  Artefato removido (genérico): '%s'", name_clean)
                removed += 1
                continue

            # 6. Detectar círculos numerados pela forma: bbox quase quadrado
            #    + pequeno + nome é número
            if (0.7 <= w / max(h, 1) <= 1.4
                    and comp_area < 3000
                    and re.match(r'^\d+$', name_clean)):
                logger.debug("  Artefato removido (círculo numerado): '%s'",
                             name_clean)
                removed += 1
                continue

            filtered.append(comp)

        if removed:
            logger.info("Filtro de artefatos: %d removidos", removed)
        return filtered

    def _apply_llm_ocr_correction(self, ocr_results: list) -> list:
        """Aplica correção LLM nos textos OCR antes da classificação."""
        if not ocr_results or not self.llm_reviewer:
            return ocr_results

        logger.info("Aplicando correção LLM de OCR em %d textos…", len(ocr_results))

        # Extrair textos, corrigir em batch, substituir
        texts = [text for _, text, _ in ocr_results]
        try:
            corrected_texts = self.llm_reviewer.correct_ocr_batch(texts)
            corrected_results = []
            for (bbox, original, conf), corrected in zip(ocr_results, corrected_texts):
                corrected_results.append((bbox, corrected, conf))
            return corrected_results
        except Exception as exc:
            logger.warning("Erro na correção OCR via LLM: %s", exc)
            return ocr_results

    # ═══════════════════════════════════════════════════════════════════
    # Conexões e visualizações
    # ═══════════════════════════════════════════════════════════════════

    def detect_connections(self, components: List[Component], image_path: str) -> None:
        """Detecta conexões entre componentes via linhas na imagem.

        Melhorias sobre a versão anterior:
        - Usa distância ao **bbox** (não apenas ao centro) para detectar
          linhas que tocam as bordas de um componente.
        - Tolerância proporcional ao tamanho do componente (componentes
          maiores aceitam linhas mais distantes).
        - Detecção de setas (arrowheads) via contornos triangulares
          para complementar HoughLinesP.
        - Agrupa segmentos colineares para capturar linhas que o
          HoughLinesP quebrou em múltiplos pedaços.
        """
        img = cv2.imread(image_path)
        if img is None:
            return
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)

        # Detectar linhas com parâmetros mais permissivos e gap maior
        lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180,
            threshold=60, minLineLength=30, maxLineGap=25,
        )
        if lines is None:
            lines = []

        # Também detectar setas (triângulos pequenos) como indicadores de conexão
        arrow_points = self._detect_arrowheads(edges)

        # Construir conjunto de segmentos (das linhas + setas)
        segments = []
        for line in lines:
            lx1, ly1, lx2, ly2 = line[0]
            segments.append((lx1, ly1, lx2, ly2))

        # Agrupar segmentos colineares próximos em linhas longas
        merged = self._merge_collinear_segments(segments)

        # Para cada segmento, encontrar componentes conectados
        connection_votes: Dict[tuple, int] = {}  # (comp_i, comp_j) → votes

        for lx1, ly1, lx2, ly2 in merged:
            touching: List[int] = []
            for idx, comp in enumerate(components):
                if self._line_touches_bbox(
                    (lx1, ly1), (lx2, ly2), comp.bbox
                ):
                    touching.append(idx)

            # Registrar votos para cada par
            for a in range(len(touching)):
                for b in range(a + 1, len(touching)):
                    pair = (min(touching[a], touching[b]),
                            max(touching[a], touching[b]))
                    connection_votes[pair] = connection_votes.get(pair, 0) + 1

        # Votos de setas: cada ponta de seta próxima a um componente
        # reforça conexões com outros componentes na mesma linha
        for ax, ay in arrow_points:
            nearest_idx = self._nearest_component_to_point(
                ax, ay, components, max_dist=60,
            )
            if nearest_idx is not None:
                for idx, comp in enumerate(components):
                    if idx == nearest_idx:
                        continue
                    cx, cy, cw, ch = comp.bbox
                    cc = (cx + cw / 2, cy + ch / 2)
                    dist = np.sqrt((ax - cc[0]) ** 2 + (ay - cc[1]) ** 2)
                    if dist < max(cw, ch) * 3:
                        pair = (min(nearest_idx, idx), max(nearest_idx, idx))
                        connection_votes[pair] = connection_votes.get(pair, 0) + 1

        # Aplicar conexões com pelo menos 1 voto
        for (i, j), votes in connection_votes.items():
            if components[j] not in components[i].connections:
                components[i].connections.append(components[j])
            if components[i] not in components[j].connections:
                components[j].connections.append(components[i])

        logger.info(
            "Conexões: %d pares detectados a partir de %d segmentos + %d setas",
            len(connection_votes), len(merged), len(arrow_points),
        )

    # ── Helpers de conexão ─────────────────────────────────────────

    @staticmethod
    def _line_touches_bbox(
        p1: Tuple[int, int],
        p2: Tuple[int, int],
        bbox: Tuple[int, int, int, int],
    ) -> bool:
        """Verifica se alguma extremidade da linha está próxima ao bbox.

        Usa distância ao retângulo (não ao centro), com tolerância
        proporcional ao tamanho do componente.
        """
        bx, by, bw, bh = bbox
        # Margem proporcional: min 25px, max 15% da maior dimensão
        margin = max(25, int(max(bw, bh) * 0.15))
        # Bbox expandido
        ex1, ey1 = bx - margin, by - margin
        ex2, ey2 = bx + bw + margin, by + bh + margin

        for px, py in [p1, p2]:
            if ex1 <= px <= ex2 and ey1 <= py <= ey2:
                return True
        return False

    @staticmethod
    def _nearest_component_to_point(
        px: float, py: float,
        components: list,
        max_dist: float = 60,
    ) -> Optional[int]:
        """Retorna o índice do componente mais próximo a um ponto."""
        best_idx = None
        best_d = max_dist
        for idx, comp in enumerate(components):
            cx, cy, cw, ch = comp.bbox
            # Distância ao bbox (não ao centro)
            dx = max(cx - px, 0, px - (cx + cw))
            dy = max(cy - py, 0, py - (cy + ch))
            d = np.sqrt(dx * dx + dy * dy)
            if d < best_d:
                best_d = d
                best_idx = idx
        return best_idx

    @staticmethod
    def _detect_arrowheads(edges: np.ndarray) -> List[Tuple[int, int]]:
        """Detecta pontas de seta como triângulos pequenos na imagem de bordas."""
        contours, _ = cv2.findContours(
            edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE,
        )
        arrow_points: List[Tuple[int, int]] = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 30 or area > 2000:
                continue
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.04 * peri, True)
            if 3 <= len(approx) <= 5:
                M = cv2.moments(cnt)
                if M["m00"] > 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    arrow_points.append((cx, cy))
        return arrow_points

    @staticmethod
    def _merge_collinear_segments(
        segments: List[Tuple[int, int, int, int]],
        angle_tol: float = 10.0,
        gap_tol: float = 40.0,
    ) -> List[Tuple[int, int, int, int]]:
        """Agrupa segmentos quase colineares e próximos em linhas maiores."""
        if not segments:
            return []

        def seg_angle(s):
            dx = s[2] - s[0]
            dy = s[3] - s[1]
            return np.degrees(np.arctan2(dy, dx)) % 180

        def seg_midpoint(s):
            return ((s[0] + s[2]) / 2, (s[1] + s[3]) / 2)

        merged = list(segments)
        changed = True
        max_iters = 5  # limitar iterações para performance
        while changed and max_iters > 0:
            max_iters -= 1
            changed = False
            new_merged = []
            used = set()
            for i in range(len(merged)):
                if i in used:
                    continue
                best_j = None
                for j in range(i + 1, len(merged)):
                    if j in used:
                        continue
                    a1 = seg_angle(merged[i])
                    a2 = seg_angle(merged[j])
                    angle_diff = min(abs(a1 - a2), 180 - abs(a1 - a2))
                    if angle_diff > angle_tol:
                        continue
                    # Verificar proximidade das pontas
                    ends_i = [(merged[i][0], merged[i][1]),
                              (merged[i][2], merged[i][3])]
                    ends_j = [(merged[j][0], merged[j][1]),
                              (merged[j][2], merged[j][3])]
                    min_gap = min(
                        np.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2)
                        for a in ends_i for b in ends_j
                    )
                    if min_gap <= gap_tol:
                        best_j = j
                        break
                if best_j is not None:
                    # Merge: pegar as duas pontas mais distantes
                    all_pts = [
                        (merged[i][0], merged[i][1]),
                        (merged[i][2], merged[i][3]),
                        (merged[best_j][0], merged[best_j][1]),
                        (merged[best_j][2], merged[best_j][3]),
                    ]
                    max_d, pa, pb = 0, all_pts[0], all_pts[1]
                    for a in range(len(all_pts)):
                        for b in range(a+1, len(all_pts)):
                            d = np.sqrt((all_pts[a][0]-all_pts[b][0])**2 +
                                        (all_pts[a][1]-all_pts[b][1])**2)
                            if d > max_d:
                                max_d = d
                                pa, pb = all_pts[a], all_pts[b]
                    new_merged.append((pa[0], pa[1], pb[0], pb[1]))
                    used.add(i)
                    used.add(best_j)
                    changed = True
                else:
                    new_merged.append(merged[i])
            merged = new_merged
        return merged

    def visualize_detections(
        self,
        image_path: str,
        components: List[Component],
        output_path: Optional[str] = None,
    ) -> np.ndarray:
        """Desenha bboxes e labels na imagem."""
        img = cv2.imread(image_path)
        h_img, w_img = img.shape[:2]

        for comp in sorted(components, key=lambda c: c.bbox[1]):
            x, y, w, h = comp.bbox
            color = (0, 255, 0) if comp.component_type != "unknown" else (0, 0, 255)
            cv2.rectangle(img, (x, y), (x + w, y + h), color, 2)

            label = f"{comp.component_type}: {comp.name}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            (tw, th), _ = cv2.getTextSize(label, font, 0.5, 2)
            lx = max(5, min(x, w_img - tw - 5))
            ly = y - 10 if y - 10 - th > 5 else y + h + th + 10
            ly = max(th + 5, min(ly, h_img - 5))

            overlay = img.copy()
            cv2.rectangle(overlay, (lx - 2, ly - th - 2), (lx + tw + 2, ly + 4), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.6, img, 0.4, 0, img)
            cv2.putText(img, label, (lx, ly), font, 0.5, color, 2)

        if output_path:
            cv2.imwrite(output_path, img)
        return img

    def visualize_ocr(
        self,
        image_path: str,
        ocr_results: list,
        output_path: Optional[str] = None,
    ) -> np.ndarray:
        """Visualiza textos detectados pelo OCR."""
        img = cv2.imread(image_path)
        for bbox, text, conf in ocr_results:
            pts = np.array(bbox, dtype=np.int32)
            cv2.polylines(img, [pts], True, (255, 0, 0), 2)
            xm = int(min(p[0] for p in bbox))
            ym = int(min(p[1] for p in bbox))
            label = f"{text} ({conf:.2f})"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(img, (xm, ym - th - 10), (xm + tw, ym - 5), (255, 0, 0), -1)
            cv2.putText(img, label, (xm, ym - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        info = f"OCR: {len(ocr_results)} textos detectados"
        cv2.rectangle(img, (10, 10), (400, 40), (0, 0, 0), -1)
        cv2.putText(img, info, (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        if output_path:
            cv2.imwrite(output_path, img)
        return img
