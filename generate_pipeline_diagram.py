"""
Gera diagrama detalhado do pipeline STRIDE Threat Modeling
com todos os estágios e componentes sub-detalhados.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

# Configuração
fig, ax = plt.subplots(1, 1, figsize=(18, 12), dpi=150)
ax.set_xlim(0, 18)
ax.set_ylim(0, 12)
ax.axis('off')

# Cores
color_input = '#E8F4F8'
color_detection = '#C8E6F5'
color_training = '#FFE8CC'
color_llm = '#F0E6FF'
color_stride = '#E6F7E6'
color_output = '#FFE6E6'
color_arrow = '#333333'
color_border = '#1a1a1a'

def create_box(ax, x, y, w, h, text, color, fontsize=10, weight='normal'):
    """Cria uma caixa com texto."""
    box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1",
                          edgecolor=color_border, facecolor=color, 
                          linewidth=2, clip_on=False)
    ax.add_patch(box)
    ax.text(x + w/2, y + h/2, text, ha='center', va='center', 
            fontsize=fontsize, weight=weight, wrap=True)

def create_arrow(ax, x1, y1, x2, y2, label=''):
    """Cria uma seta entre dois pontos."""
    arrow = FancyArrowPatch((x1, y1), (x2, y2),
                           arrowstyle='->', mutation_scale=30,
                           color=color_arrow, linewidth=2.5,
                           antialiased=True)
    ax.add_patch(arrow)
    if label:
        mid_x, mid_y = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mid_x + 0.3, mid_y + 0.2, label, fontsize=8, 
                style='italic', color='#555555')

# === ENTRADA ===
create_box(ax, 0.5, 10, 2, 1.5, 'ENTRADA\n\nImagem de\nDiagrama', 
           color_input, fontsize=11, weight='bold')

# === ETAPA 1: DETECÇÃO DE COMPONENTES ===
create_box(ax, 4, 10.5, 3.5, 2, 'DETECÇÃO DE COMPONENTES', 
           color_detection, fontsize=12, weight='bold')

# Sub-boxes da detecção
create_box(ax, 4.2, 11.8, 1.5, 0.6, 'YOLOv8s\n(28 classes)', color_detection, fontsize=8)
create_box(ax, 5.8, 11.8, 1.5, 0.6, 'EasyOCR\nmulti-escala', color_detection, fontsize=8)
create_box(ax, 4.2, 11, 1.5, 0.6, 'Reclassifi-\ncação OCR', color_detection, fontsize=8)
create_box(ax, 5.8, 11, 1.5, 0.6, 'Fallback\nheurístico', color_detection, fontsize=8)

# Setas
create_arrow(ax, 2.5, 10.75, 4, 10.75)

# === ETAPA 1.5: TREINAMENTO YOLO ===
create_box(ax, 0.5, 7, 3.5, 2.5, 'TREINAMENTO YOLO', 
           color_training, fontsize=12, weight='bold')

# Sub-boxes do treinamento
create_box(ax, 0.7, 9, 1.5, 0.7, 'v1: YOLOv8n\nSintético\nmAP=0.865', 
           color_training, fontsize=7)
create_box(ax, 2.3, 9, 1.5, 0.7, 'v2: YOLOv8n\n+ Real (31 img)\nmAP=0.817', 
           color_training, fontsize=7)

create_box(ax, 0.7, 8, 1.5, 0.7, 'Dataset\n1.194 ícones\n1.000 sintéticas', 
           color_training, fontsize=7)
create_box(ax, 2.3, 8, 1.5, 0.7, 'v3: YOLOv8s\n11M params\nmAP=0.947 ✓', 
           color_training, fontsize=7, weight='bold')

create_box(ax, 0.7, 7.1, 3.1, 0.6, '→ Treinar com merge_and_retrain.py', 
           '#FFFACD', fontsize=7)

# Seta do treinamento para detecção
create_arrow(ax, 4, 8.25, 4, 10.5, 'usa')

# === ETAPA 2: ANÁLISE DE CONEXÕES ===
create_box(ax, 8, 10.5, 2.5, 2, 'ANÁLISE DE\nCONEXÕES', 
           color_stride, fontsize=11, weight='bold')

# Sub-boxes
create_box(ax, 8.1, 11.8, 1.15, 0.6, 'Canny Edge\nDetection', color_stride, fontsize=8)
create_box(ax, 9.35, 11.8, 1.15, 0.6, 'Hough\nTransform', color_stride, fontsize=8)
create_box(ax, 8.1, 11, 2.3, 0.6, 'Mapear fluxos dados entre componentes', 
           color_stride, fontsize=7)

create_arrow(ax, 7.5, 10.75, 8, 10.75)

# === ETAPA 3: ANÁLISE STRIDE ===
create_box(ax, 11, 10.5, 3, 2, 'ANÁLISE STRIDE', 
           color_stride, fontsize=12, weight='bold')

# Sub-boxes
create_box(ax, 11.2, 11.8, 1.35, 0.6, 'Base de\nConhecimento\n114 ameaças', color_stride, fontsize=7)
create_box(ax, 12.7, 11.8, 1, 0.6, 'Scoring:\nSev × Prob', color_stride, fontsize=7)

create_box(ax, 11.2, 11, 2.75, 0.6, '27 tipos de componentes + Connection Threats', 
           color_stride, fontsize=7)

create_arrow(ax, 10.5, 10.75, 11, 10.75)

# === ETAPA 3B: ANÁLISE EXECUTIVA COM LLM ===
create_box(ax, 14.5, 10.5, 3, 2, 'SUMÁRIO EXECUTIVO\nLLM', 
           color_llm, fontsize=11, weight='bold')

# Sub-boxes
create_box(ax, 14.7, 11.8, 1.3, 0.6, 'Ollama\nQwen2.5:14b', color_llm, fontsize=7)
create_box(ax, 16.1, 11.8, 1.3, 0.6, 'Análise PT-BR', color_llm, fontsize=7)

create_box(ax, 14.7, 11, 2.75, 0.6, 'Visão Geral | Críticos | Padrões | Recomendações | Compliance', 
           color_llm, fontsize=6)

create_arrow(ax, 14, 10.75, 14.5, 10.75)

# === ETAPA 4: GERAÇÃO DE RELATÓRIOS ===
create_box(ax, 6, 8, 4, 1.8, 'GERAÇÃO DE RELATÓRIOS', 
           color_output, fontsize=12, weight='bold')

# Sub-boxes
create_box(ax, 6.2, 8.8, 1.2, 0.7, 'PDF\nReportLab', color_output, fontsize=8)
create_box(ax, 7.6, 8.8, 1.2, 0.7, 'Markdown', color_output, fontsize=8)
create_box(ax, 9, 8.8, 1, 0.7, 'LaTeX', color_output, fontsize=8)

create_box(ax, 6.2, 8, 3.8, 0.6, 'Metodologia | Ameaças | Análise LLM | Conclusão', 
           color_output, fontsize=7)

# Setas convergindo para relatórios
create_arrow(ax, 12.4, 10.5, 8.5, 9.8)  # De STRIDE
create_arrow(ax, 16, 10.5, 9, 9.8)  # De LLM

# === SAÍDA FINAL ===
create_box(ax, 6.5, 5.5, 3, 1.5, 'SAÍDA\n\nRelatórios\ndetalhados\nem 3 formatos', 
           color_output, fontsize=11, weight='bold')

create_arrow(ax, 7.5, 8, 7.5, 7)

# === LEGENDA / ANOTAÇÕES ===
ax.text(0.5, 5.5, 'PIPELINE DETALHADO — THREAT MODELING COM IA', 
        fontsize=16, weight='bold')

# Timeline/fluxo na base
ax.text(0.5, 4.7, 'Fluxo sequencial:', fontsize=10, weight='bold')
ax.text(0.5, 4.2, '① Detecção YOLO+OCR → ② Treino iterativo dos modelos → ③ Análise STRIDE → ④ Análise executiva LLM → ⑤ Relatórios', 
        fontsize=9, style='italic')

# Recursos/requisitos na base
ax.text(0.5, 3.5, 'REQUISITOS:', fontsize=10, weight='bold')
ax.text(0.5, 3, '• Python 3.10 + PyTorch 2.x + CUDA  • YOLOv8 (11M params)  • EasyOCR  • Ollama (opcional)', 
        fontsize=8)
ax.text(0.5, 2.5, '• OpenCV (Canny, Hough)  • ReportLab  • 28 classes de componentes  • 114 ameaças STRIDE', 
        fontsize=8)

# Saídas
ax.text(0.5, 1.8, 'SAÍDAS FINAIS:', fontsize=10, weight='bold')
ax.text(0.5, 1.3, '✓ Componentes detectados  ✓ Conexões mapeadas  ✓ Ameaças identificadas (Críticas/Altas/Médias/Baixas)', 
        fontsize=8)
ax.text(0.5, 0.8, '✓ Análise executiva por IA  ✓ Recomendações prioritárias  ✓ Referências normativas (OWASP, CWE)', 
        fontsize=8)

plt.tight_layout()
plt.savefig('e:\\FIAP_TC5\\relatorio\\assets\\pipeline_miro.png', dpi=150, bbox_inches='tight', 
            facecolor='white', edgecolor='none')
print("✓ pipeline_miro.png gerado com sucesso!")
print("  Localização: e:\\FIAP_TC5\\relatorio\\assets\\pipeline_miro.png")
plt.close()
