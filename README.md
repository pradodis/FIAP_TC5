# FIAP — Modelagem de Ameaças Utilizando IA

**Tech Challenge 5 · Software Security · 2026**

## Descrição

Sistema de modelagem de ameaças automatizada que utiliza Inteligência
Artificial para interpretar diagramas de arquitetura de software e gerar
relatórios STRIDE completos — com vulnerabilidades, scoring de risco e
contramedidas específicas por componente.

### O que o sistema faz

1. **Detecta componentes** em imagens de diagramas de arquitetura (YOLOv8 + OCR)
2. **Identifica conexões** entre componentes via análise de linhas (Hough)
3. **Analisa ameaças STRIDE** com base de conhecimento de 114 ameaças para 27 tipos
4. **Gera relatórios** em PDF, Markdown e LaTeX com mitigações e referências

## Metodologia STRIDE

| Categoria | Descrição |
|-----------|-----------|
| **S**poofing | Falsificação de identidade |
| **T**ampering | Adulteração de dados |
| **R**epudiation | Repúdio de ações |
| **I**nformation Disclosure | Vazamento de informações |
| **D**enial of Service | Negação de serviço |
| **E**levation of Privilege | Escalação de privilégios |

## Arquitetura da Solução

```
Imagem de Diagrama
        │
        ▼
┌───────────────────┐
│  YOLOv8s          │──► Detecção visual (28 classes)
│  + EasyOCR        │──► Reclassificação por texto
│  + Heurísticas    │──► Fallback para componentes sem YOLO
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│  Análise de       │──► Detecção de conexões (Canny + Hough)
│  Conexões         │──► Ameaças de fluxo de dados
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│  STRIDE Analyzer  │──► 114 ameaças específicas (27 tipos)
│                   │──► Scoring: severidade × probabilidade
│                   │──► Mitigações + referências (OWASP, CWE)
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│  Report Generator │──► PDF (ReportLab)
│                   │──► Markdown
│                   │──► LaTeX
└───────────────────┘
```

## Resultados do Modelo

### Evolução do Treinamento

| Modelo | Arquitetura | Dataset | Épocas | mAP₅₀ | mAP₅₀₋₉₅ |
|--------|-------------|---------|--------|--------|-----------|
| v1 | YOLOv8n | 1.000 sintéticas | 100 | 0,865 | 0,627 |
| v2 | YOLOv8n | 1.000 sint. + 31 reais | 200 | 0,817 | 0,555 |
| **v3** | **YOLOv8s** | **1.000 sint. + 31 reais** | **200** | **0,947** | **0,699** |

O modelo v3 (YOLOv8s, 11M parâmetros) alcançou **mAP₅₀ = 0,947**, treinado
com `imgsz=1280` e otimizações de augmentation para diagramas.

### Avaliação nos Casos de Teste

| Caso | Componentes | Tipos distintos | Unknown | Ameaças | Críticas | Altas |
|------|-------------|-----------------|---------|---------|----------|-------|
| Fig1 (AWS) | 25 | 16 | 0 | 243 | 67 | 160 |
| Fig2 (Azure) | 11 | 7 | 0 | 93 | 22 | 65 |

**Zero componentes `unknown`** em ambos os casos de teste.

## Dataset

### Construção

O dataset foi construído em duas etapas:

1. **Dataset sintético** (gerado automaticamente):
   - 1.194 ícones de arquitetura (AWS, Azure, genéricos)
   - 1.000 imagens de treino geradas com posicionamento aleatório
   - Script: `synthetic_dataset_generator.py`

2. **Dataset real** (anotado manualmente):
   - 31 diagramas reais de arquitetura (AWS Architecture Center, documentações)
   - Anotados com ferramenta semi-automática (`semi_annotator.py`)
   - Pré-anotação YOLO + correção manual + exportação YOLO format

### Anotação

A ferramenta `semi_annotator.py` oferece:
- Pré-anotação automática com modelo YOLO existente
- Interface gráfica com zoom/pan para diagramas grandes
- Classificação OCR assistida
- Exportação em formato YOLO (labels `.txt`)

## Instalação

### 1. Criar e ativar ambiente virtual

```bash
python -m venv fiap
# Windows:
fiap\Scripts\activate
# Linux/Mac:
source fiap/bin/activate
```

### 2. Instalar dependências

```bash
pip install -r requirements.txt
```

## Uso

### Análise de diagrama (pipeline completo)

