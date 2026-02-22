"""
Anotador de Dataset para Diagramas de Arquitetura
==================================================

Modos de operação:
  interactive — anotar imagens com bounding boxes + seleção de classe
  convert     — converter anotações JSON para formato YOLO
  yaml        — gerar dataset.yaml para treinamento

Uso:
  python dataset_annotator.py -i ./images -o ./dataset --mode interactive
  python dataset_annotator.py -i ./images -o ./dataset --mode convert
  python dataset_annotator.py -i ./images -o ./dataset --mode yaml
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Dict, List

import cv2
import numpy as np

from config import COMPONENT_CLASSES, get_logger, setup_logging

logger = get_logger(__name__)


class DatasetAnnotator:
    """Ferramenta interativa para anotar diagramas de arquitetura."""

    def __init__(self, images_dir: str, output_dir: str):
        self.images_dir = Path(images_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.annotations_file = self.output_dir / "annotations.json"
        self.annotations = self._load_annotations()
        self.classes = COMPONENT_CLASSES

    # ------------------------------------------------------------------
    # Persistência
    # ------------------------------------------------------------------

    def _load_annotations(self) -> Dict:
        if self.annotations_file.exists():
            with open(self.annotations_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"images": []}

    def _save_annotations(self) -> None:
        with open(self.annotations_file, "w", encoding="utf-8") as f:
            json.dump(self.annotations, f, indent=2, ensure_ascii=False)
        logger.info("Anotações salvas: %s", self.annotations_file)

    # ------------------------------------------------------------------
    # Anotação interativa
    # ------------------------------------------------------------------

    def annotate_interactive(self) -> None:
        """Abre cada imagem para anotação manual com bounding boxes."""
        exts = ("*.png", "*.jpg", "*.jpeg")
        files = []
        for ext in exts:
            files.extend(self.images_dir.glob(ext))
        files.sort()

        if not files:
            print(f"Nenhuma imagem encontrada em: {self.images_dir}")
            return

        print("Anotação Interativa de Dataset")
        print("─" * 50)
        print("  Clique e arraste para criar bounding box")
        print("  Após soltar, escolha a classe no terminal")
        print("  [s] salvar e próxima  [n] próxima  [q] sair")
        print()

        for img_path in files:
            self._annotate_single(str(img_path))

    def _annotate_single(self, image_path: str) -> None:
        img = cv2.imread(image_path)
        if img is None:
            logger.warning("Erro ao carregar: %s", image_path)
            return

        clone = img.copy()
        boxes: List[Dict] = []
        drawing = {"active": False, "start": (0, 0)}

        def on_mouse(event: int, x: int, y: int, flags: int, param) -> None:
            nonlocal clone

            if event == cv2.EVENT_LBUTTONDOWN:
                drawing["active"] = True
                drawing["start"] = (x, y)

            elif event == cv2.EVENT_MOUSEMOVE and drawing["active"]:
                temp = clone.copy()
                cv2.rectangle(temp, drawing["start"], (x, y), (0, 255, 0), 2)
                cv2.imshow("Annotation", temp)

            elif event == cv2.EVENT_LBUTTONUP and drawing["active"]:
                drawing["active"] = False
                x1, y1 = drawing["start"]
                x2, y2 = x, y
                if abs(x2 - x1) > 10 and abs(y2 - y1) > 10:
                    cls = self._select_class()
                    boxes.append({"x1": min(x1, x2), "y1": min(y1, y2),
                                  "x2": max(x1, x2), "y2": max(y1, y2),
                                  "class": cls})
                    cv2.rectangle(clone, (min(x1, x2), min(y1, y2)),
                                  (max(x1, x2), max(y1, y2)), (0, 255, 0), 2)
                    cv2.putText(clone, cls, (min(x1, x2), min(y1, y2) - 5),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                    cv2.imshow("Annotation", clone)

        cv2.namedWindow("Annotation")
        cv2.setMouseCallback("Annotation", on_mouse)
        print(f"\nAnotando: {os.path.basename(image_path)}  ({len(boxes)} boxes)")

        while True:
            cv2.imshow("Annotation", clone)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("s"):
                self._save_image_annotation(image_path, boxes)
                break
            elif key == ord("n"):
                break
            elif key == ord("q"):
                cv2.destroyAllWindows()
                return

        cv2.destroyAllWindows()

    def _select_class(self) -> str:
        """Exibe menu de classes no terminal e retorna a escolhida."""
        print("\nEscolha a classe:")
        for i, cls in enumerate(self.classes):
            print(f"  [{i:2d}] {cls}")
        while True:
            try:
                idx = int(input("Classe (número): "))
                if 0 <= idx < len(self.classes):
                    return self.classes[idx]
            except (ValueError, EOFError):
                pass
            print("  Número inválido, tente novamente.")

    def _save_image_annotation(self, image_path: str, boxes: List[Dict]) -> None:
        annotation = {
            "filename": os.path.basename(image_path),
            "path": image_path,
            "boxes": boxes,
        }
        self.annotations["images"].append(annotation)
        self._save_annotations()
        print(f"  ✓ {len(boxes)} boxes salvos para {os.path.basename(image_path)}")

    # ------------------------------------------------------------------
    # Conversão para formato YOLO
    # ------------------------------------------------------------------

    def convert_to_yolo(self) -> None:
        """Converte anotações JSON para formato YOLO (txt)."""
        yolo_dir = self.output_dir / "yolo"
        labels_dir = yolo_dir / "labels"
        labels_dir.mkdir(parents=True, exist_ok=True)

        # classes.txt
        with open(yolo_dir / "classes.txt", "w") as f:
            f.write("\n".join(self.classes))

        converted = 0
        for img_ann in self.annotations["images"]:
            img = cv2.imread(img_ann["path"])
            if img is None:
                continue
            h_img, w_img = img.shape[:2]

            label_file = labels_dir / (Path(img_ann["filename"]).stem + ".txt")
            with open(label_file, "w") as f:
                for box in img_ann["boxes"]:
                    x1, y1, x2, y2 = box["x1"], box["y1"], box["x2"], box["y2"]
                    xc = ((x1 + x2) / 2) / w_img
                    yc = ((y1 + y2) / 2) / h_img
                    bw = abs(x2 - x1) / w_img
                    bh = abs(y2 - y1) / h_img
                    cls_id = self.classes.index(box["class"]) if box["class"] in self.classes else 0
                    f.write(f"{cls_id} {xc:.6f} {yc:.6f} {bw:.6f} {bh:.6f}\n")
            converted += 1

        print(f"Formato YOLO: {converted} arquivos → {labels_dir}")

    # ------------------------------------------------------------------
    # Geração de dataset.yaml
    # ------------------------------------------------------------------

    def generate_yaml(self) -> None:
        """Gera arquivo dataset.yaml para treinamento YOLOv8."""
        content = f"""# Dataset de Diagramas de Arquitetura
path: {self.output_dir.resolve()}
train: images/train
val: images/val
test: images/test

nc: {len(self.classes)}
names: {self.classes}
"""
        yaml_path = self.output_dir / "dataset.yaml"
        with open(yaml_path, "w") as f:
            f.write(content)
        print(f"Dataset YAML: {yaml_path}")


# ═══════════════════════════════════════════════════════════════════════════

def main() -> None:
    setup_logging()

    parser = argparse.ArgumentParser(
        description="Anotação de Dataset para Diagramas de Arquitetura",
    )
    parser.add_argument("-i", "--images", required=True,
                        help="Diretório com imagens")
    parser.add_argument("-o", "--output", default="./dataset",
                        help="Diretório de saída")
    parser.add_argument("--mode", choices=["interactive", "convert", "yaml"],
                        default="interactive")

    args = parser.parse_args()
    annotator = DatasetAnnotator(args.images, args.output)

    if args.mode == "interactive":
        annotator.annotate_interactive()
    elif args.mode == "convert":
        annotator.convert_to_yolo()
    elif args.mode == "yaml":
        annotator.generate_yaml()


if __name__ == "__main__":
    main()
