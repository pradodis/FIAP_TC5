"""
Gerador Sintético de Dataset YOLO para Ícones AWS
===================================================

Gera diagramas sintéticos com ícones AWS oficiais posicionados
aleatoriamente, produzindo imagens + labels YOLO automaticamente.

Pipeline:
  1. Carrega ícones PNG de um diretório (organizados por classe)
  2. Gera imagens compostas com ícones em posições aleatórias
  3. Adiciona variações (rotação, escala, cor de fundo, ruído)
  4. Salva labels YOLO automaticamente (bbox exato)
  5. Divide em train/val/test e gera dataset.yaml

Uso:
  python synthetic_dataset_generator.py --icons icons_aws --output yolo_dataset --count 500
  python synthetic_dataset_generator.py --icons icons_aws --output yolo_dataset --count 1000 --img-size 896
"""

from __future__ import annotations

import argparse
import math
import os
import random
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import yaml

from config import COMPONENT_CLASSES, get_logger, setup_logging

logger = get_logger(__name__)

# ────────────────────────────────────────────────────────────────────
# Mapeamento: classe → pastas de ícones / nomes de arquivo prováveis
# ────────────────────────────────────────────────────────────────────

ICON_CLASS_MAP: Dict[str, List[str]] = {
    "load_balancer":    ["Elastic-Load-Balancing", "ELB", "ALB", "NLB", "load-balancer", "Load Balancer", "load_balancer"],
    "database":         ["RDS", "DynamoDB", "Aurora", "Database", "database", "Neptune", "DocumentDB", "Redshift"],
    "cache":            ["ElastiCache", "Memcached", "Redis", "DAX", "cache"],
    "compute":          ["EC2", "Lambda", "Fargate", "Batch", "compute", "Lightsail", "Elastic-Beanstalk"],
    "storage":          ["S3", "EFS", "FSx", "EBS", "Storage-Gateway", "storage", "Backup"],
    "api":              ["API-Gateway", "AppSync", "api", "API Gateway"],
    "user":             ["user", "users", "client", "Cliente"],
    "cdn":              ["CloudFront", "cdn", "CDN"],
    "waf":              ["WAF", "Shield", "waf", "Firewall"],
    "monitoring":       ["CloudWatch", "CloudTrail", "X-Ray", "monitoring", "Monitor"],
    "security":         ["IAM", "Cognito", "KMS", "Secrets-Manager", "security", "GuardDuty", "Inspector", "Macie"],
    "backup":           ["Backup", "backup", "AWS-Backup"],
    "auto_scaling":     ["Auto-Scaling", "auto_scaling", "Auto Scaling", "Scaling"],
    "vpc":              ["VPC", "vpc", "Virtual-Private-Cloud"],
    "subnet":           ["Subnet", "subnet", "Public-Subnet", "Private-Subnet"],
    "availability_zone":["Availability-Zone", "AZ", "availability_zone", "Region"],
    "message_queue":    ["SQS", "SNS", "MQ", "Kinesis", "EventBridge", "message_queue"],
    "container":        ["ECS", "EKS", "ECR", "container", "Docker"],
    "cloud_service":    ["AWS", "Cloud", "cloud_service", "aws"],
    "server":           ["server", "Server", "Instance", "Host"],
    "email":            ["SES", "email", "Email", "WorkMail"],
    "application":      ["application", "app", "Amplify", "App"],
}


# ────────────────────────────────────────────────────────────────────
# Augmentações
# ────────────────────────────────────────────────────────────────────

