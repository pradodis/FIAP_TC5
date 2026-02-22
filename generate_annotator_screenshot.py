"""
Gera mockup da interface do semi_annotator.py
mostrando viewport, minimap, HUD e anotações YOLO.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import Rectangle
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import tempfile
import os

# Use Windows temp directory
temp_dir = tempfile.gettempdir()
temp_diagram_path = os.path.join(temp_dir, 'diagrama_mock.png')

# Criar uma imagem de diagrama mockado (similar ao Fig1)
diagram_size = (800, 600)
diagram = Image.new('RGB', diagram_size, 'white')
draw = ImageDraw.Draw(diagram)

# Desenhar alguns componentes mockados
# VPC
draw.rectangle([50, 50, 750, 550], outline='blue', width=2)
draw.text((60, 60), 'VPC', fill='black')

# Subnets
draw.rectangle([100, 100, 350, 250], outline='green', width=1)
draw.text((110, 110), 'Public Subnet', fill='black')

draw.rectangle([400, 100, 700, 250], outline='green', width=1)
draw.text((410, 110), 'Private Subnet', fill='black')

# Services inside subnets (represented as rectangles with icons)
# ALB
draw.rectangle([120, 130, 170, 170], fill='lightblue', outline='blue', width=2)
draw.text((125, 140), 'ALB', fill='black')

# EC2
draw.rectangle([200, 130, 250, 170], fill='lightyellow', outline='orange', width=2)
draw.text((205, 140), 'EC2', fill='black')

# RDS
draw.rectangle([430, 130, 480, 170], fill='lightcoral', outline='red', width=2)
draw.text((435, 140), 'RDS', fill='black')

# Database
draw.rectangle([550, 130, 600, 170], fill='lightcoral', outline='red', width=2)
draw.text((555, 140), 'Cache', fill='black')

# S3
draw.rectangle([120, 300, 170, 340], fill='lightgreen', outline='darkgreen', width=2)
draw.text((125, 310), 'S3', fill='black')

# CloudTrail
draw.rectangle([200, 300, 250, 340], fill='lightyellow', outline='orange', width=2)
draw.text((205, 310), 'Monitor', fill='black')

# Connections (arrows)
draw.line([(150, 170), (150, 300)], fill='gray', width=2)
draw.line([(220, 170), (220, 300)], fill='gray', width=2)

# Save diagram
diagram.save(temp_diagram_path)

# ============== CREATE ANNOTATOR SCREENSHOT ==============
fig = plt.figure(figsize=(16, 10), dpi=100)

# Main viewport (center)
ax_viewport = plt.subplot(1, 2, 1)
diagram_pil = Image.open(temp_diagram_path)
ax_viewport.imshow(diagram_pil)

# Draw some YOLO bounding boxes (mock annotations)
from matplotlib.patches import Rectangle as MplRect
bboxes = [
    (120, 130, 50, 40, 'ALB', 'blue'),
    (200, 130, 50, 40, 'EC2', 'orange'),
    (430, 130, 50, 40, 'RDS', 'red'),
    (550, 130, 50, 40, 'Cache', 'red'),
    (120, 300, 50, 40, 'S3', 'darkgreen'),
    (200, 300, 50, 40, 'Monitor', 'orange'),
]

for x, y, w, h, label, color in bboxes:
    bbox = MplRect((x, y), w, h, linewidth=2, edgecolor=color, facecolor='none', linestyle='--')
    ax_viewport.add_patch(bbox)
    ax_viewport.text(x, y-5, label, fontsize=7, color=color, weight='bold',
                    bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))

ax_viewport.set_title('Viewport Principal (Zoom 4.0x) — Fig1.png', fontsize=11, weight='bold')
ax_viewport.set_xlim(-50, 850)
ax_viewport.set_ylim(650, -50)
ax_viewport.axis('off')

# ============== RIGHT PANEL: CONTROLS + MINIMAP ==============
ax_right = plt.subplot(1, 2, 2)
ax_right.set_xlim(0, 10)
ax_right.set_ylim(0, 10)
ax_right.axis('off')

# HUD Info box (top)
hud_box = mpatches.FancyBboxPatch((0.2, 8), 9.6, 1.7, 
                                   boxstyle="round,pad=0.1",
                                   edgecolor='black', facecolor='#F0F0F0',
                                   linewidth=2)
ax_right.add_patch(hud_box)

ax_right.text(5, 9.3, '🎯 HUD — Informações em Tempo Real', 
             fontsize=10, weight='bold', ha='center')
ax_right.text(0.5, 8.8, 'Classe: ALB  |  Zoom: 4.0x  |  Progresso: 5/31 imagens', 
             fontsize=8, family='monospace')
ax_right.text(0.5, 8.4, 'Arquivo: Fig1.png  |  Boxes: 6/7  |  Modo: Edição', 
             fontsize=8, family='monospace')

# Class selector (middle)
class_box = mpatches.FancyBboxPatch((0.2, 5.5), 9.6, 2.2,
                                     boxstyle="round,pad=0.1",
                                     edgecolor='black', facecolor='#E8F4F8',
                                     linewidth=2)
ax_right.add_patch(class_box)

ax_right.text(5, 7.4, '📂 Seletor de Classes (28 classes)', 
             fontsize=10, weight='bold', ha='center')

classes_display = [
    'API      Database    Compute    Load Balancer    Security',
    'Storage   Monitoring  Container  User  VPC',
    'Subnet    Cache       Email      Web Service    Backup',
    '→ ALB (selecionada)  Auto Scaling  WAF  CDN  Application'
]

for i, line in enumerate(classes_display):
    ax_right.text(0.5, 6.9 - i*0.35, line, fontsize=7, family='monospace')

# Minimap (bottom)
minimap_box = mpatches.FancyBboxPatch((0.2, 0.5), 4, 4.5,
                                       boxstyle="round,pad=0.1",
                                       edgecolor='black', facecolor='white',
                                       linewidth=2)
ax_right.add_patch(minimap_box)

ax_right.text(2.2, 4.8, 'Minimap (Visão Geral)', fontsize=9, weight='bold', ha='center')

# Draw miniaturized diagram
minimap_positions = [(0.5, 3.8), (1.2, 3.8), (1.9, 3.8),
                     (0.5, 2.8), (1.2, 2.8), (1.9, 2.8),
                     (0.5, 1.8), (1.2, 1.8)]
for x, y in minimap_positions:
    rect = mpatches.Rectangle((x, y), 0.35, 0.35, linewidth=1, 
                              edgecolor='gray', facecolor='lightblue', alpha=0.7)
    ax_right.add_patch(rect)

# Viewport indicator (red rectangle)
viewport_rect = mpatches.Rectangle((0.5, 3.0), 1.7, 1.3, linewidth=2,
                                    edgecolor='red', facecolor='none', 
                                    linestyle='--')
ax_right.add_patch(viewport_rect)
ax_right.text(2.5, 3.5, '← Viewport\n   indicator', fontsize=7, color='red', weight='bold')

# Button panel (bottom right)
button_box = mpatches.FancyBboxPatch((5, 0.5), 4.8, 4.5,
                                      boxstyle="round,pad=0.1",
                                      edgecolor='black', facecolor='#FFF8DC',
                                      linewidth=2)
ax_right.add_patch(button_box)

ax_right.text(7.2, 4.8, '🎮 Controles', fontsize=9, weight='bold', ha='center')

buttons = [
    '▶ Próxima (→)',
    '◀ Anterior (←)',
    '+ Zoom (ScrollUp)',
    '- Zoom (ScrollDown)',
    '✓ Salvar Anotações (S)',
    '🗑 Remover Bbox (Del)',
    '📁 Exportar YOLO',
]

for i, btn in enumerate(buttons):
    y_pos = 4.3 - i * 0.5
    btn_rect = mpatches.FancyBboxPatch((5.2, y_pos - 0.18), 4.4, 0.35,
                                        boxstyle="round,pad=0.02",
                                        edgecolor='#333', facecolor='white',
                                        linewidth=1)
    ax_right.add_patch(btn_rect)
    ax_right.text(7.4, y_pos, btn, fontsize=7, ha='center', va='center',
                 family='monospace')

# Title
fig.suptitle('semi_annotator.py — Interface de Anotação Semi-Automática', 
            fontsize=13, weight='bold', y=0.98)

# Subtitle
fig.text(0.5, 0.01, 'Pré-anotação YOLO + Correção Manual + Exportação YOLO Format para Treinamento', 
        ha='center', fontsize=9, style='italic', color='#666')

plt.tight_layout(rect=[0, 0.02, 1, 0.96])
plt.savefig('e:\\FIAP_TC5\\relatorio\\assets\\semi_annotator_screenshot.png', 
           dpi=150, bbox_inches='tight', facecolor='white', edgecolor='none')
print("✓ semi_annotator_screenshot.png gerado com sucesso!")
print("  Localização: e:\\FIAP_TC5\\relatorio\\assets\\semi_annotator_screenshot.png")
plt.close()

# Clean up temp file
os.remove(temp_diagram_path)
