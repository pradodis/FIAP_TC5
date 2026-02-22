# Guia Rápido: LLM Review com Qwen2.5

## 🚀 Setup Rápido (5 minutos)

### 1. Instalar Ollama
```powershell
# Baixar de: https://ollama.ai/download/windows
# Executar instalador
```

### 2. Iniciar Ollama
```powershell
ollama serve
```

### 3. Baixar Qwen2.5
```powershell
# Em outro terminal
ollama pull qwen2.5:14b
```

### 4. Testar Integração
```powershell
# Teste básico (sem imagem)
python test_llm_review.py

# Teste completo (com imagem)
python test_llm_review.py --image seu_diagrama.png
```

## 💡 Uso no Código

### Habilitar LLM Review
```python
from detector import ArchitectureDetector

detector = ArchitectureDetector(
    use_gpu=True,
    use_llm_review=True,        # ← Adicionar esta linha
    llm_model="qwen2.5:14b"     # ← Modelo a usar
)

components = detector.detect_components("diagram.png")
```

### Antes e Depois

**Sem LLM:**
```
- availabil it zone a
- vp c
- pr vote subnet
- |||
- data base
```

**Com LLM (Qwen2.5):**
```
- availability zone a  ← Corrigido
- vpc                  ← Corrigido
- private subnet       ← Corrigido
- (removido)           ← Filtrado como ruído
- database             ← Corrigido
```

## 📊 Resultados Esperados

- ✅ **+7% acurácia** na detecção de componentes
- ✅ **-80% falsos positivos** (ruído visual filtrado)
- ✅ **+5-15 correções** por diagrama típico
- ⏱️ **+2-5s** tempo de processamento (overhead aceitável)

## 🔍 Modelos Recomendados

| Modelo | VRAM | Velocidade | Qualidade |
|--------|------|------------|-----------|
| qwen2.5:14b ⭐ | 9GB | Rápido | Excelente |
| qwen2.5:7b | 4GB | Muito rápido | Boa |
| qwen2.5:3b | 2GB | Ultra rápido | Aceitável |

**Recomendação para RTX 5090:** Use `qwen2.5:14b`

## 📖 Documentação Completa

Veja [LLM_INTEGRATION.md](LLM_INTEGRATION.md) para:
- Setup detalhado
- Troubleshooting
- Benchmarks completos
- API reference
- Casos de uso avançados

## ⚠️ Troubleshooting

**Erro: "Could not connect to Ollama"**
```powershell
ollama serve
```

**Erro: "Model not found"**
```powershell
ollama pull qwen2.5:14b
```

**Performance lenta?**
- Use modelo menor: `qwen2.5:7b`
- Ou desabilite: `use_llm_review=False`