def random_background(h: int, w: int) -> np.ndarray:
    """Gera fundo aleatório (branco, cinza claro, grid, gradiente)."""
    bg_type = random.choice(["white", "light_gray", "grid", "gradient", "noisy_white"])

    if bg_type == "white":
        img = np.full((h, w, 3), 255, dtype=np.uint8)
    elif bg_type == "light_gray":
        v = random.randint(230, 250)
        img = np.full((h, w, 3), v, dtype=np.uint8)
    elif bg_type == "grid":
        img = np.full((h, w, 3), 255, dtype=np.uint8)
        step = random.choice([40, 60, 80])
        color = (random.randint(210, 240),) * 3
        for x in range(0, w, step):
            cv2.line(img, (x, 0), (x, h), color, 1)
        for y in range(0, h, step):
            cv2.line(img, (0, y), (w, y), color, 1)
    elif bg_type == "gradient":
        img = np.zeros((h, w, 3), dtype=np.uint8)
        c1 = np.array([random.randint(230, 255)] * 3)
        c2 = np.array([random.randint(240, 255)] * 3)
        for y in range(h):
            ratio = y / max(h - 1, 1)
            img[y, :] = (c1 * (1 - ratio) + c2 * ratio).astype(np.uint8)
    else:  # noisy_white
        img = np.full((h, w, 3), 255, dtype=np.uint8)
        noise = np.random.randint(-8, 8, (h, w, 3), dtype=np.int16)
        img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    return img


def augment_icon(icon: np.ndarray, target_size: int) -> Tuple[np.ndarray, np.ndarray]:
    """Aplica augmentações a um ícone e retorna (BGRA icon, alpha mask)."""
    h, w = icon.shape[:2]

    # Escala aleatória
    scale = random.uniform(0.7, 1.3)
    new_size = max(16, int(target_size * scale))
    icon = cv2.resize(icon, (new_size, new_size), interpolation=cv2.INTER_AREA)

    # Rotação leve (diagramas de arquitetura raramente têm rotação forte)
    if random.random() < 0.15:
        angle = random.uniform(-8, 8)
        center = (new_size // 2, new_size // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        icon = cv2.warpAffine(icon, M, (new_size, new_size),
                              borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))

    # Brilho/contraste
    if random.random() < 0.3:
        alpha_c = random.uniform(0.85, 1.15)
        beta = random.randint(-15, 15)
        bgr = icon[:, :, :3].astype(np.float32) * alpha_c + beta
        icon[:, :, :3] = np.clip(bgr, 0, 255).astype(np.uint8)

    # Separar canal alpha
    if icon.shape[2] == 4:
        alpha = icon[:, :, 3]
        bgr = icon[:, :, :3]
    else:
        alpha = np.full(icon.shape[:2], 255, dtype=np.uint8)
        bgr = icon

    return bgr, alpha


