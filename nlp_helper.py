"""
NLP Helper — Classificação semântica de componentes
=====================================================

Usa *sentence-transformers* para comparar nomes de componentes
com embeddings das categorias válidas.  Módulo opcional —
importar somente quando desejado.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from config import COMPONENT_CLASSES, COMPONENT_DATABASE, get_logger

logger = get_logger(__name__)


class NLPHelper:
    """Classifica componentes por similaridade semântica (sentence-transformers)."""

    DEFAULT_MODEL = "all-MiniLM-L6-v2"

    def __init__(self, model_name: str | None = None, threshold: float = 0.45) -> None:
        self.threshold = threshold
        self._model = None
        self._category_embeddings = None
        self._model_name = model_name or self.DEFAULT_MODEL

    # ── lazy loading ───────────────────────────────────────────────

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self._model_name)
            self._category_embeddings = self._build_embeddings()
            logger.info("NLPHelper carregado (modelo=%s)", self._model_name)
            return True
        except ImportError:
            logger.warning("sentence-transformers não instalado — NLPHelper desabilitado.")
            return False
        except Exception as exc:
            logger.warning("Erro ao carregar NLPHelper: %s", exc)
            return False

    def _build_embeddings(self) -> Dict:
        """Cria embeddings para cada categoria usando descritores expandidos."""
        import numpy as np

        descriptors: Dict[str, List[str]] = {}
        for cls in COMPONENT_CLASSES:
            keywords = [cls, cls.replace("_", " ")]
            info = COMPONENT_DATABASE.get(cls, {})
            keywords.extend(info.get("keywords", []))
            descriptors[cls] = keywords

        embeddings: Dict = {}
        for cls, kws in descriptors.items():
            embs = self._model.encode(kws)
            embeddings[cls] = np.mean(embs, axis=0)
        return embeddings

    # ── classificação ──────────────────────────────────────────────

    def classify(self, text: str) -> Optional[Tuple[str, float]]:
        """Retorna (categoria, score) ou None se abaixo do threshold."""
        if not self._ensure_loaded():
            return None
        import numpy as np

        emb = self._model.encode([text])[0]
        best_cls, best_score = None, -1.0
        for cls, cls_emb in self._category_embeddings.items():
            score = float(np.dot(emb, cls_emb) / (np.linalg.norm(emb) * np.linalg.norm(cls_emb) + 1e-9))
            if score > best_score:
                best_score = score
                best_cls = cls

        if best_score >= self.threshold:
            return best_cls, best_score
        return None

    def classify_batch(self, texts: List[str]) -> List[Optional[Tuple[str, float]]]:
        return [self.classify(t) for t in texts]
