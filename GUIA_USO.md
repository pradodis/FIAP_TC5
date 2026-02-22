# Guia de Instalação e Uso

## Instalação do Ambiente "fiap"

### 1. Criar Ambiente Virtual

```powershell
python -m venv fiap
```

### 2. Ativar o Ambiente

```powershell
.\fiap\Scripts\activate
```

### 3. Atualizar pip

```powershell
python -m pip install --upgrade pip
```

### 4. Instalar Dependências

```powershell
pip install -r requirements.txt
```

### 5. Instalar Tesseract OCR

Baixe e instale o Tesseract OCR:
- Windows: https://github.com/UB-Mannheim/tesseract/wiki
- Adicione o Tesseract ao PATH do sistema

Ou instale via chocolatey:
```powershell
choco install tesseract
```

## Uso Básico

### Análise de Diagrama de Arquitetura

```powershell
python app.py --image arquitetura1.png --output relatorio.pdf
```

### Análise com Visualização

```powershell
python app.py --image diagrama.jpg --output relatorio.pdf --visualize
```

### Gerar Relatório em Múltiplos Formatos

```powershell
python app.py --image arch.png --output report.pdf --format both
```

## Exemplos de Comando

### Análise Simples
```powershell
python app.py -i figura1.png -o relatorio_figura1.pdf
```

### Análise Completa com Visualização
```powershell
python app.py -i figura2.png -o relatorio_figura2.pdf -f both -v
```

### Usando GPU (se disponível)
```powershell
python app.py -i arquitetura.png -o relatorio.pdf --gpu
```

## Anotação de Dataset

### Modo Interativo
```powershell
python dataset_annotator.py --images ./images --output ./dataset --mode interactive
```

### Converter para Formato YOLO
```powershell
python dataset_annotator.py --images ./images --output ./dataset --mode convert
```

### Gerar YAML do Dataset
```powershell
python dataset_annotator.py --images ./images --output ./dataset --mode yaml
```

## Treinamento de Modelo

### Treinar Modelo
```powershell
python train.py --dataset ./dataset/dataset.yaml --epochs 100 --batch 16
```

### Avaliar Modelo
```powershell
python train.py --dataset ./dataset/dataset.yaml --mode eval --weights ./models/component_detector/weights/best.pt
```

### Fazer Predição
```powershell
python train.py --dataset ./dataset/dataset.yaml --mode predict --weights ./models/best.pt --image test.png
```

## Estrutura de Pastas Recomendada

```
FIAP_TC5/
├── images/              # Imagens de entrada
│   ├── arquitetura1.png
│   └── arquitetura2.png
├── dataset/             # Dataset anotado
│   ├── images/
│   ├── labels/
│   └── annotations.json
├── models/              # Modelos treinados
│   └── component_detector/
│       └── weights/
│           └── best.pt
└── output/              # Relatórios gerados
    ├── relatorio1.pdf
    └── relatorio1.md
```

## Resolução de Problemas

### Erro: "Tesseract not found"
Instale o Tesseract OCR e adicione ao PATH.

### Erro: "CUDA not available"
Normal se não tiver GPU NVIDIA. O sistema funcionará em CPU.

### Erro: "No module named 'torch'"
Execute: `pip install torch torchvision`

### Imagem não processada corretamente
- Verifique se a imagem está legível
- Tente aumentar o contraste da imagem
- Certifique-se que o texto está claro e grande o suficiente

## Contato

FIAP - Tech Challenge 5
Software Security
