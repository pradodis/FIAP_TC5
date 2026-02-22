import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        raise SystemExit(proc.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compila o relatório LaTeX em PDF.")
    parser.add_argument(
        "--tex",
        default="relatorio_tc5.tex",
        help="Arquivo .tex (relativo ao diretório do script, por padrão).",
    )
    parser.add_argument(
        "--outdir",
        default="build",
        help="Diretório de saída (relativo ao diretório do script, por padrão).",
    )
    args = parser.parse_args()

    here = Path(__file__).resolve().parent
    tex_path = (here / args.tex).resolve() if not os.path.isabs(args.tex) else Path(args.tex)
    outdir = (here / args.outdir).resolve() if not os.path.isabs(args.outdir) else Path(args.outdir)

    if not tex_path.exists():
        print(f"ERRO: arquivo .tex não encontrado: {tex_path}", file=sys.stderr)
        return 2

    outdir.mkdir(parents=True, exist_ok=True)

    latexmk = shutil.which("latexmk")
    pdflatex = shutil.which("pdflatex")

    print(f"Compilando {tex_path.name} -> {outdir / (tex_path.stem + '.pdf')}")

    # Preferir latexmk (resolve referências e dependências automaticamente)
    if latexmk:
        cmd = [
            latexmk,
            "-pdf",
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-outdir={str(outdir)}",
            str(tex_path),
        ]
        try:
            run(cmd)
            return 0
        except SystemExit:
            # latexmk falhou (ex.: falta Perl); fazer fallback para pdflatex
            print("AVISO: latexmk falhou, usando pdflatex como fallback...")

    if not pdflatex:
        print(
            "ERRO: `pdflatex` não encontrado no PATH.\n"
            "Instale MiKTeX ou TeX Live e reabra o terminal.",
            file=sys.stderr,
        )
        return 3

    # Fallback: rodar 2x para resolver referências
    cmd = [
        pdflatex,
        "-interaction=nonstopmode",
        "-halt-on-error",
        f"-output-directory={str(outdir)}",
        str(tex_path),
    ]
    run(cmd)
    run(cmd)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