```bash
# Com modelo YOLO + GPU
python app.py -i diagrama.png --model models/component_detector_v3/weights/best.pt --gpu

# Gerar todos os formatos (PDF + Markdown + LaTeX)
python app.py -i diagrama.png --model models/component_detector_v3/weights/best.pt --gpu --format all

# Com revisão LLM opcional (requer Ollama)
python app.py -i diagrama.png --model models/component_detector_v3/weights/best.pt --gpu --use-llm
```

### Treinamento do modelo

```bash
# Treino com dataset sintético + real
python train.py

# Merge de datasets e retreinamento
python merge_and_retrain.py
```

### Obtenção do Modelo Treinado

O modelo `best.pt` não está incluído no repositório para manter o tamanho
controlado. Você tem três opções:

1. **Treinar localmente** (recomendado):
   ```bash
   python train.py
   ```
   Gerará `models/component_detector_v3/weights/best.pt` (22 MB).

2. **Baixar do Release** (se disponível):
   Verifique a aba "Releases" no GitHub para downloads pré-treinados.

3. **Usar versão pré-computada**:
   Solicite ao responsável do projeto.

### Diagnóstico de GPU

```bash
python app.py --diagnose-gpu
```

## Estrutura de Arquivos

```
FIAP_TC5/
├── app.py                          # Pipeline principal (CLI)
├── config.py                       # Configuração centralizada (28 classes, keywords, YOLO/OCR config)
├── detector.py                     # Detecção YOLO + OCR + reclassificação + conexões
├── stride_analyzer.py              # Análise STRIDE (114 ameaças, 27 tipos, fluxos de dados)
├── report_generator.py             # Geração de relatórios (PDF, Markdown, LaTeX)
├── train.py                        # Treinamento YOLOv8 com transfer learning
├── merge_and_retrain.py            # Merge de datasets e retreinamento otimizado
├── semi_annotator.py               # Anotação semi-automática com GUI
├── synthetic_dataset_generator.py  # Geração de dataset sintético
├── download_diagrams.py            # Download de diagramas reais
├── nlp_helper.py                   # Pré-processamento NLP para OCR
├── llm_reviewer.py                 # Revisão LLM (Ollama/Qwen2.5)
├── requirements.txt                # Dependências Python
│
├── models/                         # Modelos treinados
│   ├── component_detector/         #   v1 (YOLOv8n, sintético)
│   ├── component_detector_v2/      #   v2 (YOLOv8n, mixed)
│   └── component_detector_v3/      #   v3 (YOLOv8s, mixed, mAP50=0.947)
│       └── weights/best.pt
│
├── real_dataset/                   # Dataset real anotado (31 diagramas)
│   ├── images/train/
│   └── labels/train/
│
├── synthetic_dataset/              # Dataset sintético (1000 imagens)
├── icons_classified/               # 1194 ícones organizados por tipo
│
├── output_dir/                     # Relatórios e visualizações geradas
├── relatorio/                      # Relatório acadêmico LaTeX (19 páginas)
│   └── relatorio_tc5.tex
│
├── Fig1.png                        # Caso de teste 1 (AWS)
└── Fig2.png                        # Caso de teste 2 (Azure)
```

## Componentes Detectados (28 classes)

### AWS
Users, CloudFront, WAF, VPC, Subnet, Load Balancer, Auto Scaling,
EC2/ECS (Compute), RDS (Database), ElastiCache (Cache), S3 (Storage),
CloudTrail (Monitoring), Backup, CloudWatch

### Azure
Microsoft Entra ID (Security), API Gateway, Logic Apps, Azure Services,
Developer Portal, Resource Group

### Genéricos
Database, API, Web Server/Service, Application, Cache,
Message Queue, CDN, Container, Email, Availability Zone

## Tecnologias

- **Python 3.10** + PyTorch 2.x + CUDA
- **YOLOv8** (Ultralytics) — detecção de objetos
- **EasyOCR** — reconhecimento de texto multi-escala
- **OpenCV** — processamento de imagem e detecção de conexões
- **ReportLab** — geração de PDFs
- **Ollama** (opcional) — revisão LLM com Qwen2.5

## Entregáveis

- ✅ Código fonte completo (detecção, análise, relatórios)
- ✅ Dataset construído (1.194 ícones + 1.000 sintéticas + 31 reais anotadas)
- ✅ Modelo treinado (3 versões, mAP₅₀ = 0,947)
- ✅ Sistema STRIDE (114 ameaças, 27 tipos, fluxos de dados)
- ✅ Relatórios automatizados (PDF, Markdown, LaTeX)
- ✅ Documentação detalhada (relatório acadêmico + README)

## Licença

Projeto acadêmico — FIAP 2026
