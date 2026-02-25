import os
import json
import numpy as np
import threading
from typing import Optional, List
from models.boq_models import FeedbackDatabase, FeedbackCase, GlobalFeedbackRule, MatchResolution
from services.vector_engine import get_embedding, tokenize_for_bm25
from rank_bm25 import BM25Plus

FEEDBACK_DB_PATH = "boq_extractor_embeddings/outputs/feedback_memory.json"

class FeedbackManager:
    _instance = None
    _init_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._init_lock:
            if cls._instance is None:
                cls._instance = super(FeedbackManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self):
        with self.__class__._init_lock:
            if getattr(self, '_initialized', False):
                return
            self._lock = threading.Lock()
            self._pending_updates = 0
            self.db = self._load_db()
            self._init_bm25_corpus()
            self._initialized = True

    def _init_bm25_corpus(self):
        if self.db.cases:
            tokenized = [tokenize_for_bm25(c.v2_source_text) for c in self.db.cases]
            self.bm25_corpus = BM25Plus(tokenized)
        else:
            self.bm25_corpus = None

    def _load_db(self) -> FeedbackDatabase:
        if os.path.exists(FEEDBACK_DB_PATH):
            try:
                with open(FEEDBACK_DB_PATH, "r", encoding="utf-8") as f:
                    return FeedbackDatabase.model_validate_json(f.read())
            except:
                return FeedbackDatabase()
        return FeedbackDatabase()

    def save_db(self):
        with self._lock:
            os.makedirs(os.path.dirname(FEEDBACK_DB_PATH), exist_ok=True)
            with open(FEEDBACK_DB_PATH, "w", encoding="utf-8") as f:
                f.write(self.db.model_dump_json(indent=2))

    def add_feedback(
        self, 
        v2_text: str, 
        v3_id: str, 
        v3_desc: str, 
        comment: str,
        resolution: str = "correct",
        v2_id: Optional[str] = None
    ):
        """Registra una corrección humana detallada."""
        # Validar tipo de resolución
        try:
            res_enum = MatchResolution(resolution)
        except:
            res_enum = MatchResolution.CORRECT

        embedding = get_embedding(v2_text)
        new_case = FeedbackCase(
            id=f"fb_{len(self.db.cases)}",
            v2_source_id=v2_id,
            v2_source_text=v2_text,
            v2_embedding=embedding,
            correct_v3_id=v3_id,
            correct_v3_description=v3_desc,
            user_comment=comment,
            resolution_type=res_enum
        )
        self.db.cases.append(new_case)
        self.save_db()
        
        # OFFLOAD COMPUTACIONAL: No reventar el Event Loop de FastAPI por cada click.
        # Esperamos a que haya 10 updates encolados, o bien que se reinicie el worker.
        self._pending_updates += 1
        if self._pending_updates >= 10:
            self._init_bm25_corpus()
            self._pending_updates = 0

    def add_global_rule(self, description: str, context_keywords: List[str] = []):
        """Agrega una regla global aprendida."""
        rule = GlobalFeedbackRule(
            rule_description=description,
            applicable_context_keywords=context_keywords
        )
        self.db.global_rules.append(rule)
        self.save_db()

    def get_applicable_rules(self, context_text: str = "") -> List[str]:
        """Retorna descripciones de reglas globales aplicables."""
        # Por ahora retornamos todas para asegurar que el LLM las vea.
        # En el futuro se podría filtrar por keywords si son muchas.
        return [r.rule_description for r in self.db.global_rules]

    def find_similar_cases(self, v2_text: str, threshold: float = 0.40, top_k: int = 3) -> List[FeedbackCase]:
        """
        Busca casos similares en el feedback histórico.
        Retorna los top_k casos que superen el umbral de similitud.
        """
        if not self.db.cases:
            return []
            
        current_vec = np.array(get_embedding(v2_text))
        scored_cases = []
        
        # Calcular BM25 scores normalizados evitando Inflación de Ruido
        bm25_scores = None
        if self.bm25_corpus:
            tokenized_query = tokenize_for_bm25(v2_text)
            raw_scores = self.bm25_corpus.get_scores(tokenized_query)
            max_score = np.max(raw_scores)
            denominator = max(max_score, 10.0)
            bm25_scores = np.maximum(0, raw_scores) / denominator
                
        bm25_weight = 0.3

        for idx, case in enumerate(self.db.cases):
            case_vec = np.array(case.v2_embedding)
            denom = (np.linalg.norm(current_vec) * np.linalg.norm(case_vec))
            dense_score = np.dot(current_vec, case_vec) / denom if denom > 0 else 0
            
            norm_bm25 = bm25_scores[idx] if bm25_scores is not None and idx < len(bm25_scores) else 0.0
            hybrid_score = (dense_score * (1.0 - bm25_weight)) + (norm_bm25 * bm25_weight)
            
            if hybrid_score >= threshold:
                scored_cases.append((hybrid_score, case))

        # Ordenar por score descendente
        scored_cases.sort(key=lambda x: x[0], reverse=True)
        
        # Retornar solo los objetos FeedbackCase top_k
        return [case for score, case in scored_cases[:top_k]]
