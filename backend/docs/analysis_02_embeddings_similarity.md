# Análisisis Completo del Sistema BoQ - Mejoras para Producción

## Documento 2: Embeddings y Búsqueda de Similitudes

### Estado Actual

El sistema usa embeddings de Azure OpenAI para encontrar ítems V3 similares a ítems V2 mediante cosine similarity.

**Pipeline Actual:**
1. Generar embeddings para todos los V3 items
2. Para cada V2 item, buscar top-5 V3 similares
3. Aplicar bonus jerárquico (mismo capítulo)
4. Incluir contexto espacial (vecinos)

---

## 2.1 Generación de Embeddings

### ✅ Fortalezas

- **Enriquecimiento de Contexto**: Incluye Capítulo, Subcapítulo, Descripción, Unidad, Notas y Características
- **Manejo de Errores**: Retorna vector cero en caso de fallo

### ❌ Problemas Identificados

#### P1.1: Embeddings Secuenciales (Muy Lento)

```python
# boq_pipeline.py línea 129-132
for idx, item in enumerate(v3_flat):
    item['embedding'] = get_embedding(item['text_for_embedding'])
    if (idx + 1) % 10 == 0:
        print(f\"   Progreso: {idx + 1}/{len(v3_flat)}\")
```

**Problema**: Con 1000 ítems V3:
- 1000 llamadas secuenciales a API
- ~0.5s por llamada = **500 segundos (~8 minutos)**
- Bloquea todo el pipeline

**Impacto en Producción**: 🔴 **CRÍTICO**  
- Usuario espera 8-10 minutos solo en embeddings
- No escalable para BoQs grandes

#### P1.2: Sin Caché de Embeddings

Si el usuario carga el mismo V3 template múltiples veces, se regeneran TODOS los embeddings.

**Impacto**: 🟡 **ALTO**  
- Desperdicio de tiempo y dinero (API costs)
- Experiencia pobre del usuario

#### P1.3: Texto de Embedding No Optimizado

```python
# boq_utils.py línea 39-45
context_text = (
    f\"Capítulo: {chap.description} | \"
   f\"Subcapítulo: {sub.description} | \"
    f\"Ítem: {item.description} | \"
    f\"Unidad: {item.unit}\"
    f\"{notes_text}{chars_text}\"
)
```

**Problema**: El modelo de embeddings tiene límite de tokens (~8191 tokens). Si las notas o características son muy largas, se truncan automáticamente, perdiendo información crítica.

### 🎯 Mejoras Propuestas

#### M1.1: Paralelización de Embeddings con Batching

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

async def get_embedding_batch(texts: List[str]) -> List[List[float]]:
    \"\"\"
    Genera embeddings en paralelo usando async.
    \"\"\"
    async def get_one(text):
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, get_embedding, text)
    
    tasks = [get_one(text) for text in texts]
    return await asyncio.gather(*tasks)

