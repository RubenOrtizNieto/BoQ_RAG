# Análisis Completo del Sistema BoQ - Mejoras para Producción

## Documento 3: Sistema RAG de Feedback y Aprendizaje Continuo

### Estado Actual

El sistema implementa un loop de aprendizaje mediante:
1. Almacenamiento de correcciones humanas en `FeedbackDatabase`
2. Búsqueda de casos similares vía embeddings
3. Inyección de precedentes históricos en candidatos
4. Aplicación de reglas globales en prompt del LLM

---

## 3.1 Almacenamiento de Feedback

### ✅ Fortalezas

- **Estructurado**: Usa Pydantic para validación
- **Embedding de Feedback**: Cada caso se vectoriza para búsqueda
- **Reglas Globales**: Permite aprendizaje a nivel de patrones

### ❌ Problemas Identificados

#### P1.1: Base de Datos JSON (No Escalable)

```python
# feedback_service.py línea 8
FEEDBACK_DB_PATH = \"boq_extractor_embeddings/outputs/feedback_memory.json\"
```

**Problema**: 
- JSON no es queryable eficientemente
- Con 10,000 casos de feedback, cargar todo el archivo en memoria es prohibitivo
- Sin índices, búsquedas son O(n)
- Sin transacciones, riesgo de corrupción con accesos concurrentes

**Impacto en Producción**: 🔴 **CRÍTICO**  
- No escala más allá de ~1000 casos
- Memoria O(n) crece linealmente
- Lentitud en búsquedas

#### P1.2: Sin Metadata Rica en Feedback

```python
# models/boq_models.py - FeedbackCase
class FeedbackCase(BaseModel):
    id: str
    v2_source_text: str
    v2_embedding: List[float]
    correct_v3_id: str
    correct_v3_description: str
    user_comment: str
    resolution_type: MatchResolution
```

**Falta**:
- **Timestamp**: ¿Cuándo se generó?
- **User ID**: ¿Quién lo validó?
- **Project ID**: ¿De qué proyecto viene?
- **Technology**: ¿PV/BESS/Wind?
- **Confidence**: ¿Qué tan seguro estaba el usuario?
- **Context**: Vecinos del ítem V2

**Impacto**: 🟡 **ALTO**  
- No se puede analizar evolución temporal
- No se puede filtrar por proyecto/expertise
- Pérdida de contexto valioso

#### P1.3: Umbral de Similitud Hardcoded

```python
# boq_pipeline.py línea 146
precedents = feedback_manager.find_similar_cases(
    v2_item['text_for_embedding'], 
    threshold=0.82,  # HARDCODED
    top_k=3
)
```

**Problema**: 
- 0.82 puede ser muy alto (pierde casos válidos)
- O muy bajo (trae ruido)
- No se adapta por contexto

#### P1.4: Sin Tracking de Confianza de Precedentes

Cuando se encuentra un precedente, se asigna score=0.99 arbitrario:

```python
# boq_pipeline.py línea 171
\"score\": 0.99,  # Score artificialmente alto por precedente
```

**Problema**: ¿Qué pasa si el precedente tenía baja confianza original? Estamos dándole máximo score sin validar.

### 🎯 Mejoras Propuestas

