"""
Downloader de Diagramas de Arquitetura Reais
=============================================

Baixa diagramas de arquitetura de fontes públicas para anotação manual.

Fontes suportadas:
  1. AWS Architecture Center (Reference Architectures oficiais)
  2. Google Images (busca automatizada)
  3. URLs manuais (lista de URLs em arquivo txt)

Uso:
  # Baixar da AWS Architecture Center
  python download_diagrams.py --source aws --count 30

  # Baixar do Google Images
  python download_diagrams.py --source google --query "AWS architecture diagram" --count 50

  # Baixar de arquivo com URLs
  python download_diagrams.py --source urls --file urls.txt

  # Baixar de todas as fontes
  python download_diagrams.py --source all --count 30
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import time
from pathlib import Path
from typing import List, Optional
from urllib.parse import urljoin, urlparse

import requests

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

OUTPUT_DIR = "real_diagrams"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}
TIMEOUT = 20

# ---------------------------------------------------------------------------
# URLs conhecidas de diagramas AWS (Reference Architectures oficiais)
# ---------------------------------------------------------------------------

# Estas são URLs de diagramas de referência publicados pela AWS e pela
# comunidade — todas públicas e de livre uso para estudo.
AWS_REFERENCE_URLS = [
    # AWS Architecture Blog & Reference diagrams (públicos)
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/web-application-architecture-on-aws-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/aws-reference-architecture-wordpress.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/ecommerce-platform-on-aws-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/serverless-web-app-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/multi-tier-app-on-aws-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/real-time-analytics-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/disaster-recovery-on-aws-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/cicd-pipeline-on-aws-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/data-lake-on-aws-ra.png",
    "https://d1.awsstatic.com/architecture-diagrams/ArchitectureDiagrams/iot-platform-on-aws-ra.png",
]

# Termos de busca para encontrar diagramas via Google Images
SEARCH_QUERIES = [
    "AWS architecture diagram VPC subnet",
    "AWS cloud architecture diagram EC2 RDS",
    "AWS 3-tier architecture diagram",
    "AWS microservices architecture diagram",
    "AWS serverless architecture diagram Lambda API Gateway",
    "AWS multi-AZ architecture diagram load balancer",
    "AWS well-architected diagram",
    "Azure architecture diagram",
    "cloud architecture diagram with icons",
    "AWS reference architecture diagram high availability",
]


# ---------------------------------------------------------------------------
# Download helpers
# ---------------------------------------------------------------------------

def download_image(url: str, output_dir: Path, prefix: str = "") -> Optional[Path]:
    """Baixa uma imagem e salva no diretório, evitando duplicatas."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT, stream=True)
        resp.raise_for_status()

        content_type = resp.headers.get("Content-Type", "")
        if "image" not in content_type and not url.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            return None

        content = resp.content
        if len(content) < 5000:  # Menor que 5KB = provavelmente não é diagrama
            return None

        # Nome baseado em hash para evitar duplicatas
        h = hashlib.md5(content).hexdigest()[:12]
        ext = ".png"
        if ".jpg" in url.lower() or ".jpeg" in url.lower():
            ext = ".jpg"
        elif ".webp" in url.lower():
            ext = ".webp"

        filename = f"{prefix}{h}{ext}" if prefix else f"diagram_{h}{ext}"
        filepath = output_dir / filename
        if filepath.exists():
            return None  # Já existe

        filepath.write_bytes(content)
        return filepath

    except Exception as e:
        print(f"  [ERRO] {url[:80]}... → {e}")
        return None


# ---------------------------------------------------------------------------
# Fonte 1: URLs diretas (AWS Reference + manuais)
# ---------------------------------------------------------------------------

def download_from_urls(urls: List[str], output_dir: Path, prefix: str = "aws_") -> int:
    """Baixa imagens de uma lista de URLs diretas."""
    count = 0
    for i, url in enumerate(urls):
        print(f"  [{i+1}/{len(urls)}] {url[:80]}...")
        path = download_image(url, output_dir, prefix=prefix)
        if path:
            print(f"    ✓ {path.name}")
            count += 1
        time.sleep(0.5)  # Rate limiting
    return count


# ---------------------------------------------------------------------------
# Fonte 2: Google Images (scraping leve)
# ---------------------------------------------------------------------------