def add_label_text(img: np.ndarray, text: str, x: int, y: int, w: int, h: int) -> None:
    """Adiciona texto de label abaixo do ícone (simula diagrama real)."""
    if random.random() < 0.6:  # 60% chance de ter label
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = random.uniform(0.35, 0.55)
        thickness = 1
        (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
        tx = x + (w - tw) // 2
        ty = y + h + th + random.randint(3, 10)
        if ty < img.shape[0] - 5:
            color = (random.randint(0, 80),) * 3
            cv2.putText(img, text, (tx, ty), font, font_scale, color, thickness)


def add_connection_lines(img: np.ndarray, placed: List[Tuple[int, int, int, int]]) -> None:
    """Adiciona linhas de conexão entre componentes (simula diagrama real)."""
    if len(placed) < 2:
        return
    n_lines = random.randint(1, min(len(placed), 6))
    for _ in range(n_lines):
        i, j = random.sample(range(len(placed)), 2)
        x1 = placed[i][0] + placed[i][2] // 2
        y1 = placed[i][1] + placed[i][3] // 2
        x2 = placed[j][0] + placed[j][2] // 2
        y2 = placed[j][1] + placed[j][3] // 2
        color = random.choice([(0, 0, 0), (100, 100, 100), (0, 0, 200), (0, 128, 0)])
        thickness = random.choice([1, 2])

        # Linha reta ou com ângulo
        if random.random() < 0.5:
            cv2.line(img, (x1, y1), (x2, y2), color, thickness)
            # Seta na ponta
            if random.random() < 0.5:
                cv2.arrowedLine(img, (x1, y1), (x2, y2), color, thickness, tipLength=0.05)
        else:
            mid_x = (x1 + x2) // 2
            cv2.line(img, (x1, y1), (mid_x, y1), color, thickness)
            cv2.line(img, (mid_x, y1), (mid_x, y2), color, thickness)
            cv2.line(img, (mid_x, y2), (x2, y2), color, thickness)
            # Seta na ponta
            if random.random() < 0.5:
                cv2.arrowedLine(img, (mid_x, y2), (x2, y2), color, thickness, tipLength=0.05)


def add_container_boxes(img: np.ndarray) -> None:
    """Adiciona retângulos de container (VPC, subnet, AZ) como fundo."""
    h, w = img.shape[:2]
    n_boxes = random.randint(0, 3)
    for _ in range(n_boxes):
        x1 = random.randint(10, w // 3)
        y1 = random.randint(10, h // 3)
        x2 = random.randint(x1 + w // 4, min(x1 + w * 2 // 3, w - 10))
        y2 = random.randint(y1 + h // 4, min(y1 + h * 2 // 3, h - 10))
        color = random.choice([
            (200, 230, 200),  # verde claro (VPC)
            (200, 220, 240),  # azul claro (subnet)
            (240, 230, 200),  # bege (AZ)
            (230, 200, 200),  # rosa claro
        ])
        cv2.rectangle(img, (x1, y1), (x2, y2), color, -1)
        border = tuple(max(0, c - 60) for c in color)
        cv2.rectangle(img, (x1, y1), (x2, y2), border, 2, lineType=cv2.LINE_AA)
        # Label do container
        labels = ["VPC", "Public Subnet", "Private Subnet",
                  "Availability Zone A", "Availability Zone B", "Region"]
        if random.random() < 0.5:
            font = cv2.FONT_HERSHEY_SIMPLEX
            cv2.putText(img, random.choice(labels), (x1 + 5, y1 + 18),
                        font, 0.45, border, 1)


# ────────────────────────────────────────────────────────────────────
# Core: Gerador de imagens sintéticas
# ────────────────────────────────────────────────────────────────────

class SyntheticDatasetGenerator:
    """Gera dataset YOLO com composição sintética de ícones AWS."""

    def __init__(
        self,
        icons_dir: str,
        output_dir: str,
        img_size: int = 640,
        min_icons: int = 3,
        max_icons: int = 15,
        icon_size_range: Tuple[int, int] = (40, 100),
    ):
        self.icons_dir = Path(icons_dir)
        self.output_dir = Path(output_dir)
        self.img_size = img_size
        self.min_icons = min_icons
        self.max_icons = max_icons
        self.icon_size_range = icon_size_range

        # Carregar ícones organizados por classe
        self.icon_bank: Dict[int, List[np.ndarray]] = {}
        self.class_names: Dict[int, str] = {}
        self._load_icons()

    def _load_icons(self) -> None:
        """Carrega ícones do diretório organizado por subpastas ou nome."""
        if not self.icons_dir.exists():
            raise FileNotFoundError(f"Diretorio de icones nao encontrado: {self.icons_dir}")

        loaded = 0
        # Tentar carregar por subpasta (icons_dir/load_balancer/*.png)
        for cls_idx, cls_name in enumerate(COMPONENT_CLASSES):
            if cls_name == "unknown":
                continue
            self.class_names[cls_idx] = cls_name
            self.icon_bank[cls_idx] = []

            # Buscar em subpastas com nome da classe
            cls_dir = self.icons_dir / cls_name
            if cls_dir.is_dir():
                for f in cls_dir.glob("*.png"):
                    icon = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
                    if icon is not None:
                        self.icon_bank[cls_idx].append(icon)
                        loaded += 1
                continue

            # Buscar por keywords no nome do arquivo
            keywords = ICON_CLASS_MAP.get(cls_name, [cls_name])
            for f in self.icons_dir.rglob("*.png"):
                fname = f.stem.lower().replace("-", " ").replace("_", " ")
                for kw in keywords:
                    if kw.lower().replace("-", " ").replace("_", " ") in fname:
                        icon = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
                        if icon is not None:
                            self.icon_bank[cls_idx].append(icon)
                            loaded += 1
                        break

        # Remover classes sem ícones
        empty = [k for k, v in self.icon_bank.items() if not v]
        for k in empty:
            del self.icon_bank[k]
            del self.class_names[k]

        n_classes = len(self.icon_bank)
        logger.info("Icones carregados: %d imagens em %d classes", loaded, n_classes)

        if n_classes == 0:
            print("\n[ERRO] Nenhum icone encontrado!")
            print(f"  Diretorio: {self.icons_dir}")
            print("  Organize os icones em subpastas por classe:")
            print("    icons_aws/")
            for cls in list(COMPONENT_CLASSES)[:5]:
                print(f"      {cls}/")
                print(f"        icone1.png")
            print("      ...")
            print("\n  Ou coloque PNGs com nomes descritivos:")
            print("    icons_aws/")
            print("      Elastic-Load-Balancing.png  -> load_balancer")
            print("      RDS.png                     -> database")
            print("      CloudFront.png              -> cdn")
            raise ValueError("Nenhum icone encontrado")

        for cls_idx in sorted(self.icon_bank):
            print(f"  {self.class_names[cls_idx]:25s} {len(self.icon_bank[cls_idx]):3d} icones")

    # ── Composição de uma imagem ──────────────────────────────────

    def _generate_one(self) -> Tuple[np.ndarray, List[Tuple[int, float, float, float, float]]]:
        """Gera uma imagem sintética com labels YOLO.

        Returns:
            (image_bgr, labels) onde labels é lista de (class_id, cx, cy, w, h) normalizado.
        """
        sz = self.img_size
        img = random_background(sz, sz)

        # Containers de fundo
        add_container_boxes(img)

        n_icons = random.randint(self.min_icons, self.max_icons)
        labels: List[Tuple[int, float, float, float, float]] = []
        placed_boxes: List[Tuple[int, int, int, int]] = []

        available_classes = list(self.icon_bank.keys())

        for _ in range(n_icons):
            cls_idx = random.choice(available_classes)
            icon_src = random.choice(self.icon_bank[cls_idx])

            target_size = random.randint(*self.icon_size_range)
            bgr, alpha = augment_icon(icon_src.copy(), target_size)
            ih, iw = bgr.shape[:2]

            # Posicionar sem overlap excessivo
            margin = 10
            max_attempts = 30
            placed = False

            for _ in range(max_attempts):
                x = random.randint(margin, max(margin + 1, sz - iw - margin))
                y = random.randint(margin, max(margin + 1, sz - ih - margin))

                # Verificar overlap
                overlap = False
                for px, py, pw, ph in placed_boxes:
                    # IoU simplificado
                    ix1 = max(x, px)
                    iy1 = max(y, py)
                    ix2 = min(x + iw, px + pw)
                    iy2 = min(y + ih, py + ph)
                    if ix2 > ix1 and iy2 > iy1:
                        inter = (ix2 - ix1) * (iy2 - iy1)
                        area = iw * ih
                        if inter / area > 0.15:
                            overlap = True
                            break

                if not overlap:
                    placed = True
                    break

            if not placed:
                continue

            # Compor ícone na imagem (com alpha blending)
            x2 = min(x + iw, sz)
            y2 = min(y + ih, sz)
            roi_w = x2 - x
            roi_h = y2 - y

            if roi_w <= 0 or roi_h <= 0:
                continue

            bgr_crop = bgr[:roi_h, :roi_w]
            alpha_crop = alpha[:roi_h, :roi_w]

            alpha_f = alpha_crop.astype(np.float32) / 255.0
            if len(alpha_f.shape) == 2:
                alpha_f = alpha_f[:, :, np.newaxis]

            roi = img[y:y2, x:x2].astype(np.float32)
            blended = bgr_crop.astype(np.float32) * alpha_f + roi * (1.0 - alpha_f)
            img[y:y2, x:x2] = blended.astype(np.uint8)

            # Label YOLO (normalizado)
            cx = (x + roi_w / 2) / sz
            cy = (y + roi_h / 2) / sz
            nw = roi_w / sz
            nh = roi_h / sz
            labels.append((cls_idx, cx, cy, nw, nh))
            placed_boxes.append((x, y, roi_w, roi_h))

            # Texto sob o ícone
            display_name = self.class_names[cls_idx].replace("_", " ").title()
            add_label_text(img, display_name, x, y, roi_w, roi_h)

        # Linhas de conexão
        add_connection_lines(img, placed_boxes)

        return img, labels

    # ── Geração do dataset completo ──────────────────────────────

    def generate(
        self,
        count: int = 500,
        train_ratio: float = 0.7,
        val_ratio: float = 0.2,
    ) -> None:
        """Gera dataset completo com train/val/test split."""
        print(f"\nGerando {count} imagens sinteticas...")
        print(f"  Resolucao: {self.img_size}x{self.img_size}")
        print(f"  Icones por imagem: {self.min_icons}-{self.max_icons}")
        print(f"  Tamanho icones: {self.icon_size_range[0]}-{self.icon_size_range[1]}px")
        print()

        # Criar diretórios
        for split in ["train", "val", "test"]:
            (self.output_dir / "images" / split).mkdir(parents=True, exist_ok=True)
            (self.output_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

        train_count = int(count * train_ratio)
        val_count = int(count * val_ratio)

        stats = {"total": 0, "total_objects": 0, "per_class": {}}

        for i in range(count):
            if i < train_count:
                split = "train"
            elif i < train_count + val_count:
                split = "val"
            else:
                split = "test"

            img, labels = self._generate_one()

            # Salvar imagem
            img_name = f"synthetic_{i:05d}.jpg"
            cv2.imwrite(str(self.output_dir / "images" / split / img_name), img,
                        [cv2.IMWRITE_JPEG_QUALITY, 95])

            # Salvar label
            label_name = f"synthetic_{i:05d}.txt"
            with open(self.output_dir / "labels" / split / label_name, "w") as f:
                for cls_id, cx, cy, w, h in labels:
                    f.write(f"{cls_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n")

            stats["total"] += 1
            stats["total_objects"] += len(labels)
            for cls_id, *_ in labels:
                cls_name = self.class_names.get(cls_id, f"class_{cls_id}")
                stats["per_class"][cls_name] = stats["per_class"].get(cls_name, 0) + 1

            if (i + 1) % 100 == 0 or i == count - 1:
                print(f"  [{i + 1}/{count}] geradas ({split})")

        # Gerar dataset.yaml
        self._generate_yaml()

        # Resumo
        print()
        print("=" * 60)
        print("DATASET SINTETICO GERADO!")
        print("=" * 60)
        print(f"  Total:   {stats['total']} imagens")
        print(f"  Objetos: {stats['total_objects']} ({stats['total_objects'] / max(1, stats['total']):.1f} por imagem)")
        print(f"  Train:   {train_count}")
        print(f"  Val:     {val_count}")
        print(f"  Test:    {count - train_count - val_count}")
        print()
        print("  Distribuicao por classe:")
        for cls_name, cnt in sorted(stats["per_class"].items(), key=lambda x: -x[1]):
            print(f"    {cls_name:25s} {cnt:5d}")
        print()
        print(f"  YAML: {self.output_dir / 'dataset.yaml'}")
        print()

    def _generate_yaml(self) -> None:
        """Gera dataset.yaml compatível com Ultralytics."""
        data = {
            "path": str(self.output_dir.resolve()),
            "train": "images/train",
            "val": "images/val",
            "test": "images/test",
            "nc": len(COMPONENT_CLASSES),
            "names": COMPONENT_CLASSES,
        }
        yaml_path = self.output_dir / "dataset.yaml"
        with open(yaml_path, "w") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)
        logger.info("Dataset YAML: %s", yaml_path)


# ────────────────────────────────────────────────────────────────────
# Utilitário: Download automático de ícones AWS
# ────────────────────────────────────────────────────────────────────

def download_aws_icons(output_dir: str = "icons_aws") -> None:
    """Baixa pacote oficial de ícones AWS Architecture Icons.

    AWS disponibiliza em:
    https://d1.awsstatic.com/webteam/architecture-icons/q3-2024/Asset-Package_02072025.zip
    """
    import io
    import zipfile
    import requests

    out = Path(output_dir)
    if out.exists() and any(out.rglob("*.png")):
        n = len(list(out.rglob("*.png")))
        print(f"Icones ja existem em {out} ({n} PNGs). Pulando download.")
        return

    # URL oficial dos ícones AWS (pacote atualizado Q3 2024)
    urls = [
        "https://d1.awsstatic.com/webteam/architecture-icons/q3-2024/Asset-Package_02072025.zip",
        "https://d1.awsstatic.com/webteam/architecture-icons/q1-2024/Asset-Package_01312024.zip",
    ]

    print("Baixando icones oficiais AWS Architecture Icons...")
    print("(~40MB, pode levar alguns segundos)")
    print()

    for url in urls:
        try:
            r = requests.get(url, timeout=60, stream=True)
            if r.status_code == 200:
                print(f"  Download: {url.split('/')[-1]}")
                z = zipfile.ZipFile(io.BytesIO(r.content))

                # Extrair apenas PNGs de 48px ou 64px (ícones ideais)
                out.mkdir(parents=True, exist_ok=True)
                extracted = 0
                for entry in z.namelist():
                    low = entry.lower()
                    if not low.endswith(".png"):
                        continue
                    # Preferir ícones 48px ou 64px (bom tamanho para treino)
                    if "48" in low or "64" in low or "arch_" in low:
                        name = Path(entry).name
                        target = out / name
                        if not target.exists():
                            with open(target, "wb") as f:
                                f.write(z.read(entry))
                            extracted += 1

                print(f"  Extraidos: {extracted} icones para {out}/")
                return
        except Exception as e:
            print(f"  Falha: {e}")
            continue

    print("  [AVISO] Download automatico falhou.")
    print("  Baixe manualmente os icones AWS:")
    print("    1. Acesse: https://aws.amazon.com/architecture/icons/")
    print("    2. Baixe 'AWS Architecture Icons' (ZIP)")
    print("    3. Extraia os PNGs para a pasta: icons_aws/")
    print()


def organize_icons_with_ollama(
    icons_dir: str = "icons_aws",
    ollama_url: str = "http://localhost:11434",
    model: str = "qwen2.5:14b",
) -> None:
    """Usa LLM (Ollama) para classificar ícones AWS em categorias YOLO.

    Lê o nome de cada arquivo PNG e pede ao LLM para classificar
    na categoria correta, depois organiza em subpastas.
    """
    import json
    import requests

    icons_path = Path(icons_dir)
    pngs = list(icons_path.glob("*.png"))
    if not pngs:
        print(f"Nenhum PNG encontrado em {icons_dir}")
        return

    print(f"\nClassificando {len(pngs)} icones via Ollama ({model})...")

    categories = [c for c in COMPONENT_CLASSES if c != "unknown"]
    prompt_template = (
        "Given the AWS icon filename below, classify it into exactly ONE category.\n"
        f"Valid categories: {categories}\n"
        "Respond with ONLY a JSON: {{\"category\": \"<name>\"}}\n\n"
        "Filename: {filename}"
    )

    classified = 0
    for i, png in enumerate(pngs):
        fname = png.stem
        prompt = prompt_template.format(filename=fname)

        try:
            r = requests.post(
                f"{ollama_url}/api/generate",
                json={"model": model, "prompt": prompt, "stream": False,
                      "options": {"temperature": 0.1}},
                timeout=30,
            )
            if r.status_code != 200:
                continue

            text = r.json().get("response", "")
            # Extrair JSON
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1:
                data = json.loads(text[start:end + 1])
                cat = data.get("category", "")
                if cat in categories:
                    target_dir = icons_path / cat
                    target_dir.mkdir(exist_ok=True)
                    shutil.copy2(str(png), str(target_dir / png.name))
                    classified += 1

        except Exception:
            continue

        if (i + 1) % 50 == 0:
            print(f"  [{i + 1}/{len(pngs)}] classificados: {classified}")

    print(f"\n  Total classificados: {classified}/{len(pngs)}")
    print(f"  Organizados em subpastas de: {icons_dir}/")


# ────────────────────────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────────────────────────

def main() -> None:
    setup_logging()

    parser = argparse.ArgumentParser(
        description="Gerador Sintetico de Dataset YOLO para Icones AWS",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Fluxo completo:
  1. Baixar icones:
     python synthetic_dataset_generator.py --download-icons

  2. Classificar com LLM (opcional):
     python synthetic_dataset_generator.py --classify-icons --ollama-model qwen2.5:14b

  3. Gerar dataset:
     python synthetic_dataset_generator.py --icons icons_aws --output synthetic_dataset --count 500

  4. Treinar:
     python train.py --dataset synthetic_dataset/dataset.yaml --mode train --model yolov8m.pt --epochs 100
        """,
    )

    parser.add_argument("--icons", default="icons_aws",
                        help="Diretorio com icones PNG")
    parser.add_argument("--output", default="synthetic_dataset",
                        help="Diretorio de saida do dataset")
    parser.add_argument("--count", type=int, default=500,
                        help="Numero de imagens a gerar")
    parser.add_argument("--img-size", type=int, default=640,
                        help="Resolucao das imagens (px)")
    parser.add_argument("--min-icons", type=int, default=3,
                        help="Minimo de icones por imagem")
    parser.add_argument("--max-icons", type=int, default=15,
                        help="Maximo de icones por imagem")
    parser.add_argument("--icon-min-size", type=int, default=40,
                        help="Tamanho minimo de icone (px)")
    parser.add_argument("--icon-max-size", type=int, default=100,
                        help="Tamanho maximo de icone (px)")

    # Utilitários
    parser.add_argument("--download-icons", action="store_true",
                        help="Baixar icones oficiais da AWS")
    parser.add_argument("--classify-icons", action="store_true",
                        help="Classificar icones via LLM (Ollama)")
    parser.add_argument("--ollama-model", default="qwen2.5:14b",
                        help="Modelo Ollama para classificacao")
    parser.add_argument("--ollama-url", default="http://localhost:11434",
                        help="URL do Ollama server")

    args = parser.parse_args()

    # Step 1: Download
    if args.download_icons:
        download_aws_icons(args.icons)
        return

    # Step 2: Classificar
    if args.classify_icons:
        organize_icons_with_ollama(args.icons, args.ollama_url, args.ollama_model)
        return

    # Step 3: Gerar dataset
    generator = SyntheticDatasetGenerator(
        icons_dir=args.icons,
        output_dir=args.output,
        img_size=args.img_size,
        min_icons=args.min_icons,
        max_icons=args.max_icons,
        icon_size_range=(args.icon_min_size, args.icon_max_size),
    )
    generator.generate(count=args.count)


if __name__ == "__main__":
    main()
