"""
Download e verificação de pesos do modelo YOLO treinado.
=========================================================

Este script garante que o arquivo ``best.pt`` (pesos YOLO treinados
para detecção de componentes de arquitetura) esteja disponível localmente.

Três estratégias são tentadas, em ordem:
  1. Verificar se o arquivo já existe localmente  ➜ nada a fazer.
  2. Baixar a partir de uma URL pública (GitHub Release / Google Drive / etc.).
  3. Instruir o usuário sobre como obter o arquivo manualmente.

Uso:
  python download_model.py                         # usa URL padrão
  python download_model.py --url https://...       # URL customizada
  python download_model.py --check                 # apenas verifica
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import urllib.request


# ─── Configuração ─────────────────────────────────────────────────────────
DEFAULT_MODEL_DIR = os.path.join("models", "component_detector_v3", "weights")
DEFAULT_MODEL_NAME = "best.pt"

# URL placeholder — substituir pela URL real quando publicar o modelo
# Exemplos:
#   GitHub Release: https://github.com/<user>/<repo>/releases/download/v1.0/best.pt
#   Google Drive (via gdown): https://drive.google.com/uc?id=<FILE_ID>&export=download
#   Hugging Face: https://huggingface.co/<user>/<repo>/resolve/main/best.pt
DEFAULT_URL = os.environ.get("MODEL_URL", "")

# SHA256 do best.pt para validação de integridade (preencher após publicação)
EXPECTED_SHA256 = os.environ.get("MODEL_SHA256", "")


def sha256_file(path: str) -> str:
    """Calcula SHA256 de um arquivo."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def file_size_mb(path: str) -> float:
    return os.path.getsize(path) / (1024 * 1024)


def check_model(model_path: str) -> bool:
    """Verifica se o modelo existe e é válido."""
    if not os.path.isfile(model_path):
        return False

    size = file_size_mb(model_path)
    if size < 1.0:
        print(f"⚠  Arquivo encontrado mas muito pequeno ({size:.1f} MB) — possível corrompido.")
        return False

    if EXPECTED_SHA256:
        actual = sha256_file(model_path)
        if actual != EXPECTED_SHA256:
            print(f"⚠  SHA256 não confere:")
            print(f"   Esperado: {EXPECTED_SHA256}")
            print(f"   Obtido:   {actual}")
            return False

    print(f"✓  Modelo encontrado: {model_path} ({size:.1f} MB)")
    return True


def download_model(url: str, dest_path: str) -> bool:
    """Baixa o modelo a partir de uma URL."""
    if not url:
        return False

    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
    tmp_path = dest_path + ".tmp"

    print(f"⏳ Baixando modelo de:\n   {url}")
    print(f"   Destino: {dest_path}")

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "FIAP-TC5/1.0"})
        with urllib.request.urlopen(req, timeout=300) as response:
            total = response.headers.get("Content-Length")
            total = int(total) if total else None
            downloaded = 0

            with open(tmp_path, "wb") as out:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = downloaded / total * 100
                        bar = "█" * int(pct // 2) + "░" * (50 - int(pct // 2))
                        print(f"\r   [{bar}] {pct:5.1f}%  ({downloaded//1024:,} KB)", end="", flush=True)

        print()  # newline after progress bar

        # Validar
        if total and downloaded != total:
            print(f"⚠  Download incompleto: {downloaded} / {total} bytes")
            os.remove(tmp_path)
            return False

        shutil.move(tmp_path, dest_path)
        print(f"✓  Download concluído: {file_size_mb(dest_path):.1f} MB")

        # Verificar integridade
        if EXPECTED_SHA256:
            actual = sha256_file(dest_path)
            if actual != EXPECTED_SHA256:
                print(f"⚠  SHA256 não confere após download — arquivo pode estar corrompido.")
                return False
            print(f"✓  Integridade verificada (SHA256 OK)")

        return True

    except urllib.error.URLError as e:
        print(f"✗  Erro de rede: {e}")
    except Exception as e:
        print(f"✗  Erro ao baixar: {e}")

    if os.path.exists(tmp_path):
        os.remove(tmp_path)
    return False


def try_gdown(url: str, dest_path: str) -> bool:
    """Tenta baixar via gdown (Google Drive)."""
    try:
        import gdown
    except ImportError:
        return False

    if "drive.google.com" not in url and "docs.google.com" not in url:
        return False

    print(f"⏳ Baixando do Google Drive via gdown…")
    try:
        output = gdown.download(url, dest_path, quiet=False)
        return output is not None and os.path.isfile(dest_path)
    except Exception as e:
        print(f"✗  gdown falhou: {e}")
        return False


def print_manual_instructions(model_path: str) -> None:
    """Mostra instruções para obter o modelo manualmente."""
    print()
    print("=" * 60)
    print("  MODELO NÃO ENCONTRADO")
    print("=" * 60)
    print()
    print("O pipeline precisa do arquivo de pesos YOLO treinado.")
    print(f"Caminho esperado: {os.path.abspath(model_path)}")
    print()
    print("Opções para obter o modelo:")
    print()
    print("  1. TREINAR do zero:")
    print("     python train.py")
    print("     (requer dataset em yolo_dataset/ e ~30 min com GPU)")
    print()
    print("  2. COPIAR de outro local:")
    print(f"     Copie o best.pt para: {os.path.abspath(model_path)}")
    print()
    print("  3. BAIXAR de URL (se disponível):")
    print("     python download_model.py --url https://seu-link/best.pt")
    print()
    print("  4. Via variável de ambiente:")
    print("     set MODEL_URL=https://seu-link/best.pt")
    print("     python download_model.py")
    print()
    print("=" * 60)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download e verificação de pesos YOLO treinados.",
    )
    parser.add_argument(
        "--url", default=DEFAULT_URL,
        help="URL para download do modelo (default: env MODEL_URL)",
    )
    parser.add_argument(
        "--output", default=os.path.join(DEFAULT_MODEL_DIR, DEFAULT_MODEL_NAME),
        help=f"Caminho de destino (default: {DEFAULT_MODEL_DIR}/{DEFAULT_MODEL_NAME})",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="Apenas verificar se o modelo existe (sem download)",
    )
    parser.add_argument(
        "--sha256", action="store_true",
        help="Calcular e exibir SHA256 do modelo existente",
    )
    args = parser.parse_args()

    model_path = args.output

    # Modo SHA256
    if args.sha256:
        if os.path.isfile(model_path):
            h = sha256_file(model_path)
            print(f"SHA256: {h}")
            print(f"Arquivo: {os.path.abspath(model_path)} ({file_size_mb(model_path):.1f} MB)")
        else:
            print(f"✗  Arquivo não encontrado: {model_path}")
            sys.exit(1)
        return

    # Verificar se já existe
    if check_model(model_path):
        if args.check:
            print("Modelo pronto para uso.")
        return

    if args.check:
        print(f"✗  Modelo não encontrado: {model_path}")
        sys.exit(1)

    # Tentar download
    url = args.url
    if url:
        # Tentar gdown primeiro (Google Drive)
        if try_gdown(url, model_path):
            if check_model(model_path):
                print("\n✓  Modelo pronto para uso!")
                return

        # Tentar urllib padrão
        if download_model(url, model_path):
            if check_model(model_path):
                print("\n✓  Modelo pronto para uso!")
                return

    # Fallback: instruções manuais
    print_manual_instructions(model_path)
    sys.exit(1)


if __name__ == "__main__":
    main()
