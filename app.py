"""
Aplicação Principal — Modelagem de Ameaças com IA
==================================================
FIAP Software Security · Tech Challenge 5

Analisa diagramas de arquitetura e gera relatórios STRIDE
utilizando detecção de componentes (YOLO + OCR) e análise
de ameaças automatizada.
"""

import argparse
import logging
import os
import sys

from config import setup_logging, get_logger, OUTPUT_DIR
from detector import ArchitectureDetector, Component
from stride_analyzer import STRIDEAnalyzer
from report_generator import ThreatReportGenerator

logger = get_logger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Modelagem de Ameaças Automatizada — STRIDE + IA",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python app.py -i diagrama.png
  python app.py -i diagrama.png --model models/best.pt
  python app.py -i diagrama.png --model best.pt --format all --visualize
  python app.py -i diagrama.png --use-llm --gpu --verbose
        """,
    )

    parser.add_argument("-i", "--image", required=False, default=None,
                        help="Caminho para a imagem do diagrama (omitir com --diagnose-gpu)")
    parser.add_argument("-o", "--output", default="threat_model_report.pdf",
                        help="Nome base do arquivo de saída")
    parser.add_argument("-f", "--format",
                        choices=["pdf", "markdown", "latex", "all"],
                        default="pdf", help="Formato do relatório")
    parser.add_argument("--model", default="",
                        help="Caminho para pesos YOLO (best.pt). "
                             "Se omitido, usa modo heurístico.")
    parser.add_argument("--visualize", "-v", action="store_true",
                        help="Salvar imagens com detecções destacadas")
    parser.add_argument("--gpu", action="store_true",
                        help="Usar GPU para inferência (detecta automaticamente se disponível)")
    parser.add_argument("--no-gpu", action="store_true",
                        help="Forçar uso exclusivo de CPU (desabilita GPU mesmo se disponível)")
    parser.add_argument("--diagnose-gpu", action="store_true",
                        help="Mostrar informações de GPU/CUDA e sair")
    parser.add_argument("--use-llm", action="store_true",
                        help="Ativar revisão LLM (requer Ollama)")
    parser.add_argument("--llm-model", default="qwen2.5:14b",
                        help="Modelo LLM (default: qwen2.5:14b)")
    parser.add_argument("--verbose", action="store_true",
                        help="Log detalhado (DEBUG)")
    return parser


def _show_gpu_diagnostics() -> None:
    """Mostra informações de GPU/CUDA."""
    from detector import get_gpu_info
    
    info = get_gpu_info()
    print("\n" + "=" * 70)
    print("GPU / CUDA Diagnostics")
    print("=" * 70)
    print(f"PyTorch Version:      {info['pytorch_version']}")
    print(f"CUDA Available:       {info['cuda_available']}")
    print(f"CUDA Version:         {info['cuda_version']}")
    print(f"cuDNN Version:        {info['cudnn_version']}")
    print(f"GPU Device Count:     {info['device_count']}")
    print(f"Default Device Name:  {info['device_name']}")
    print("=" * 70 + "\n")


def main() -> None:
    args = build_parser().parse_args()

    setup_logging(level=logging.DEBUG if args.verbose else logging.INFO)
    
    # GPU diagnostics
    if args.diagnose_gpu:
        _show_gpu_diagnostics()
        return

    # Validar entrada
    if args.image is None or not os.path.exists(args.image):
        logger.error("Imagem não encontrada: %s", args.image)
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(args.output))[0]

    print("=" * 70)
    print("FIAP Software Security — Modelagem de Ameaças com IA")
    print("Metodologia STRIDE")
    print("=" * 70)
    print()

    try:
        # ── Etapa 1: Detecção ──────────────────────────────────────
        print("[1/4] Detectando componentes no diagrama…")
        print(f"      Imagem: {args.image}")
        if args.model:
            print(f"      Modelo YOLO: {args.model}")
        else:
            print("      Modelo YOLO: não fornecido (modo heurístico)")

        detector = ArchitectureDetector(
            model_path=args.model,
            use_gpu=args.gpu,
            use_llm_review=args.use_llm,
            llm_model=args.llm_model,
            force_cpu=args.no_gpu,
        )
        components = detector.detect_components(args.image)

        if not components:
            logger.warning("Nenhum componente detectado — usando exemplos.")
            components = [
                Component("Load Balancer", "load_balancer", (100, 100, 200, 100)),
                Component("Database RDS", "database", (100, 300, 200, 100)),
                Component("API Gateway", "api", (400, 200, 200, 100)),
            ]

        print(f"      [OK] {len(components)} componentes detectados")
        for comp in components:
            print(f"        - {comp.name} ({comp.component_type})")
        print()

        # ── Etapa 2: Conexões ──────────────────────────────────────
        print("[2/4] Detectando conexões entre componentes…")
        detector.detect_connections(components, args.image)
        print("      [OK] Conexões analisadas")
        print()

        # Imagens de verificação (sempre salvas)
        det_img_path = os.path.join(OUTPUT_DIR, f"{base_name}_detections.png")
        detector.visualize_detections(args.image, components, det_img_path)
        print(f"      [OK] Detecções: {det_img_path}")

        ocr_img_path = os.path.join(OUTPUT_DIR, f"{base_name}_ocr.png")
        detector.visualize_ocr(args.image, detector.ocr_results, ocr_img_path)
        print(f"      [OK] OCR:       {ocr_img_path}")
        print()

        # ── Etapa 3: Análise STRIDE ────────────────────────────────
        print("[3/4] Realizando análise de ameaças STRIDE…")
        analyzer = STRIDEAnalyzer()
        threat_model = analyzer.generate_threat_model(components)

        summary = threat_model["summary"]
        print("      [OK] Análise concluída")
        print(f"        Total: {summary['total_threats']}  "
              f"C={summary['critical_threats']}  H={summary['high_threats']}  "
              f"M={summary['medium_threats']}  L={summary['low_threats']}")
        print()

        # ── Etapa 3b: Análise Executiva LLM (opcional) ─────────────
        llm_analysis = None
        if args.use_llm:
            print("[3b/4] Gerando análise executiva via LLM…")
            from llm_reviewer import LLMReviewer
            from config import LLMConfig
            llm_cfg = LLMConfig(model=args.llm_model)
            reviewer = LLMReviewer(config=llm_cfg)
            if reviewer.is_available():
                llm_analysis = reviewer.analyze_threat_model(threat_model)
                if llm_analysis:
                    threat_model["llm_analysis"] = llm_analysis
                    print(f"      [OK] Análise executiva gerada ({len(llm_analysis)} chars)")
                else:
                    print("      [WARN] LLM não retornou análise")
            else:
                print("      [WARN] Ollama indisponível — pulando análise executiva")
            print()

        # ── Etapa 4: Relatórios ────────────────────────────────────
        print("[4/4] Gerando relatórios…")
        generator = ThreatReportGenerator()

        if args.format in ("pdf", "all"):
            path = os.path.join(OUTPUT_DIR, f"{base_name}.pdf")
            generator.generate_pdf_report(
                threat_model, path,
                architecture_image=args.image,
                detections_image=det_img_path,
                ocr_image=ocr_img_path,
            )
            print(f"      [OK] PDF: {path}")

        if args.format in ("markdown", "all"):
            path = os.path.join(OUTPUT_DIR, f"{base_name}.md")
            generator.generate_markdown_report(
                threat_model, path,
                architecture_image=args.image,
                detections_image=det_img_path,
                ocr_image=ocr_img_path,
            )
            print(f"      [OK] Markdown: {path}")

        if args.format in ("latex", "all"):
            path = os.path.join(OUTPUT_DIR, f"{base_name}.tex")
            generator.generate_latex_report(
                threat_model, path,
                architecture_image=args.image,
                detections_image=det_img_path,
                ocr_image=ocr_img_path,
            )
            print(f"      [OK] LaTeX: {path}")

        print()

    except KeyboardInterrupt:
        logger.info("Cancelado pelo usuário.")
        sys.exit(130)
    except Exception as exc:
        logger.exception("Erro fatal: %s", exc)
        sys.exit(1)

    print("=" * 70)
    print("ANÁLISE CONCLUÍDA COM SUCESSO!")
    print("=" * 70)
    print(f"  • Componentes: {summary['total_components']}")
    print(f"  • Ameaças:     {summary['total_threats']}")
    print(f"  • Saída:       {OUTPUT_DIR}/")
    print()
    print("Próximos passos:")
    print("  1. Revisar o relatório gerado")
    print("  2. Priorizar mitigação de ameaças Críticas e Altas")
    print("  3. Implementar contramedidas recomendadas")
    print()


if __name__ == "__main__":
    main()