def search_google_images(query: str, count: int = 20) -> List[str]:
    """Busca URLs de imagens no Google Images.
    
    NOTA: Esta é uma abordagem simples que extrai URLs de imagens da página
    de resultados do Google. Para uso em produção, considere usar a 
    Google Custom Search API (100 buscas/dia grátis).
    """
    urls = []
    search_url = "https://www.google.com/search"
    params = {
        "q": query,
        "tbm": "isch",     # image search
        "ijn": "0",
        "tbs": "isz:l",    # large images only
    }

    try:
        resp = requests.get(search_url, params=params, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            print(f"  [AVISO] Google retornou HTTP {resp.status_code}")
            return urls

        # Extrair URLs de imagens do HTML
        # Google embute URLs no formato "https://..." dentro do JavaScript
        pattern = r'https?://[^"\'<>\s]+\.(?:png|jpg|jpeg|webp)'
        found = re.findall(pattern, resp.text)

        # Filtrar URLs irrelevantes (icons do Google, logos, etc.)
        for url in found:
            if any(skip in url.lower() for skip in [
                "google.com", "gstatic.com", "googleapis.com",
                "favicon", "logo", "icon", "badge", "button",
                "thumbnail", "sprite", "1x1", "pixel",
            ]):
                continue
            if url not in urls:
                urls.append(url)
            if len(urls) >= count:
                break

    except Exception as e:
        print(f"  [ERRO] Busca Google falhou: {e}")

    return urls


def download_from_google(queries: List[str], output_dir: Path, max_per_query: int = 10) -> int:
    """Busca e baixa diagramas do Google Images."""
    count = 0
    for qi, query in enumerate(queries):
        print(f"\n  Buscando [{qi+1}/{len(queries)}]: '{query}'")
        urls = search_google_images(query, count=max_per_query)
        print(f"    Encontradas {len(urls)} URLs de imagens")

        for url in urls:
            path = download_image(url, output_dir, prefix=f"google_{qi}_")
            if path:
                print(f"    ✓ {path.name}")
                count += 1
            time.sleep(0.3)

        time.sleep(1.0)  # Rate limiting entre queries
    return count


# ---------------------------------------------------------------------------
# Fonte 3: Arquivo de URLs
# ---------------------------------------------------------------------------

def download_from_file(filepath: str, output_dir: Path) -> int:
    """Baixa imagens de um arquivo .txt com uma URL por linha."""
    if not os.path.isfile(filepath):
        print(f"  [ERRO] Arquivo não encontrado: {filepath}")
        return 0

    with open(filepath, "r") as f:
        urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    print(f"  {len(urls)} URLs no arquivo")
    return download_from_urls(urls, output_dir, prefix="manual_")


# ---------------------------------------------------------------------------
# Principal
# ---------------------------------------------------------------------------

def print_guide():
    """Imprime guia de onde encontrar diagramas."""
    print()
    print("=" * 70)
    print("  GUIA: ONDE ENCONTRAR DIAGRAMAS DE ARQUITETURA REAIS")
    print("=" * 70)
    print()
    print("  ╔═══════════════════════════════════════════════════════════════╗")
    print("  ║  FONTES GRATUITAS DE DIAGRAMAS AWS / CLOUD                  ║")
    print("  ╚═══════════════════════════════════════════════════════════════╝")
    print()
    print("  1. AWS ARCHITECTURE CENTER (MELHOR FONTE)")
    print("     https://aws.amazon.com/architecture/")
    print("     → Centenas de diagramas oficiais em alta resolução")
    print("     → Clique em qualquer Solution → baixe o diagrama PNG")
    print("     → Filtros: By Technology, By Industry, Well-Architected")
    print()
    print("  2. AWS SOLUTIONS LIBRARY")
    print("     https://aws.amazon.com/solutions/")
    print("     → Arquiteturas de referência com diagramas detalhados")
    print("     → Cada solução tem um PDF/PNG com o diagrama completo")
    print()
    print("  3. GOOGLE IMAGES (busca direta)")
    print("     Pesquise por:")
    print('     → "AWS architecture diagram VPC subnet"')
    print('     → "AWS 3-tier architecture diagram"')
    print('     → "AWS well-architected framework diagram"')
    print('     → "cloud architecture diagram with icons"')
    print("     → Filtro: Tamanho > Grande, Tipo > Line Drawing")
    print()
    print("  4. GITHUB (repositórios com diagramas)")
    print("     https://github.com/search?q=aws+architecture+diagram&type=repositories")
    print("     Repos recomendados:")
    print("     → aws-samples/aws-refarch-*")
    print("     → donnemartin/system-design-primer")
    print("     → awslabs/aws-well-architected-labs")
    print()
    print("  5. DRAW.IO / DIAGRAMS.NET (templates)")
    print("     https://app.diagrams.net/")
    print("     → Menu → Extras → Template Library → Cloud → AWS")
    print("     → Exporte como PNG (File → Export As → PNG)")
    print()
    print("  6. MEDIUM / DEV.TO / BLOGS TÉCNICOS")
    print('     Pesquise: "AWS architecture diagram" site:medium.com')
    print('     → Artigos frequentemente incluem diagramas de qualidade')
    print()
    print("  ╔═══════════════════════════════════════════════════════════════╗")
    print("  ║  DICAS PARA SELECIONAR BONS DIAGRAMAS                       ║")
    print("  ╚═══════════════════════════════════════════════════════════════╝")
    print()
    print("  ✓ Prefira diagramas com ícones oficiais AWS (coloridos)")
    print("  ✓ Resolução mínima recomendada: 800×600 pixels")
    print("  ✓ Diagramas com texto legível (labels nos componentes)")
    print("  ✓ Variedade: 3-tier, serverless, microservices, data lake")
    print("  ✓ Misture simples (5-8 ícones) com complexos (15-30 ícones)")
    print("  ✓ Inclua diagramas AWS, Azure, GCP para diversidade")
    print()
    print("  ╔═══════════════════════════════════════════════════════════════╗")
    print("  ║  COMO USAR NESTE PROJETO                                    ║")
    print("  ╚═══════════════════════════════════════════════════════════════╝")
    print()
    print("  Passo 1: Colete 20-50 diagramas de diferentes fontes")
    print("           Salve em:  real_diagrams/")
    print()
    print("  Passo 2: Semi-anotação assistida pelo modelo atual:")
    print("           python semi_annotator.py --input real_diagrams/")
    print("           → O modelo atual pré-anota, você apenas CORRIGE")
    print()
    print("  Passo 3: Merge e retreino:")
    print("           python merge_and_retrain.py")
    print("           → Combina sintético + real e retreina o modelo")
    print()
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="Baixar diagramas de arquitetura para anotação",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python download_diagrams.py --guide
  python download_diagrams.py --source aws
  python download_diagrams.py --source google --count 30
  python download_diagrams.py --source urls --file meus_links.txt
  python download_diagrams.py --source all --count 20
        """,
    )
    parser.add_argument("--source", choices=["aws", "google", "urls", "all"],
                        default="aws", help="Fonte dos diagramas")
    parser.add_argument("--count", type=int, default=20,
                        help="Máximo de diagramas por fonte")
    parser.add_argument("--file", default="diagram_urls.txt",
                        help="Arquivo com URLs (modo --source urls)")
    parser.add_argument("--output", default=OUTPUT_DIR,
                        help="Pasta de saída")
    parser.add_argument("--guide", action="store_true",
                        help="Mostrar guia de onde encontrar diagramas")

    args = parser.parse_args()

    if args.guide:
        print_guide()
        return

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    print()
    print("=" * 60)
    print("  DOWNLOAD DE DIAGRAMAS DE ARQUITETURA")
    print("=" * 60)
    print(f"  Saída: {output.resolve()}")
    print()

    total = 0

    if args.source in ("aws", "all"):
        print("[1] Baixando diagramas AWS Reference Architecture...")
        count = download_from_urls(AWS_REFERENCE_URLS[:args.count], output, prefix="aws_ref_")
        print(f"    → {count} diagramas AWS baixados")
        total += count

    if args.source in ("google", "all"):
        print("\n[2] Buscando diagramas no Google Images...")
        per_query = max(3, args.count // len(SEARCH_QUERIES))
        count = download_from_google(SEARCH_QUERIES, output, max_per_query=per_query)
        print(f"    → {count} diagramas Google baixados")
        total += count

    if args.source in ("urls", "all"):
        print("\n[3] Baixando de arquivo de URLs...")
        if os.path.isfile(args.file):
            count = download_from_file(args.file, output)
            print(f"    → {count} diagramas baixados do arquivo")
            total += count
        elif args.source == "urls":
            print(f"  [AVISO] Arquivo não encontrado: {args.file}")
            print(f"  Crie o arquivo com uma URL por linha:")
            print(f"    https://exemplo.com/diagrama1.png")
            print(f"    https://exemplo.com/diagrama2.png")

    # Contar existentes
    existing = list(output.glob("*.png")) + list(output.glob("*.jpg")) + list(output.glob("*.webp"))

    print()
    print(f"{'=' * 60}")
    print(f"  Total baixado agora: {total}")
    print(f"  Total na pasta:      {len(existing)} diagramas")
    print(f"  Pasta:               {output.resolve()}")
    print()
    print("  Próximo passo:")
    print("    python semi_annotator.py --input real_diagrams/")
    print()
    print("  Ou veja o guia completo:")
    print("    python download_diagrams.py --guide")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