#### M1.1: Migrar a SQLite/PostgreSQL

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```python
import sqlite3
from typing import List, Optional

class FeedbackDatabaseSQL:
    def __init__(self, db_path=\"feedback.db\"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._create_tables()
        self._create_indexes()
    
    def _create_tables(self):
        self.conn.execute(\"\"\"
        CREATE TABLE IF NOT EXISTS feedback_cases (
            id TEXT PRIMARY KEY,
            v2_source_text TEXT NOT NULL,
            v2_embedding BLOB,  -- Embedding serializado
            correct_v3_id TEXT NOT NULL,
            correct_v3_description TEXT,
            user_comment TEXT,
            resolution_type TEXT,
            
            -- NUEVO: Metadata rica
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            user_id TEXT,
            project_id TEXT,
            technology TEXT,  -- PV/BESS/Wind
            confidence_score REAL,  -- 0.0 a 1.0
            v2_prev_item_id TEXT,
            v2_next_item_id TEXT,
            
            -- Índices para analytics
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        \"\"\")
        
        self.conn.execute(\"\"\"
        CREATE TABLE IF NOT EXISTS global_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_description TEXT NOT NULL,
            applicable_context_keywords TEXT,  -- JSON array
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            created_by TEXT,
            usage_count INTEGER DEFAULT 0,
            last_used_at DATETIME
        )
        \"\"\")
        
        self.conn.commit()
    
    def _create_indexes(self):
        \"\"\"Índices para búsquedas eficientes.\"\"\"
        self.conn.execute(\"CREATE INDEX IF NOT EXISTS idx_technology ON feedback_cases(technology)\"  )
        self.conn.execute(\"CREATE INDEX IF NOT EXISTS idx_project ON feedback_cases(project_id)\")
        self.conn.execute(\"CREATE INDEX IF NOT EXISTS idx_timestamp ON feedback_cases(timestamp DESC)\")
        self.conn.commit()
    
    def add_feedback(self, case: FeedbackCase, metadata: dict = {}):
        \"\"\"Inserta feedback con metadata enriquecida.\"\"\"
        # Serializar embedding
        import pickle
        embedding_blob = pickle.dumps(case.v2_embedding)
        
        self.conn.execute(\"\"\"
        INSERT INTO feedback_cases 
        (id, v2_source_text, v2_embedding, correct_v3_id, correct_v3_description,
         user_comment, resolution_type, user_id, project_id, technology, confidence_score)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        \"\"\", (
            case.id, case.v2_source_text, embedding_blob, case.correct_v3_id,
            case.correct_v3_description, case.user_comment, case.resolution_type.value,
            metadata.get('user_id'), metadata.get('project_id'), metadata.get('technology'),
            metadata.get('confidence_score', 0.8)
        ))
        self.conn.commit()
    
    def find_similar_cases(
        self,
        query_embedding: List[float],
        threshold: float = 0.82,
        top_k: int = 3,
        technology_filter: str = None
    ) -> List[FeedbackCase]:
        \"\"\"Búsqueda con filtros.\"\"\"
        query = \"SELECT * FROM feedback_cases\"
        params = []
        
        if technology_filter:
            query += \" WHERE technology = ?\"
            params.append(technology_filter)
        
        cursor = self.conn.execute(query, params)
        
        # Deserializar y calcular similitud
        import pickle
        scored_cases = []
        query_vec = np.array(query_embedding)
        
        for row in cursor:
            case_embedding = pickle.loads(row[2])  # v2_embedding blob
            case_vec = np.array(case_embedding)
            
            score = np.dot(query_vec, case_vec) / (
                np.linalg.norm(query_vec) * np.linalg.norm(case_vec)
            )
            
            if score >= threshold:
                # Reconstruir FeedbackCase
                case = FeedbackCase(
                    id=row[0],
                    v2_source_text=row[1],
                    v2_embedding=case_embedding,
                    correct_v3_id=row[3],
                    correct_v3_description=row[4],
                    user_comment=row[5],
                    resolution_type=MatchResolution(row[6])
                )
                scored_cases.append((score, case))
        
        # Ordenar y retornar top-K
        scored_cases.sort(key=lambda x: x[0], reverse=True)
        return [case for _, case in scored_cases[:top_k]]
```

**Beneficios**:
- ✅ Escalable a millions de casos
- ✅ Filtros eficientes (technology, project, date range)
- ✅ Queries complejas (analytics)
- ✅ Transacciones ACID

**Esfuerzo**: 8 horas  
**ROI**: 🔥 **Enorme** - Esencial para producción

**Mejora Adicional**: Para búsquedas vectoriales ultrarrápidas, integrar con pgvector (PostgreSQL extension):

```sql
CREATE EXTENSION vector;
CREATE TABLE feedback_cases (
    id TEXT PRIMARY KEY,
    v2_embedding vector(1536),  -- Tipo específico para embeddings
    ...
);
CREATE INDEX ON feedback_cases USING ivfflat (v2_embedding vector_cosine_ops);
```

---

#### M1.2: Metadata Rica y Contextual

**Nivel de Prioridad**: 🟡 **ALTO**

**Implementar en FeedbackCase**:

```python
class FeedbackCaseEnriched(FeedbackCase):
    # Metadata temporal
    timestamp: datetime
    expiration_date: Optional[datetime] = None  # Para feedback temporal
    
    # Metadata de usuario
    user_id: str
    user_expertise_level: int  # 1-5, para ponderar confianza
    
    # Metadata de proyecto
    project_id: str
    technology: str  # PV/BESS/Wind
    
    # Metadata de confianza
    confidence_score: float  # 0.0-1.0, qué tan seguro estaba el usuario
    validation_count: int = 1  # Número de veces que se ha validado este mapeo
    
    # Metadata de contexto espacial
    v2_prev_item_id: Optional[str] = None
    v2_next_item_id: Optional[str] = None
    v2_chapter: str
    v2_subchapter: str
    
    # Metadata de resultado
    was_used_successfully: bool = False  # ¿Este precedente ayudó en futuros mapeos?
    success_rate: float = 0.0  # % de veces que el usuario aceptó este precedente
```

