from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
import uuid
from datetime import datetime

# --- Modelos de Estructura BoQ ---

class BoQItem(BaseModel):
    item_number: str = Field(description="Código del ítem, ej: 1.1.2")
    description: str
    unit: str = Field(description="Unidad de medida: m2, kg, ud...")
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    total_price: Optional[float] = None
    notes: Optional[str] = Field(default="", description="Explicaciones y notas adicionales")
    characteristics: List[str] = Field(default_factory=list, description="Caracteristicas adicionales")
    # Contexto para embeddings (no se exporta al JSON final si se excluye)
    context_embedding: Optional[List[float]] = Field(default=None, exclude=True)

class BoQSubchapter(BaseModel):
    subchapter_number: str
    description: str
    items: List[BoQItem] = Field(default_factory=list)

class BoQChapter(BaseModel):
    chapter_number: str
    description: str
    subchapters: List[BoQSubchapter] = Field(default_factory=list, alias="content")

class BoQ(BaseModel):
    project_name: str = "Proyecto Detectado"
    chapters: List[BoQChapter] = Field(default_factory=list, alias="content")

# --- Modelos de Feedback Avanzado (NUEVO) ---

class NeighborContext(BaseModel):
    id: str
    description: str
    unit: str

class MatchResolution(str, Enum):
    CORRECT = "correct"
    INCORRECT = "incorrect"
    PARTIAL = "partial"
    UNCERTAIN = "uncertain"
    AMBIGUOUS = "ambiguous"
    CONTEXT_MISSING = "context_missing"
    COMPLEX_CASE = "complex_case"
    PENDING = "pending"
    VALIDATE = "validate"  # Humano confirma una sugerencia
    IGNORE = "ignore"      # Humano descarta el feedback

class FeedbackAnalysis(BaseModel):
    intent: MatchResolution
    suggested_v3_ids: List[str] = Field(default_factory=list)
    reasoning: str
    is_global_rule: bool = False
    global_rule_description: Optional[str] = None

class GlobalFeedbackRule(BaseModel):
    id: str = Field(default_factory=lambda: f"rule_{uuid.uuid4().hex[:8]}")
    rule_description: str = Field(description="Descripción de la regla aprendida")
    applicable_context_keywords: List[str] = Field(default_factory=list, description="Palabras clave donde aplica")
    timestamp: datetime = Field(default_factory=datetime.now)

class FeedbackCase(BaseModel):
    id: str
    v2_source_id: Optional[str] = None
    v2_source_text: str = Field(description="Texto completo usado para el embedding origen")
    v2_embedding: List[float]
    correct_v3_id: str
    correct_v3_description: str
    user_comment: str = ""
    resolution_type: MatchResolution = MatchResolution.CORRECT
    timestamp: datetime = Field(default_factory=datetime.now)

class FeedbackDatabase(BaseModel):
    cases: List[FeedbackCase] = Field(default_factory=list)
    global_rules: List[GlobalFeedbackRule] = Field(default_factory=list)

# --- Modelos de Mapeo y Resultado ---

class MatchSuggestion(BaseModel):
    v3_item_id: str
    v3_description: str
    v3_full_item: Optional[BoQItem] = None
    v3_chapter: Optional[str] = ""
    v3_subchapter: Optional[str] = ""
    score: float
    score_components: Optional[dict] = None  # Desglose del score multi-señal
    reasoning: str
    source: str = "LLM" # LLM, Historical, Rule
    # Contexto Espacial (Vecinos)
    prev_item: Optional[NeighborContext] = None
    next_item: Optional[NeighborContext] = None
    # Chain-of-Thought
    thought_trace: Optional[str] = None

class MappingDestination(BaseModel):
    v3_id: str
    assigned_absolute_quantity: Optional[float] = None

class ItemMapping(BaseModel):
    v2_item_id: str
    v2_description: str
    v2_full_item: Optional[BoQItem] = None  # Detalle completo del ítem V2 original
    best_match_destinations: List[MappingDestination] = Field(default_factory=list)
    historical_match_used: bool = False
    global_rule_used: bool = False
    v2_chapter: Optional[str] = ""
    v2_subchapter: Optional[str] = ""
    top_5_suggestions: List[MatchSuggestion] = Field(default_factory=list)
    # Chain-of-Thought
    thought_trace: Optional[str] = None

class MappingReport(BaseModel):
    project_title: str
    mappings: List[ItemMapping]


# --- Feedback Models ---
class MappingCorrection(BaseModel):
    """User feedback for a single V2 -> V3 mapping"""
    v2_item_id: str
    selected_destinations: List[MappingDestination] = Field(default_factory=list)
    status: str  # 'confirmed', 'rejected', 'custom', 'pending'
    comment: Optional[str] = None


class FeedbackSubmission(BaseModel):
    """Complete feedback submission for a job"""
    job_id: str
    corrections: List[MappingCorrection]
    submitted_at: Optional[str] = None

class ExcelFeedbackRow(BaseModel):
    v2_item_id: str
    v2_description: str
    ai_suggested_v3_id: Optional[str] = None
    correct_v3_id: Optional[str] = None
    correct_v3_description: Optional[str] = None
    reviewer_notes: Optional[str] = None
    status: Optional[str] = "pending"
    resolution_type: Optional[str] = "pending"