def generate_embeddings_parallel(v3_flat: List[Dict], batch_size: int = 20):
    \"\"\"
    Genera embeddings en batches paralelos.
    Azure OpenAI permite hasta 16 RPM (requests per minute) en tier free.
    Con tier paid, hasta 3,500 RPM.
    \"\"\"
    texts = [item['text_for_embedding'] for item in v3_flat]
    
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        embeddings = asyncio.run(get_embedding_batch(batch))
        all_embeddings.extend(embeddings)
        
        # Rate limiting suave
        time.sleep(0.5)  # Evitar límites de API
        
        print(f\"   Progreso: {min(i+batch_size, len(texts))}/{len(texts)}\")
    
    for item, embedding in zip(v3_flat, all_embeddings):
        item['embedding'] = embedding
```

**Beneficios**:
- ✅ 1000 ítems: **de 500s a ~30s** (16x más rápido)
- ✅ Mejor experiencia de usuario
- ✅ Escalable a BoQs reales (5000+ ítems)

**Esfuerzo**: 4 horas  
**ROI**: 🔥 **Enorme**

**Implementación Alternativa**: Usar OpenAI Batch API (aún más eficiente):

```python
# Enviar batch completo en 1 request
response = client.embeddings.create(
    model=AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
    input=[item['text_for_embedding'] for item in v3_flat]  # Lista completa
)

# Asignar embeddings
for item, data in zip(v3_flat, response.data):
    item['embedding'] = data.embedding
```

**Beneficios adicionales**:
- ✅ 1 solo request = **<5 segundos** para 1000 ítems
- ✅ Menos probabilidad de errores de red

---

#### M1.2: Sistema de Caché Persistente

**Nivel de Prioridad**: 🟡 **ALTO**

```python
import hashlib
import json

class EmbeddingCache:
    def __init__(self, cache_dir=\"boq_extractor_embeddings/cache\"):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
    
    def get_cache_key(self, text: str) -> str:
        \"\"\"Genera hash único del text.\"\"\"
        return hashlib.md5(text.encode()).hexdigest()
    
    def get(self, text: str) -> Optional[List[float]]:
        \"\"\"Busca embedding en caché.\"\"\"
        key = self.get_cache_key(text)
        cache_file = os.path.join(self.cache_dir, f\"{key}.json\")
        
        if os.path.exists(cache_file):
            with open(cache_file, \"r\") as f:
                return json.load(f)
        return None
    
    def set(self, text: str, embedding: List[float]):
        \"\"\"Guarda embedding en caché.\"\"\"
        key = self.get_cache_key(text)
        cache_file = os.path.join(self.cache_dir, f\"{key}.json\")
        
        with open(cache_file, \"w\") as f:
            json.dump(embedding, f)
    
    def get_or_compute(self, text: str) -> List[float]:
        \"\"\"Get from cache or compute and cache.\"\"\"
        cached = self.get(text)
        if cached:
            return cached
        
        embedding = get_embedding(text)
        self.set(text, embedding)
        return embedding

# Usar en pipeline
cache = EmbeddingCache()
for item in v3_flat:
    item['embedding'] = cache.get_or_compute(item['text_for_embedding'])
```

**Beneficios**:
- ✅ Segundo procesamiento del mismo V3: **<1 segundo** (en lugar de 8 min)
- ✅ Ahorro de costos API (~$0.0001 USD por 1K tokens)
- ✅ 1000 ítems V3 = ~$1 USD ahorrado por ejecución

**Esfuerzo**: 3 horas  
**ROI**: **Muy Alto** - Amortiza en <20 usos

**Mejora Adicional**: Caché a nivel de BoQ completo:

```python
def get_boq_cache_key(boq: BoQ) -> str:
    \"\"\"
    Genera hash único de todo el BoQ (para detectar si es mismo template V3).
    \"\"\"
    boq_str = boq.model_dump_json(sort_keys=True)
    return hashlib.md5(boq_str.encode()).hexdigest()

# Si es mismo V3, cargar todos los embeddings de un archivo
```

---

#### M1.3: Compresión Inteligente de Texto para Embeddings

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
def optimize_text_for_embedding(item_dict: dict, max_tokens: int = 8000) -> str:
    \"\"\"
    Genera texto optimizado respetando límite de tokens.
    Prioriza información más relevante.
    \"\"\"
    # Prioridades:
    # 1. Descripción del ítem (esencial)
    # 2. Unidad (altamente significativa)
    # 3. Subcapítulo (contexto próximo)
    # 4. Capítulo (contexto amplio)
    # 5. Notas (importante pero puede truncarse)
    # 6. Características (puede truncarse)
    
    item = item_dict['item_obj']
    chap = item_dict['chapter_desc']
    sub = item_dict['subchapter_desc']
    
    # Construir por prioridad
    parts = [
        f\"Ítem: {item.description}\",  # CRÍTICO
        f\"Unidad: {item.unit}\",  # CRÍTICO
        f\"Subcapítulo: {sub}\",  # IMPORTANTE
        f\"Capítulo: {chap}\",  # IMPORTANTE
    ]
    
    # Estimar tokens (approx 4 chars = 1 token)
    current_tokens = sum(len(p) // 4 for p in parts)
    remaining_tokens = max_tokens - current_tokens - 100  # Buffer
    
    # Agregar notas si cabe
    if item.notes and len(item.notes) // 4 < remaining_tokens:
        parts.append(f\"Notas: {item.notes}\")
        remaining_tokens -= len(item.notes) // 4
    elif item.notes:
        # El código trun notes
        truncated_notes = item.notes[:remaining_tokens * 4]
        parts.append(f\"Notas: {truncated_notes}...\")
        remaining_tokens = 0
    
    # Agregar características si cabe
    if item.characteristics and remaining_tokens > 0:
        chars_str = \", \".join(item.characteristics)
        if len(chars_str) // 4 < remaining_tokens:
            parts.append(f\"Características: {chars_str}\")
        else:
            # Truncar características
            truncated_chars = chars_str[:remaining_tokens * 4]
            parts.append(f\"Características: {truncated_chars}...\")
    
    return \" | \".join(parts)
```

**Beneficios**:
- ✅ Sin pérdida de información crítica
- ✅ Uso óptimo del contexto
- ✅ Mejora calidad de embeddings

**Esfuerzo**: 3 horas  
**ROI**: Medio-Alto

---

## 2.2 Búsqueda de Similitud

### ✅ Fortalezas

- **Cosine Similarity**: Métrica apropiada para embeddings
- **Chapter Bonus**: +0.15 si coincide capítulo alineado
- **Contexto Espacial**: Incluye prev/next items

### ❌ Problemas Identificados

#### P2.1: Chapter Bonus Fijo e Inflexible

```python
# vector_engine.py línea 79
chapter_bonus = 0.15 if item['chapter_desc'] == mapped_chapter else 0.0
```

**Problema**:
- 0.15 es arbitrario
- Puede ser demasiado poco o demasiado según el caso
- No considera la calidad del chapter alignment

**Ejemplo**: Si el alignment tiene score 0.6 (bajo), el bonus de 0.15 es engañoso.

#### P2.2: Solo Top-5, Sin Diversidad

El sistema siempre retorna top-5 por score. Problema:
- Los 5 pueden ser muy similares entre sí (clustering)
- Usuario no ve alternativas diversas

**Ejemplo**: Los 5 top pueden ser "cables eléctricos" variados, perdiendo opción de "conductos" que también podría aplicar.

#### P2.3: Contexto Espacial No se Usa en Similarity

Los vecinos (prev/next) se extraen pero **no afectan el score**. Solo se pasan al LLM.

**Oportunidad perdida**: Si el prev/next del V2 coincide con prev/next del V3, es señal MUY fuerte de que es el match correcto.

### 🎯 Mejoras Propuestas

#### M2.1: Chapter Bonus Dinámico

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
def calculate_hierarchical_bonus(
    query_chapter: str,
    candidate_chapter: str,
    chapter_mapping: Dict,
    chapter_alignment_scores: Dict  # NUEVO: scores de alignment
) -> float:
    \"\"\"
    Bonus jerárquico proporcional a la confianza del alignment.
    \"\"\"
    mapped_chapter = chapter_mapping.get(query_chapter)
    
    if candidate_chapter != mapped_chapter:
        return 0.0
    
    # Obtener score del chapter alignment
    alignment_score = chapter_alignment_scores.get(query_chapter, 0.7)
    
    # Bonus proporcional: 0.05 a 0.20
    bonus = 0.05 + (alignment_score * 0.15)
    
    return bonus
```

**Beneficios**:
- ✅ Más justo
- ✅ Penaliza alignments débiles
- ✅ Recompensa alignments fuertes

**Esfuerzo**: 2 horas  
**ROI**: Medio

---

#### M2.2: Diversidad en Top-K (MMR - Maximal Marginal Relevance)

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def find_top_k_diverse(
    query_vec: List[float],
    candidates: List[Dict],
    k: int = 5,
    lambda_param: float = 0.7  # Balance similarity vs diversity
) -> List[Dict]:
    \"\"\"
    Selecciona top-K balanceando relevancia y diversidad.
    MMR = λ * Sim(q, d) - (1-λ) * max Sim(d, d_selected)
    \"\"\"
    selected = []
    remaining = candidates.copy()
    
    # 1. Seleccionar el más similar primero
    best = max(remaining, key=lambda x: x['score'])
    selected.append(best)
    remaining.remove(best)
    
    # 2. Seleccionar siguientes balanceando similarity y diversidad
    while len(selected) < k and remaining:
        best_mmr_score = -999
        best_candidate = None
        
        for cand in remaining:
            # Similitud con query
            sim_query = cand['score']
            
            # Máxima similitud con ya seleccionados
            max_sim_selected = max(
                cosine_similarity(cand['embedding'], s['embedding'])
                for s in selected
            )
            
            # MMR score
            mmr = lambda_param * sim_query - (1 - lambda_param) * max_sim_selected
            
            if mmr > best_mmr_score:
                best_mmr_score = mmr
                best_candidate = cand
        
        if best_candidate:
            selected.append(best_candidate)
            remaining.remove(best_candidate)
    
    return selected
```

**Beneficios**:
- ✅ Top-5 más diversos
- ✅ Usuario ve alternativas reales
- ✅ Evita redundancia

**Ejemplo**:
- Sin diversidad: "Cable 1, Cable 2, Cable 3, Cable 4, Cable 5"
- Con diversidad: "Cable 1, Conducto 1, Tubo 1, Bandeja 1, Accesorio 1"

**Esfuerzo**: 4 horas  
**ROI**: Alto

---

#### M2.3: Spatial Context Score Boost

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```python
def calculate_spatial_score_boost(
    v2_prev_text: str,
    v2_next_text: str,
    v3_prev_text: str,
    v3_next_text: str
) -> float:
    \"\"\"
    Calcula boost si los vecinos coinciden semánticamente.
    \"\"\"
    boost = 0.0
    
    # Compare prev items
    if v2_prev_text and v3_prev_text:
        prev_sim = cosine_similarity(
            get_embedding(v2_prev_text),
            get_embedding(v3_prev_text)
        )
        if prev_sim > 0.7:  # Alta similitud
            boost += 0.10
    
    # Compare next items
    if v2_next_text and v3_next_text:
        next_sim = cosine_similarity(
            get_embedding(v2_next_text),
            get_embedding(v3_next_text)
        )
        if next_sim > 0.7:
            boost += 0.10
    
    return boost  # Máximo +0.20

# Integrar en find_top_k_candidates_hierarchical
final_score = similarity + chapter_bonus + spatial_boost
```

**Beneficios**:
- ✅ **Muchísimo más preciso** - los vecinos son contexto MUY fuerte
- ✅ Reduce falsos positivos
- ✅ Aprovecha estructura secuencial del BoQ

**Ejemplo**:
- V2: "Excavación" → "Relleno" → "Comp actación"
- V3 Match: "Excavación" → "Relleno" → "Compactación"
- Spatial boost: +0.20 (ambos vecinos coinciden) = alta confianza

**Esfuerzo**: 6 horas (requiere embeddings de vecinos)  
**ROI**: 🔥 **Enorme** - Puede mejorar precisión +15-20%

---

## 2.3 Indexación Vectorial

### Estado Actual
El sistema usa búsqueda lineal (O(n)) sobre todos los embeddings V3.

### ❌ Problema

Para 1000 V2 items buscando en 5000 V3 items:
- 1000 × 5000 = 5,000,000 comparaciones
- Con numpy vectorizado: ~5 segundos
- Con bucle Python: ~50 segundos

**Escalabilidad**: Para BoQs grandes (10K+ items), esto se vuelve prohibitivo.

### 🎯 Mejora Propuesta

#### M3.1: Vector Database (ChromaDB / FAISS)

**Nivel de Prioridad**: 🟡 **ALTO** (para escalar)

```python
import chromadb

class VectorIndex:
    def __init__(self):
        self.client = chromadb.Client()
        self.collection = None
    
    def index_v3_items(self, v3_flat: List[Dict]):
        \"\"\"Indexa todos los V3 items en ChromaDB.\"\"\"
        self.collection = self.client.create_collection(\"v3_items\")
        
        ids = [item['id'] for item in v3_flat]
        embeddings = [item['embedding'] for item in v3_flat]
        metadatas = [{
            \"chapter\": item['chapter_desc'],
            \"subchapter\": item['subchapter_desc'],
            \"description\": item['item_obj'].description
        } for item in v3_flat]
        
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas
        )
    
    def search(self, query_embedding: List[float], k: int = 5, chapter_filter: str = None):
        \"\"\"Busca top-K similares con filtro opcional de capítulo.\"\"\"
        where_clause = {\"chapter\": chapter_filter} if chapter_filter else None
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            where=where_clause
        )
        
        return results
```

**Beneficios**:
- ✅ 1000× más rápido para búsquedas: O(log n) vs O(n)
- ✅ Filtrado eficiente por capítulo
- ✅ Escalable a 100K+ items

**Esfuerzo**: 6 horas  
**ROI**: Alto (esencial para producción a escala)

---

## Resumen de Mejoras - Documento 2

| ID | Mejora | Prioridad | Esfuerzo | ROI | Impact |
|----|--------|-----------|----------|-----|--------|
| M1.1 | Paralelización Embeddings | 🔴 Crítico | 4h | Enorme | 16x más rápido |
| M1.2 | Sistema de Caché | 🟡 Alto | 3h | Muy Alto | Ahorro tiempo y $$ |
| M1.3 | Optimización de Texto | 🟢 Medio | 3h | Medio-Alto | Mejor calidad |
| M2.1 | Chapter Bonus Dinámico | 🟢 Medio | 2h | Medio | Más justo |
| M2.2 | Diversidad (MMR) | 🟡 Alto | 4h | Alto | Mejores alternativas |
| M2.3 | Spatial Score Boost | 🔴 Crítico | 6h | Enorme | +15-20% precisión |
| M3.1 | Vector Database | 🟡 Alto | 6h | Alto | Escalabilidad |

**Total Esfuerzo**: ~28 horas  
**Impacto Estimado**: -90% tiempo de procesamiento, +20% precisión

---

*Continúa en Documento 3: RAG Feedback y Sistema de Aprendizaje*
