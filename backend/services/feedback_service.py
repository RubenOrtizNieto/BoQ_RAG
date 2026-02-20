import os
import json
import numpy as np
from typing import Optional, List
from models.boq_models import FeedbackDatabase, FeedbackCase, GlobalFeedbackRule, MatchResolution
from services.vector_engine import get_embedding

FEEDBACK_DB_PATH = "boq_extractor_embeddings/outputs/feedback_memory.json"

class FeedbackManager:
    def __init__(self):
        self.db = self._load_db()

    def _load_db(self) -> FeedbackDatabase:
        if os.path.exists(FEEDBACK_DB_PATH):
            try:
                with open(FEEDBACK_DB_PATH, "r", encoding="utf-8") as f:
                    return FeedbackDatabase.model_validate_json(f.read())
            except:
                return FeedbackDatabase()
        return FeedbackDatabase()

    def save_db(self):
        os.makedirs(os.path.dirname(FEEDBACK_DB_PATH), exist_ok=True)
        with open(FEEDBACK_DB_PATH, "w", encoding="utf-8") as f:
            f.write(self.db.model_dump_json(indent=2))

    def add_feedback(
        self, 
        v2_text: str, 
        v3_id: str, 
        v3_desc: str, 
        comment: str,
        resolution: str = "correct"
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
            v2_source_text=v2_text,
            v2_embedding=embedding,
            correct_v3_id=v3_id,
            correct_v3_description=v3_desc,
            user_comment=comment,
            resolution_type=res_enum
        )
        self.db.cases.append(new_case)
        self.save_db()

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

    def find_similar_cases(self, v2_text: str, threshold: float = 0.82, top_k: int = 3) -> List[FeedbackCase]:
        """
        Busca casos similares en el feedback histórico.
        Retorna los top_k casos que superen el umbral de similitud.
        """
        if not self.db.cases:
            return []
            
        current_vec = np.array(get_embedding(v2_text))
        scored_cases = []

        for case in self.db.cases:
            case_vec = np.array(case.v2_embedding)
            denom = (np.linalg.norm(current_vec) * np.linalg.norm(case_vec))
            score = np.dot(current_vec, case_vec) / denom if denom > 0 else 0
            
            if score >= threshold:
                scored_cases.append((score, case))

        # Ordenar por score descendente
        scored_cases.sort(key=lambda x: x[0], reverse=True)
        
        # Retornar solo los objetos FeedbackCase top_k
        return [case for score, case in scored_cases[:top_k]]
