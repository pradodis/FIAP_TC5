"""
Merge Dataset + Retreino YOLO
==============================

Combina o dataset sintético existente com diagramas reais anotados,
gera um dataset YOLO unificado e lança o treinamento.

O script:
  1. Copia imagens + labels sintéticos (synthetic_dataset/)
  2. Copia imagens + labels reais anotados (real_dataset/)
  3. Divide reais em train/val (80/20)
  4. Gera dataset.yaml unificado
  5. Lança treinamento otimizado para RTX 5090

Uso:
  python merge_and_retrain.py
  python merge_and_retrain.py --epochs 150 --model yolov8s.pt
  python merge_and_retrain.py --dry-run   # apenas mostra o que faria
"""

from __future__ import annotations

import argparse
import os
import random
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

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

try:
    _OrigAutocast = torch.amp.autocast
    class _PatchedAutocast(_OrigAutocast):
        def __init__(self, *args, **kwargs):
            if args and isinstance(args[0], bool):
                kwargs['enabled'] = args[0]
                args = ()
            super().__init__('cuda', *args, **kwargs)
    torch.cuda.amp.autocast = _PatchedAutocast
    torch.cuda.amp.GradScaler = lambda *a, **kw: torch.amp.GradScaler('cuda', *a, **kw)
except Exception:
    pass

from config import COMPONENT_CLASSES


# ══════════════════════════════════════════════════════════════════════
# Merge
# ══════════════════════════════════════════════════════════════════════

def copy_files(src_img_dir: Path, src_lbl_dir: Path,
               dst_img_dir: Path, dst_lbl_dir: Path,
               prefix: str = "") -> int:
    """Copia imagens + labels de src para dst, adicionando prefixo."""
    count = 0
    if not src_img_dir.exists():
        return 0

    for img_file in src_img_dir.iterdir():
        if img_file.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            continue

        lbl_file = src_lbl_dir / (img_file.stem + ".txt")
        if not lbl_file.exists():
            continue  # Sem label = pular

        # Destino com prefixo para evitar colisão de nomes
        dst_name = f"{prefix}{img_file.name}" if prefix else img_file.name
        dst_img = dst_img_dir / dst_name
        dst_lbl = dst_lbl_dir / (f"{prefix}{img_file.stem}.txt" if prefix else (img_file.stem + ".txt"))

        if not dst_img.exists():
            shutil.copy2(str(img_file), str(dst_img))
        if not dst_lbl.exists():
            shutil.copy2(str(lbl_file), str(dst_lbl))
        count += 1

    return count


def count_labels(lbl_dir: Path) -> Dict[int, int]:
    """Conta objetos por classe nos labels YOLO."""
    counts: Dict[int, int] = defaultdict(int)
    if not lbl_dir.exists():
        return counts
    for lbl_file in lbl_dir.glob("*.txt"):
        with open(lbl_file) as f:
            for line in f:
                parts = line.strip().split()
                if parts:
                    cls_id = int(parts[0])
                    counts[cls_id] += 1
    return counts


