"""
Treinamento de Modelo YOLOv8 para Detecção de Componentes
==========================================================

Treina, avalia e faz predições com YOLOv8 em datasets de
diagramas de arquitetura anotados em formato YOLO.

Uso:
  python train.py --dataset dataset/dataset.yaml --mode train
  python train.py --dataset dataset/dataset.yaml --mode eval --weights models/best.pt
  python train.py --dataset dataset/dataset.yaml --mode predict --weights models/best.pt --image diagrama.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import torch

# PyTorch 2.6+ compatibility: permitir carregamento de pesos antigos da Ultralytics
# Monkey patch para torch.load() aceitar todos os globals necessários
try:
    import torch.serialization
    original_load = torch.load
    
    def patched_load(f, *args, **kwargs):
        kwargs['weights_only'] = False
        return original_load(f, *args, **kwargs)
    
    torch.load = patched_load
except Exception:
    pass

from ultralytics import YOLO

from config import YOLOConfig, COMPONENT_CLASSES, get_logger, setup_logging

logger = get_logger(__name__)


class ModelTrainer:
    """Treina e avalia modelos YOLOv8 para detecção de componentes."""

    def __init__(
        self,
        dataset_yaml: str,
        cfg: YOLOConfig | None = None,
    ):
        self.dataset_yaml = Path(dataset_yaml)
        if not self.dataset_yaml.exists():
            raise FileNotFoundError(f"Dataset YAML não encontrado: {dataset_yaml}")

        self.cfg = cfg or YOLOConfig()
        self.device = self.cfg.device or ("cuda" if torch.cuda.is_available() else "cpu")

    # ------------------------------------------------------------------

    def train(self) -> None:
        """Treina modelo YOLOv8 com transfer-learning."""
        print("=" * 70)
        print("TREINAMENTO — Detecção de Componentes de Arquitetura")
        print("=" * 70)
        print(f"  Dispositivo: {self.device}")
        print(f"  Modelo base: {self.cfg.base_model}")
        print(f"  Épocas:      {self.cfg.epochs}")
        print(f"  Batch:       {self.cfg.batch_size}")
        print(f"  Imagem:      {self.cfg.img_size}px")
        print(f"  Classes:     {len(COMPONENT_CLASSES)}")
        print()

        model = YOLO(self.cfg.base_model)

        # Windows com CUDA: usar workers=0 para evitar spawn issues no multiprocessing
        import platform
        workers = 0

        model.train(
            data=str(self.dataset_yaml),
            epochs=self.cfg.epochs,
            batch=self.cfg.batch_size,
            imgsz=self.cfg.img_size,
            device=self.device,
            project=self.cfg.project_dir,
            name=self.cfg.run_name,
            patience=self.cfg.patience,
            workers=workers,
            save=True,
            plots=True,
            verbose=True,
        )

        best = Path(self.cfg.project_dir) / self.cfg.run_name / "weights" / "best.pt"
        print()
        print("=" * 70)
        print("TREINAMENTO CONCLUÍDO!")
        print(f"  Melhor modelo: {best}")
        print("=" * 70)

    # ------------------------------------------------------------------

    def evaluate(self, weights: str) -> None:
        """Avalia modelo treinado no dataset de validação."""
        logger.info("Avaliando modelo: %s", weights)
        model = YOLO(weights)
        results = model.val(data=str(self.dataset_yaml), plots=True)

        print()
        print("Métricas de Avaliação:")
        print(f"  mAP50:    {results.box.map50:.4f}")
        print(f"  mAP50-95: {results.box.map:.4f}")

        # Métricas por classe
        if hasattr(results.box, "maps") and results.box.maps is not None:
            print()
            print("  Per-class AP50:")
            names = model.names or {}
            for i, ap in enumerate(results.box.maps):
                cls_name = names.get(i, f"class_{i}")
                print(f"    {cls_name:25s} {ap:.4f}")

    # ------------------------------------------------------------------

    def predict(self, weights: str, image: str, output_dir: str = "predictions") -> None:
        """Faz predição em uma imagem usando modelo treinado."""
        logger.info("Predição: %s → %s", image, output_dir)
        model = YOLO(weights)
        results = model.predict(
            source=image,
            save=True,
            project=output_dir,
            conf=self.cfg.confidence,
            iou=self.cfg.iou_threshold,
        )
        print(f"Predição salva em: {output_dir}/")

        # Resumo
        if results and len(results) > 0:
            boxes = results[0].boxes
            print(f"  Detecções: {len(boxes)}")
            names = results[0].names or {}
            for box in boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                print(f"    {names.get(cls_id, cls_id):20s}  conf={conf:.2f}")


# ═══════════════════════════════════════════════════════════════════════════

def main() -> None:
    setup_logging()

    parser = argparse.ArgumentParser(
        description="Treinamento de Modelo YOLOv8 para Detecção de Componentes",
    )
    parser.add_argument("--dataset", required=True, help="Arquivo dataset.yaml")
    parser.add_argument("--mode", choices=["train", "eval", "predict"],
                        default="train")
    parser.add_argument("--model", default="yolov8n.pt", help="Modelo base")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--img-size", type=int, default=640)
    parser.add_argument("--weights", help="Pesos treinados (eval/predict)")
    parser.add_argument("--image", help="Imagem de entrada (predict)")

    args = parser.parse_args()

    cfg = YOLOConfig(
        base_model=args.model,
        epochs=args.epochs,
        batch_size=args.batch,
        img_size=args.img_size,
    )
    trainer = ModelTrainer(args.dataset, cfg)

    if args.mode == "train":
        trainer.train()
    elif args.mode == "eval":
        if not args.weights:
            print("Erro: --weights obrigatório para avaliação")
            sys.exit(1)
        trainer.evaluate(args.weights)
    elif args.mode == "predict":
        if not args.weights or not args.image:
            print("Erro: --weights e --image obrigatórios para predição")
            sys.exit(1)
        trainer.predict(args.weights, args.image)


if __name__ == "__main__":
    main()
