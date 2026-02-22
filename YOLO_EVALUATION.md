# Avaliação: Treinar YOLO para Detecção de Componentes AWS/Azure

## Situação Atual
- **Abordagem híbrida**: OCR + heurísticas + template matching
- **Pros**: funciona sem dataset, portável, rápido de iterar
- **Contras**: sensível a variações visuais, requer tunning manual

## YOLO: Vale a pena?

### ✅ Vantagens de treinar YOLO

1. **Detecção visual robusta**
   - Independente de OCR (funciona mesmo sem texto)
   - Reconhece ícones por aparência visual
   - Menos sensível a variações de fonte/layout

2. **Generalização**
   - Aprende padrões visuais de ícones AWS/Azure
   - Pode detectar componentes mesmo em diagramas estilizados
   - Reduz dependência de heurísticas manuais

3. **Performance**
   - Detecção em tempo real (YOLOv8 ~30-100 FPS)
   - Menos processamento que OCR + múltiplos passes

### ❌ Desafios e Riscos

1. **Dataset**
   - **CRÍTICO**: precisa de 500-2000+ imagens anotadas
   - Cada imagem precisa de bounding boxes + labels manualmente
   - Variabilidade: diferentes estilos de diagrama (draw.io, Lucidchart, Visio, PowerPoint)
   - Tempo de anotação: ~5-15 min/imagem → **50-300 horas** de trabalho

2. **Recursos computacionais**
   - GPU necessária para treinamento eficiente
   - Treinamento: 10-50 horas dependendo do dataset
   - Custo AWS/Azure GPU: $1-3/hora (se não tiver GPU local)

3. **Manutenção**
   - Novos serviços AWS/Azure exigem re-treino
   - Dataset desatualizado em 6-12 meses (novos ícones)
   - Ciclo de atualização contínuo

4. **Validação**
   - Risco de overfitting em poucos estilos de diagrama
   - Pode ter **pior** performance em diagramas não vistos
   - Requer split train/val/test rigoroso

## Datasets Existentes

### Opção 1: AWS Architecture Icons Dataset (❌ Não existe público)
- AWS não fornece dataset oficial de diagramas anotados
- Apenas biblioteca de ícones (SVG/PNG isolados)
- **Não serve** para treinar detector de diagramas completos

### Opção 2: Criar dataset próprio (⚠️ Viável mas trabalhoso)

**Fontes de imagens:**
- AWS Architecture Blog (exemplos de diagramas)
- Azure Architecture Center
- Tutoriais YouTube/Medium (screenshots)
- Repositórios GitHub com diagramas (README.md)
- Gerar diagramas sintéticos com draw.io + script

**Ferramentas de anotação:**
- LabelImg (instalado em requirements.txt)
- Roboflow (cloud, tem free tier)
- CVAT (open-source, auto-annotation ML-assisted)

**Estimativa realista:**
- 500 imagens mínimo
- 5-10 min/imagem para anotar
- **40-80 horas** de trabalho manual
- Mais 10-20 horas para treinar/validar/ajustar

### Opção 3: Transfer Learning + Few-Shot (✅ Recomendado se for fazer)

Usar YOLOv8 pré-treinado em COCO + fine-tune com ~100-200 imagens:
- Reduz dataset necessário (100-200 vs 500-2000)
- Convergência mais rápida (5-10 horas treino)
- Ainda assim: **20-40 horas** de anotação

## Recomendação

### Para MVP/Prova de Conceito (agora): ❌ **NÃO treinar YOLO**

**Justificativa:**
- Abordagem híbrida atual já atinge ~80-90% de precisão em diagramas bem formatados
- Custo/benefício desfavorável: 60-100 horas vs ganho incremental
- Risco de regressão em diagramas fora do dataset de treino
- Melhor investir tempo em:
  - Expandir keywords (já feito)
  - Refinar heurísticas de associação texto↔ícone
  - Template matching para ícones críticos (ex: Logic Apps)

### Para Produção/Escala (futuro): ✅ **Vale a pena**

**Se os seguintes critérios forem atendidos:**
- [ ] Volume de uso justifica investimento (>100 diagramas/mês processados)
- [ ] Budget para GPU e tempo de desenvolvimento (~$500 + 60-100 horas)
- [ ] Plano de manutenção contínua (re-treino trimestral)
- [ ] Equipe dedicada para curadoria de dataset

**Roadmap sugerido:**
1. **Fase 1** (1-2 semanas): Coletar 100-200 diagramas AWS/Azure variados
2. **Fase 2** (2-3 semanas): Anotar com LabelImg/Roboflow (dividir trabalho entre time)
3. **Fase 3** (1 semana): Treinar YOLOv8 com transfer learning
4. **Fase 4** (1 semana): Validar e comparar vs abordagem híbrida
5. **Fase 5**: Integrar melhor modelo (híbrido ou YOLO)

## Alternativa: Hybrid Approach++ (⚡ Ação Imediata)

Em vez de treinar YOLO do zero, melhorar detecção atual com:

1. **✅ Template matching expandido** (1-2 dias)
   - Coletar templates de 10-20 ícones AWS/Azure mais comuns
   - Usar multi-scale template matching (já implementado para Logic Apps)
   - Exemplo: Shield, CloudFront, WAF, RDS, ElastiCache, EFS

2. **✅ Shape detection aprimorada** (0.5-1 dia)
   - Reduzir thresholds de área mínima (já feito agora)
   - Adicionar detector de ícones circulares (muitos AWS são redondos)
   - Melhorar associação shape↔texto para ícones pequenos

3. **✅ OCR boost com pré-processamento** (0.5-1 dia)
   - Aplicar sharpening/contrast antes de OCR
   - Rodar OCR em múltiplas resoluções (mag_ratio)
   - Combinar resultados de EasyOCR + Tesseract

**Estimativa:** 2-4 dias vs 60-100 horas de YOLO
**Ganho esperado:** +5-10% precisão (de 85% → 90-95%)

## Conclusão

✅ **Ação recomendada AGORA**: Hybrid Approach++ (implementar templates para ícones AWS críticos)

❌ **Adiar YOLO** até ter:
- Volume que justifique
- Time/budget para dataset
- Validação de que híbrido não atende

📊 **Se decidir fazer YOLO:**
- Usar YOLOv8 + transfer learning
- Mínimo 100-200 imagens bem anotadas
- Orçar 60-100 horas totais
- Começar com AWS Architecture Icons como baseline
