"""
Revisor LLM via Ollama
=======================

Classifica / valida componentes de arquitetura usando um modelo de
linguagem local (Ollama).  Inclui cache em memória, retries com
back-off e processamento em lote.

Funcionalidades:
  1. **review_component** — reclassifica tipo de componente
  2. **correct_ocr_text** — corrige typos/erros de OCR em nomes de serviços
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import requests

from config import COMPONENT_CLASSES, LLMConfig, get_logger

logger = get_logger(__name__)


@dataclass
class ReviewResult:
    original_type: str
    suggested_type: str
    confidence: float
    reasoning: str
    changed: bool


class LLMReviewer:
    """Classifica componentes e corrige OCR usando um LLM servido pelo Ollama."""

    SYSTEM_PROMPT = (
        "Você é um especialista em arquitetura de software. "
        "Dado o nome de um componente detectado em um diagrama, "
        "classifique-o em uma das categorias válidas. "
        "Responda APENAS com JSON: "
        '{"type": "<categoria>", "confidence": <0-1>, "reasoning": "<motivo>"}.'
    )

    OCR_SYSTEM_PROMPT = (
        "You are an expert in cloud architecture diagrams (AWS, Azure, GCP). "
        "You receive text extracted by OCR from architecture diagrams. "
        "The OCR text may contain typos, split words, or misrecognized characters. "
        "Your job is to correct the text to the most likely intended cloud service "
        "or component name.\n\n"
        "Rules:\n"
        "1. Fix obvious OCR errors (e.g., '0' for 'o', '1' for 'l', 'rn' for 'm')\n"
        "2. Merge incorrectly split words (e.g., 'Cloud Front' → 'CloudFront')\n"
        "3. Map to the official service name when possible (e.g., 'elasticashe' → 'ElastiCache')\n"
        "4. Keep the text unchanged if it looks correct\n"
        "5. Do NOT translate — keep the same language as input\n"
        "6. Respond ONLY with JSON: "
        '{"corrected": "<corrected text>", "confidence": <0-1>, "changed": <true/false>}'
    )

    def __init__(self, config: LLMConfig | None = None) -> None:
        self.config = config or LLMConfig()
        self._cache: Dict[str, ReviewResult] = {}
        self._ocr_cache: Dict[str, str] = {}
        self._available: Optional[bool] = None

    # ── status ─────────────────────────────────────────────────────

    def is_available(self) -> bool:
        if self._available is not None:
            return self._available
        try:
            r = requests.get(f"{self.config.base_url}/api/tags", timeout=3)
            self._available = r.status_code == 200
        except Exception:
            self._available = False
        return self._available

    # Alias for backwards compatibility
    def check_connection(self) -> bool:
        return self.is_available()

    # ── OCR spell-check ────────────────────────────────────────────

    def correct_ocr_text(self, text: str) -> str:
        """Corrige erros de OCR em texto usando o LLM.

        Envia o texto extraído pelo OCR ao Ollama para correção de typos,
        caracteres trocados e nomes de serviços mal-reconhecidos.

        Returns:
            Texto corrigido (ou original se LLM indisponível/sem mudanças).
        """
        if not text or len(text.strip()) < 2:
            return text

        key = text.strip().lower()
        if key in self._ocr_cache:
            return self._ocr_cache[key]

        if not self.is_available():
            return text

        user_prompt = (
            f"OCR text to correct: \"{text}\"\n"
            "Correct any typos or OCR errors. Respond with JSON only."
        )

        parsed = self._call_llm(user_prompt, system_prompt=self.OCR_SYSTEM_PROMPT)
        if parsed is None:
            return text

        corrected = parsed.get("corrected", text)
        changed = parsed.get("changed", False)

        if changed and corrected and corrected != text:
            logger.info("  OCR LLM: '%s' → '%s' (conf=%.0f%%)",
                        text, corrected,
                        float(parsed.get("confidence", 0.5)) * 100)
            self._ocr_cache[key] = corrected
            return corrected

        self._ocr_cache[key] = text
        return text

    def correct_ocr_batch(self, texts: List[str]) -> List[str]:
        """Corrige uma lista de textos OCR em lote.

        Para eficiência, envia todos os textos em uma única chamada
        ao LLM quando possível.
        """
        if not texts:
            return texts
        if not self.is_available():
            return texts

        # Para poucos textos, usar chamadas individuais
        if len(texts) <= 3:
            return [self.correct_ocr_text(t) for t in texts]

        # Para muitos textos, tentar batch via uma única chamada
        # Verificar cache primeiro
        uncached_indices = []
        results = list(texts)  # cópia
        for i, text in enumerate(texts):
            key = text.strip().lower()
            if key in self._ocr_cache:
                results[i] = self._ocr_cache[key]
            else:
                uncached_indices.append(i)

        if not uncached_indices:
            return results

        # Montar prompt em lote
        uncached_texts = [texts[i] for i in uncached_indices]
        numbered = "\n".join(f"{j+1}. \"{t}\"" for j, t in enumerate(uncached_texts))
        batch_prompt = (
            f"Correct OCR errors in these {len(uncached_texts)} texts from an "
            "architecture diagram. Respond with JSON:\n"
            '{"corrections": [{"index": 1, "corrected": "...", "changed": true/false}, ...]}\n\n'
            f"{numbered}"
        )

        parsed = self._call_llm(batch_prompt, system_prompt=self.OCR_SYSTEM_PROMPT)
        if parsed and "corrections" in parsed:
            for item in parsed["corrections"]:
                idx = item.get("index", 0) - 1
                if 0 <= idx < len(uncached_indices):
                    original_idx = uncached_indices[idx]
                    corrected = item.get("corrected", texts[original_idx])
                    if item.get("changed", False) and corrected:
                        logger.info("  OCR LLM batch: '%s' → '%s'",
                                    texts[original_idx], corrected)
                        results[original_idx] = corrected
                    key = texts[original_idx].strip().lower()
                    self._ocr_cache[key] = results[original_idx]
        else:
            # Fallback: chamadas individuais
            for i in uncached_indices:
                results[i] = self.correct_ocr_text(texts[i])

        return results

    # ── API pública ────────────────────────────────────────────────

    def review_component(self, name: str, current_type: str) -> ReviewResult:
        key = f"{name}|{current_type}"
        if key in self._cache:
            return self._cache[key]

        if not self.is_available():
            return self._no_change(current_type)

        user_prompt = (
            f"Componente: '{name}'\n"
            f"Tipo detectado: '{current_type}'\n"
            f"Categorias válidas: {COMPONENT_CLASSES}\n"
            "Classifique."
        )

        parsed = self._call_llm(user_prompt)
        if parsed is None:
            return self._no_change(current_type)

        suggested = parsed.get("type", current_type)
        if suggested not in COMPONENT_CLASSES:
            suggested = current_type

        result = ReviewResult(
            original_type=current_type,
            suggested_type=suggested,
            confidence=float(parsed.get("confidence", 0.5)),
            reasoning=parsed.get("reasoning", ""),
            changed=suggested != current_type,
        )
        self._cache[key] = result

        if result.changed:
            logger.info("LLM reclassificou '%s': %s → %s (%.0f%%)",
                        name, current_type, suggested, result.confidence * 100)
        return result

    def review_batch(self, components: list) -> List[ReviewResult]:
        """Review a list of components. Each item must have .name and .component_type attributes."""
        results: List[ReviewResult] = []
        for comp in components:
            # Support both Component objects (with .name/.component_type) and raw strings
            if hasattr(comp, "name") and hasattr(comp, "component_type"):
                results.append(self.review_component(comp.name, comp.component_type))
            elif isinstance(comp, str):
                results.append(self.review_component(comp, "unknown"))
            else:
                results.append(self._no_change("unknown"))
        return results

    # ── Análise executiva do threat model ────────────────────────

    ANALYSIS_SYSTEM_PROMPT = (
        "Você é um especialista sênior em segurança da informação e arquitetura cloud. "
        "Você recebe um resumo de um relatório de modelagem de ameaças STRIDE gerado "
        "automaticamente a partir de um diagrama de arquitetura de software.\n\n"
        "Sua tarefa é produzir uma análise executiva em português do Brasil, cobrindo:\n"
        "1. **Visão Geral**: panorama dos riscos identificados.\n"
        "2. **Pontos Críticos**: os componentes e fluxos de maior risco, explicando por quê.\n"
        "3. **Padrões Observados**: tendências comuns nas ameaças (ex: falta de criptografia, "
        "excesso de privilégios, ausência de logging).\n"
        "4. **Recomendações Prioritárias**: ações concretas ordenadas por impacto.\n"
        "5. **Considerações de Compliance**: implicações LGPD, PCI-DSS ou SOC2 se aplicável.\n\n"
        "Escreva de forma profissional, direta e acionável. Use parágrafos curtos. "
        "NÃO repita as ameaças individuais — faça uma síntese de alto nível. "
        "Responda em texto puro (sem JSON, sem markdown headers)."
    )

    def analyze_threat_model(self, threat_model: dict) -> Optional[str]:
        """Gera análise executiva do threat model via LLM.

        Envia um resumo estruturado ao Ollama e retorna texto de análise
        em linguagem natural para inclusão no relatório.
        """
        if not self.is_available():
            logger.warning("LLM indisponível — análise executiva não gerada.")
            return None

        summary = threat_model.get("summary", {})
        components = threat_model.get("components", [])
        data_flows = threat_model.get("data_flows", [])

        # Montar resumo compacto para o LLM
        comp_summary = []
        for c in components:
            threats_by_cat = {}
            for t in c.get("threats", []):
                cat = t["category"]
                sev = t["severity"]
                threats_by_cat[cat] = sev
            comp_summary.append(
                f"  - {c['name']} ({c['type']}): "
                f"{len(c['threats'])} ameaças — "
                + ", ".join(f"{cat}({sev})" for cat, sev in threats_by_cat.items())
            )

        flow_summary = []
        for f in data_flows:
            flow_summary.append(
                f"  - {f['source']} → {f['target']}: {len(f['threats'])} ameaças"
            )

        prompt = (
            f"RESUMO DO THREAT MODEL:\n"
            f"Total de componentes: {summary.get('total_components', 0)}\n"
            f"Total de ameaças: {summary.get('total_threats', 0)}\n"
            f"Críticas: {summary.get('critical_threats', 0)}, "
            f"Altas: {summary.get('high_threats', 0)}, "
            f"Médias: {summary.get('medium_threats', 0)}, "
            f"Baixas: {summary.get('low_threats', 0)}\n"
            f"Fluxos de dados analisados: {len(data_flows)}\n\n"
            f"COMPONENTES:\n" + "\n".join(comp_summary) + "\n"
        )
        if flow_summary:
            prompt += f"\nFLUXOS DE DADOS:\n" + "\n".join(flow_summary) + "\n"

        prompt += (
            "\nProduza a análise executiva completa conforme as instruções."
        )

        # Chamada com timeout maior (análise é mais longa)
        url = f"{self.config.base_url}/api/generate"
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "system": self.ANALYSIS_SYSTEM_PROMPT,
            "stream": False,
            "options": {"temperature": 0.4, "num_predict": 2048},
        }

        for attempt in range(1, self.config.max_retries + 1):
            try:
                r = requests.post(url, json=payload, timeout=120)
                if r.status_code == 200:
                    text = r.json().get("response", "").strip()
                    if text:
                        logger.info("Análise executiva LLM gerada (%d caracteres)", len(text))
                        return text
                logger.warning("Ollama HTTP %d (tentativa %d)", r.status_code, attempt)
            except requests.exceptions.Timeout:
                logger.warning("Timeout Ollama análise executiva (tentativa %d)", attempt)
            except Exception as exc:
                logger.warning("Erro Ollama: %s (tentativa %d)", exc, attempt)
            if attempt < self.config.max_retries:
                time.sleep(2 ** attempt)

        logger.warning("Falha ao gerar análise executiva LLM.")
        return None

    # ── chamada Ollama ─────────────────────────────────────────────

    def _call_llm(self, prompt: str, system_prompt: str | None = None) -> Optional[dict]:
        url = f"{self.config.base_url}/api/generate"
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "system": system_prompt or self.SYSTEM_PROMPT,
            "stream": False,
            "options": {"temperature": self.config.temperature},
        }

        for attempt in range(1, self.config.max_retries + 1):
            try:
                r = requests.post(url, json=payload, timeout=self.config.timeout)
                if r.status_code == 200:
                    text = r.json().get("response", "")
                    return self._extract_json(text)
                logger.warning("Ollama HTTP %d (tentativa %d)", r.status_code, attempt)
            except requests.exceptions.Timeout:
                logger.warning("Timeout Ollama (tentativa %d)", attempt)
            except Exception as exc:
                logger.warning("Erro Ollama: %s (tentativa %d)", exc, attempt)

            if attempt < self.config.max_retries:
                time.sleep(2 ** attempt)

        return None

    # ── helpers ────────────────────────────────────────────────────

    @staticmethod
    def _extract_json(text: str) -> Optional[dict]:
        """Tenta extrair o primeiro objeto JSON de uma resposta textual."""
        # Tenta parse direto
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Tenta encontrar bloco {} na resposta
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                pass
        return None

    @staticmethod
    def _no_change(current_type: str) -> ReviewResult:
        return ReviewResult(current_type, current_type, 0.0, "LLM indisponível", False)
