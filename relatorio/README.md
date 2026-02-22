# Relatório (LaTeX)

## Arquivos

- `relatorio_tc5.tex`: relatório principal.
- `compile.py`: script Python para compilar em PDF.

## Imagens usadas

O `.tex` referencia as imagens já existentes no repositório:

- `../fluxograma.png`
- `../Fig1.png`
- `../Fig2.png`
- `../output_dir/relatorio_fig1_ocr.png`
- `../output_dir/relatorio_fig1_detections.png`
- `../output_dir/relatorio_fig2_ocr.png`
- `../output_dir/relatorio_fig2_detections.png`

## Como compilar (Windows / Python)

1. Instale MiKTeX (recomendado) ou TeX Live.
2. Abra um terminal no diretório `relatorio/`.
3. Execute:

```bash
python compile.py
```

O PDF será gerado em `relatorio/build/relatorio_tc5.pdf`.