**Uso**:

```python
# Al buscar precedentes, ponderar por metadata
def find_weighted_precedents(query, tech, user_confidence_min=0.7):
    precedents = db.find_similar_cases(
        query_embedding,
        technology_filter=tech,
        threshold=0.80
    )
    
    # Filtrar por confianza mínima
    precedents = [p for p in precedents if p.confidence_score >= user_confidence_min]
    
    # Ordenar por: similarity × confidence × success_rate
    precedents.sort(
        key=lambda p: p.similarity * p.confidence_score * p.success_rate,
        reverse=True
    )
    
    return precedents[:3]
```

**Beneficios**:
- ✅ Precedentes más confiables
- ✅ Filtros por expertise domain
- ✅ Deprecación automática de feedback antiguo

**Esfuerzo**: 6 horas  
**ROI**: Alto

---

#### M1.3: Umbral Adaptativo por Contexto

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
def calculate_adaptive_threshold(
    technology: str,
    chapter: str,
    available_precedents_count: int
) -> float:
    \"\"\"
    Calcula umbral dinámico based on:
    - Cantidad de feedback histórico disponible
    - Complejidad del capítulo
    - Tecnología
    \"\"\"
    base_threshold = 0.82
    
    # Si hay mucho feedback histórico, ser más estricto
    if available_precedents_count > 100:
        base_threshold += 0.03
    elif available_precedents_count < 10:
        base_threshold -= 0.05  # Ser más permisivo si hay poco feedback
    
    # Capítulos complejos (ej: "Works" vs "Materials"): ser más flexible
    complex_chapters = [\"Civil Works\", \"Electrical Installation\"]
    if chapter in complex_chapters:
        base_threshold -= 0.02
    
    return max(0.75, min(0.90, base_threshold))
```

**Esfuerzo**: 3 horas  
**ROI**: Medio

---

## 3.2 Aplicación de Precedentes

### ❌ Problemas Identificados

#### P2.1: Inyección de Precedentes Sobrescribe Score

Actual:

```python
# boq_pipeline.py línea 171
\"score\": 0.99,  # Artificial
```

**Problema**: Si el precedente es débil (similarity=0.83), no deberíamos darle 0.99.

#### P2.2: No se Valida si el Precedente Sigue Siendo Relevante

Si el V3 template ha cambiado, un precedente antiguo puede estar obsoleto.

**Ejemplo**:
- Precedente de hace 6 meses: "Cable XYZ" → V3 ID "CAB.001"
- Nuevo V3: ID "CAB.001" ya no existe, fue renumerado a "E.CAB.001"

**Resultado**: Error sin notificación.

### 🎯 Mejoras Propuestas

#### M2.1: Score Ponderado de Precedentes

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def inject_historical_candidates_smart(
    candidates: List[Dict],
    precedents: List[FeedbackCaseEnriched],
    v3_lookup: Dict
):
    \"\"\"Inyecta precedentes con score realista.\"\"\"
    for prec in reversed(precedents):
        if prec.correct_v3_id not in v3_lookup:
            # V3 ID ya no existe en template actual
            print(f\"⚠️ Precedente obsoleto: {prec.correct_v3_id}\")
            continue
        
        # Calcular score ponderado
        similarity_score = prec.similarity  # Del find_similar_cases
        confidence_weight = prec.confidence_score
        success_weight = prec.success_rate
        
        # Score final = combinación de factores
        final_score = (
            similarity_score * 0.5 +  # 50% similitud
            confidence_weight * 0.3 +  # 30% confianza del humano
            success_weight * 0.2       # 20% éxito histórico
        )
        
        # Solo inyectar si score > threshold
        if final_score < 0.85:
            continue
        
        target_v3 = v3_lookup[prec.correct_v3_id]
        candidates.insert(0, {
            \"id\": target_v3['id'],
            \"desc\": target_v3['item_obj'].description,
            \"unit\": target_v3['item_obj'].unit,
            \"item_obj\": target_v3['item_obj'],
            \"score\": final_score,  # Realista, no artificial
            \"source\": \"History\",
            \"precedent_metadata\": {
                \"user_id\": prec.user_id,
                \"confidence\": prec.confidence_score,
                \"timestamp\": prec.timestamp
            }
        })
```

**Beneficios**:
- ✅ Scores honestos
- ✅ Precedentes débiles no dominen
- ✅ Detección de obsolescencia

**Esfuerzo**: 4 horas  
**ROI**: Alto

---

## 3.3 Reglas Globales

### ✅ Fortalezas

- Permiten patrones reutilizables
- Se inyectan en prompt del LLM

### ❌ Problemas Identificados

#### P3.1: Sin Tracking de Uso

No sabemos:
- ¿Cuántas veces se usó una regla?
- ¿Fue útil?
- ¿Debe actualizarse o eliminarse?

#### P3.2: Sin Priorización

Todas las reglas se pasan al LLM. Con 50+ reglas, el prompt se satura.

#### P3.3: Sin Validación de Aplicabilidad

El LLM debe decidir si una regla aplica. Esto es ineficiente y propenso a errores.

### 🎯 Mejoras Propuestas

#### M3.1: Rule Usage Analytics

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
class GlobalFeedbackRuleEnriched(BaseModel):
    id: int
    rule_description: str
    applicable_context_keywords: List[str]
    
    # Analytics
    created_at: datetime
    created_by: str
    usage_count: int = 0
    success_count: int = 0  # Veces que el usuario aceptó el resultado
    last_used_at: Optional[datetime] = None
    
    @property
    def success_rate(self) -> float:
        return self.success_count / max(self.usage_count, 1)

def apply_global_rules_smart(
    v2_text: str,
    all_rules: List[GlobalFeedbackRuleEnriched]
) -> List[str]:
    \"\"\"Filtra y prioriza reglas aplicables.\"\"\"
    applicable = []
    
    for rule in all_rules:
        # Filtro por keywords
        if any(kw.lower() in v2_text.lower() for kw in rule.applicable_context_keywords):
            applicable.append(rule)
    
    # Ordenar por success_rate descendente
    applicable.sort(key=lambda r: r.success_rate, reverse=True)
    
    # Retornar top 10 reglas más exitosas
    return [r.rule_description for r in applicable[:10]]
```

**Esfuerzo**: 4 horas  
**ROI**: Medio-Alto

---

## 3.4 Loop de Retroalimentación

### ❌ Problema Actual

El feedback se almacena pero no hay validación de que realmente mejore el sistema.

**Falta**:
- A/B testing de mapeos con vs sin precedentes
- Detección de casos donde el precedente empeoró el resultado
- Purga automática de feedback de baja calidad

### 🎯 Mejora Propuesta

#### M4.1: Feedback Quality Score & Pruning

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
class FeedbackQualityMonitor:
    def track_precedent_usage(
        self,
        precedent_id: str,
        was_accepted_by_user: bool
    ):
        \"\"\"Actualiza métricas de éxito de un precedente.\"\"\"
        db.execute(\"\"\"
        UPDATE feedback_cases 
        SET 
            usage_count = usage_count + 1,
            success_count = success_count + ?,
            last_used_at = CURRENT_TIMESTAMP
        WHERE id = ?
        \"\"\", (1 if was_accepted_by_user else 0, precedent_id))
    
    def prune_low_quality_feedback(self, min_usage=5, min_success_rate=0.3):
        \"\"\"Elimina feedback que ha demostrado ser inútil.\"\"\"
        db.execute(\"\"\"
        DELETE FROM feedback_cases
        WHERE usage_count >= ? AND (success_count * 1.0 / usage_count) < ?
        \"\"\", (min_usage, min_success_rate))
        
        print(f\"Eliminados {db.rowcount} casos de baja calidad\")
```

**Esfuerzo**: 5 horas  
**ROI**: Medio - Mantiene DB limpia

---

## Resumen de Mejoras - Documento 3

| ID | Mejora | Prioridad | Esfuerzo | ROI | Impact |
|----|--------|-----------|----------|-----|--------|
| M1.1 | SQLite/PostgreSQL DB | 🔴 Crítico | 8h | Enorme | Escalabilidad real |
| M1.2 | Metadata Rica | 🟡 Alto | 6h | Alto | Mejor filtrado |
| M1.3 | Umbral Adaptativo | 🟢 Medio | 3h | Medio | Más preciso |
| M2.1 | Score Ponderado Precedentes | 🟡 Alto | 4h | Alto | Scores honestos |
| M3.1 | Rule Usage Analytics | 🟢 Medio | 4h | Medio-Alto | Reglas óptimas |
| M4.1 | Quality Monitoring & Pruning | 🟢 Medio | 5h | Medio | DB saludable |

**Total Esfuerzo**: ~30 horas  
**Impacto Estimado**: Sistema de aprendizaje escalable y auto-mejorable

---

*Continúa en Documento 4: Refinamiento LLM y Generación de Sugerencias*