def merge_datasets(
    synthetic_dir: str = "synthetic_dataset",
    real_dir: str = "real_dataset",
    output_dir: str = "mixed_dataset",
    val_split: float = 0.2,
    dry_run: bool = False,
) -> Path:
    """Merge dataset sintético + real em dataset YOLO unificado."""
    syn = Path(synthetic_dir)
    real = Path(real_dir)
    out = Path(output_dir)

    print("=" * 60)
    print("  MERGE DE DATASETS")
    print("=" * 60)
    print(f"  Sintético: {syn}")
    print(f"  Real:      {real}")
    print(f"  Saída:     {out}")
    print()

    # Verificar fontes
    syn_exists = (syn / "images" / "train").exists()
    real_exists = (real / "images" / "train").exists()

    if not syn_exists and not real_exists:
        print("[ERRO] Nenhum dataset encontrado!")
        print(f"  Sintético: {syn / 'images' / 'train'} → NÃO ENCONTRADO")
        print(f"  Real:      {real / 'images' / 'train'} → NÃO ENCONTRADO")
        return out

    if dry_run:
        print("[DRY-RUN] Apenas mostrando o que seria feito.\n")

    # Criar estrutura de saída
    if not dry_run:
        for split in ("train", "val"):
            (out / "images" / split).mkdir(parents=True, exist_ok=True)
            (out / "labels" / split).mkdir(parents=True, exist_ok=True)

    total = {"syn_train": 0, "syn_val": 0, "real_train": 0, "real_val": 0}

    # ── Sintéticos ──────────────────────────────────────
    if syn_exists:
        print("[1] Copiando dados sintéticos...")
        syn_train_imgs = syn / "images" / "train"
        syn_train_lbls = syn / "labels" / "train"
        syn_val_imgs = syn / "images" / "val"
        syn_val_lbls = syn / "labels" / "val"

        if not dry_run:
            total["syn_train"] = copy_files(
                syn_train_imgs, syn_train_lbls,
                out / "images" / "train", out / "labels" / "train",
                prefix="syn_"
            )
            total["syn_val"] = copy_files(
                syn_val_imgs, syn_val_lbls,
                out / "images" / "val", out / "labels" / "val",
                prefix="syn_"
            )
        else:
            total["syn_train"] = len(list(syn_train_imgs.glob("*.png"))) if syn_train_imgs.exists() else 0
            total["syn_val"] = len(list(syn_val_imgs.glob("*.png"))) if syn_val_imgs.exists() else 0

        print(f"    Train: {total['syn_train']} imagens")
        print(f"    Val:   {total['syn_val']} imagens")
    else:
        print("[1] Dataset sintético não encontrado — pulando")

    # ── Reais ───────────────────────────────────────────
    if real_exists:
        print("\n[2] Copiando dados reais...")
        real_train_imgs = real / "images" / "train"
        real_train_lbls = real / "labels" / "train"

        # Listar imagens reais com labels
        real_files = []
        for img_file in real_train_imgs.iterdir():
            if img_file.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                lbl_file = real_train_lbls / (img_file.stem + ".txt")
                if lbl_file.exists():
                    real_files.append((img_file, lbl_file))

        # Dividir em train/val
        random.shuffle(real_files)
        n_val = max(1, int(len(real_files) * val_split))
        val_files = real_files[:n_val]
        train_files = real_files[n_val:]

        if not dry_run:
            for img_file, lbl_file in train_files:
                dst_img = out / "images" / "train" / f"real_{img_file.name}"
                dst_lbl = out / "labels" / "train" / f"real_{img_file.stem}.txt"
                if not dst_img.exists():
                    shutil.copy2(str(img_file), str(dst_img))
                if not dst_lbl.exists():
                    shutil.copy2(str(lbl_file), str(dst_lbl))

            for img_file, lbl_file in val_files:
                dst_img = out / "images" / "val" / f"real_{img_file.name}"
                dst_lbl = out / "labels" / "val" / f"real_{img_file.stem}.txt"
                if not dst_img.exists():
                    shutil.copy2(str(img_file), str(dst_img))
                if not dst_lbl.exists():
                    shutil.copy2(str(lbl_file), str(dst_lbl))

        total["real_train"] = len(train_files)
        total["real_val"] = len(val_files)
        print(f"    Train: {total['real_train']} imagens")
        print(f"    Val:   {total['real_val']} imagens")
    else:
        print("\n[2] Dataset real não encontrado — pulando")
        print(f"    Para criar, anote diagramas: python semi_annotator.py --input real_diagrams/")

    # ── Gerar YAML ──────────────────────────────────────
    total_train = total["syn_train"] + total["real_train"]
    total_val = total["syn_val"] + total["real_val"]

    yaml_content = f"""# Mixed Dataset: Sintético + Real
# Gerado automaticamente por merge_and_retrain.py
path: {out.resolve()}
train: images/train
val: images/val
test: images/val

nc: {len(COMPONENT_CLASSES)}
names:
"""
    for cls in COMPONENT_CLASSES:
        yaml_content += f"- {cls}\n"

    yaml_path = out / "dataset.yaml"
    if not dry_run:
        with open(yaml_path, "w") as f:
            f.write(yaml_content)

    print(f"\n[3] Dataset YAML: {yaml_path}")
    print()

    # ── Estatísticas ────────────────────────────────────
    print("─" * 60)
    print("  RESUMO DO DATASET FINAL")
    print("─" * 60)
    print(f"  {'Fonte':<20} {'Train':>8} {'Val':>8} {'Total':>8}")
    print(f"  {'─' * 20} {'─' * 8} {'─' * 8} {'─' * 8}")
    print(f"  {'Sintético':<20} {total['syn_train']:>8} {total['syn_val']:>8} {total['syn_train'] + total['syn_val']:>8}")
    print(f"  {'Real':<20} {total['real_train']:>8} {total['real_val']:>8} {total['real_train'] + total['real_val']:>8}")
    print(f"  {'─' * 20} {'─' * 8} {'─' * 8} {'─' * 8}")
    print(f"  {'TOTAL':<20} {total_train:>8} {total_val:>8} {total_train + total_val:>8}")

    # Contagem por classe
    if not dry_run and (out / "labels" / "train").exists():
        train_counts = count_labels(out / "labels" / "train")
        val_counts = count_labels(out / "labels" / "val")
        print()
        print("  Objetos por classe (train):")
        for cls_id, cls_name in enumerate(COMPONENT_CLASSES):
            t = train_counts.get(cls_id, 0)
            v = val_counts.get(cls_id, 0)
            if t + v > 0:
                bar = "█" * min(t // 5, 30)
                print(f"    {cls_name:25s} {t:5d} train  {v:4d} val  {bar}")

    print()
    return out


# ══════════════════════════════════════════════════════════════════════
# Treinamento
# ══════════════════════════════════════════════════════════════════════

def retrain(
    dataset_dir: Path,
    base_model: str = "yolov8s.pt",
    epochs: int = 200,
    batch: int = 16,
    imgsz: int = 1280,
    resume: bool = False,
):
    """Retreina o modelo YOLO no dataset mesclado."""
    from ultralytics import YOLO

    device = "cuda" if torch.cuda.is_available() else "cpu"

    print()
    print("=" * 60)
    print("  RETREINO YOLO — DATASET MISTO")
    print("=" * 60)
    print(f"  Modelo base: {base_model}")
    print(f"  Dataset:     {dataset_dir / 'dataset.yaml'}")
    print(f"  Épocas:      {epochs}")
    print(f"  Batch:       {batch}")
    print(f"  ImgSize:     {imgsz}")
    print(f"  Device:      {device}")
    if device == "cuda":
        props = torch.cuda.get_device_properties(0)
        print(f"  GPU:         {props.name} ({props.total_memory / 1e9:.1f} GB)")
    print()

    # Carregar modelo
    if resume and Path("models/component_detector_v3/weights/last.pt").exists():
        print("  Resumindo do último checkpoint...")
        model = YOLO("models/component_detector_v3/weights/last.pt")
    else:
        model = YOLO(base_model)

    # Sem callbacks problemáticos
    model.callbacks = {}

    results = model.train(
        data=str(dataset_dir / "dataset.yaml"),
        epochs=epochs,
        batch=batch,
        imgsz=imgsz,
        device=device,
        project="models",
        name="component_detector_v3",
        patience=40,
        workers=0,
        save=True,
        plots=True,
        verbose=True,
        amp=False,
        # Augmentações SELETIVAS — só as que fazem sentido para diagramas
        mosaic=0.5,          # Combina 4 imagens — vê mais classes por batch
        scale=0.3,           # Variação de escala — ícones aparecem em vários tamanhos
        translate=0.1,       # Pequena translação
        hsv_h=0.01,          # Variação mínima de cor
        hsv_s=0.2,           # Variação de saturação (diagramas variam bastante)
        hsv_v=0.1,           # Variação de brilho
        degrees=0,           # SEM rotação (diagramas são sempre alinhados)
        flipud=0,            # SEM flip vertical
        fliplr=0,            # SEM flip horizontal (texto ficaria espelhado)
        mixup=0,             # SEM mixup (bagunça diagramas)
        perspective=0,       # SEM perspectiva
        shear=0,             # SEM cisalhamento
        copy_paste=0,        # SEM copy-paste
        # Learning rate
        optimizer='SGD',         # Forçar SGD para respeitar lr0
        lr0=0.005,               # Mais baixo pois o YOLOv8s é maior
        lrf=0.01,                # LR final ratio
        warmup_epochs=5,         # Mais warmup para modelo maior
    )

    best = Path("models/component_detector_v3/weights/best.pt")
    print()
    print("=" * 60)
    print("  RETREINO CONCLUÍDO!")
    print(f"  Melhor modelo: {best}")
    print()
    print("  Melhorias v3:")
    print("    • YOLOv8s (11M params) vs YOLOv8n (3M params)")
    print("    • imgsz=1280 (detecta ícones menores)")
    print("    • Augmentações seletivas (mosaic, scale, hsv)")
    print("    • Mais épocas com patience=40")
    print()
    print("  Para usar o novo modelo:")
    print(f"    python app.py -i diagrama.png --model {best} --gpu --use-llm")
    print("=" * 60)


# ══════════════════════════════════════════════════════════════════════
# CLI
# ══════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Merge datasets e retreinar YOLO",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Pipeline completo:
  1. python download_diagrams.py --source aws       # Baixar diagramas
  2. python semi_annotator.py --input real_diagrams/ # Anotar com assistência YOLO
  3. python merge_and_retrain.py                     # Merge + retreino
  4. python app.py -i diagrama.png --model models/component_detector_v2/weights/best.pt --gpu --use-llm
        """,
    )
    parser.add_argument("--synthetic", default="synthetic_dataset",
                        help="Pasta do dataset sintético")
    parser.add_argument("--real", default="real_dataset",
                        help="Pasta do dataset real anotado")
    parser.add_argument("--output", default="mixed_dataset",
                        help="Pasta do dataset mesclado")
    parser.add_argument("--epochs", type=int, default=200,
                        help="Épocas de treinamento")
    parser.add_argument("--batch", type=int, default=16,
                        help="Batch size (16 para yolov8s+1280)")
    parser.add_argument("--imgsz", type=int, default=1280,
                        help="Tamanho da imagem (1280 para mais detalhes)")
    parser.add_argument("--base-model", default="yolov8s.pt",
                        help="Modelo base (yolov8s.pt recomendado, yolov8m.pt para mais capacidade)")
    parser.add_argument("--val-split", type=float, default=0.2,
                        help="Fração de reais para validação")
    parser.add_argument("--merge-only", action="store_true",
                        help="Apenas merge, sem treinar")
    parser.add_argument("--train-only", action="store_true",
                        help="Apenas treinar (assume merge já feito)")
    parser.add_argument("--resume", action="store_true",
                        help="Resumir treinamento do último checkpoint")
    parser.add_argument("--dry-run", action="store_true",
                        help="Apenas mostra o que faria")

    args = parser.parse_args()

    if not args.train_only:
        out = merge_datasets(
            synthetic_dir=args.synthetic,
            real_dir=args.real,
            output_dir=args.output,
            val_split=args.val_split,
            dry_run=args.dry_run,
        )
    else:
        out = Path(args.output)

    if not args.merge_only and not args.dry_run:
        retrain(
            dataset_dir=out,
            base_model=args.base_model,
            epochs=args.epochs,
            batch=args.batch,
            imgsz=args.imgsz,
            resume=args.resume,
        )


if __name__ == "__main__":
    main()
