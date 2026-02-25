import numpy as np
from typing import List, Dict, Optional, Any
import os
import diskcache
import re
from rank_bm25 import BM25Plus
from openai import AzureOpenAI

STOPWORDS_ES = {"de", "la", "el", "en", "y", "a", "los", "del", "se", "las", "por", "un", "para", "con", "no", "una", "su", "al", "lo", "como", "más", "pero", "sus", "le", "ya", "o", "este", "sí", "porque", "esta", "entre", "cuando", "muy", "sin", "sobre", "también", "me", "hasta", "hay", "donde", "quien", "desde", "todo", "nos", "durante", "todos", "uno", "les", "ni", "contra", "otros", "eso", "mí", "antes", "algunos", "qué", "unos", "yo", "otro", "otras", "otra", "él", "tanto", "esa", "estos", "mucho", "quienes", "nada", "muchos", "cual", "poco", "ella", "estar", "estas", "algunas", "algo", "nosotros", "mi", "mis", "tú", "te", "ti", "tu", "tus", "ellas", "nosotras", "vosotros", "vosotras", "os", "mío", "mía", "míos", "mías", "tuyo", "tuya", "tuyos", "tuyas", "suyo", "suya", "suyos", "suyas", "nuestro", "nuestra", "nuestros", "nuestras", "vuestro", "vuestra", "vuestros", "vuestras", "esos", "esas", "estoy", "estás", "está", "estamos", "estáis", "están", "esté", "estés", "estemos", "estéis", "estén", "estaré", "estarás", "estará", "estaremos", "estaréis", "estarán", "estaría", "estarías", "estaríamos", "estaríais", "estarían", "estaba", "estabas", "estábamos", "estabais", "estaban", "estuve", "estuviste", "estuvo", "estuvimos", "estuvisteis", "estuvieron", "estuviera", "estuvieras", "estuviéramos", "estuvierais", "estuvieran", "estuviese", "estuvieses", "estuviésemos", "estuvieseis", "estuviesen", "estando", "estado", "estada", "estados", "estadas", "estad"}
from config.settings import (
    AZURE_OPENAI_ENDPOINT_EMBEDDING,
    AZURE_OPENAI_KEY_EMBEDDING,
    AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
    AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
    AZURE_OPENAI_API_VERSION_EMBEDDING,
    CACHE_DIRECTORY,
    EMBEDDING_BATCH_SIZE as DEFAULT_BATCH_SIZE,
    SPATIAL_CONTEXT_WEIGHT,
)

# Pesos y límites para el Modelo Multi-Señal
ID_BONUS_MAX = 0.10
RAG_PRECEDENT_BONUS = 0.30
UNIT_PENALTY_CAP = 0.85

# Diccionarios Estáticos de Equivalencia Dimensional
DIM_LENGTH = {"m", "ml", "m.l.", "m.l", "metro", "metros", "meter", "meters"}
DIM_AREA = {"m2", "m²", "sqm", "sm", "metro cuadrado"}
DIM_VOL = {"m3", "m³", "l", "litros", "litro", "metro cubico"}
DIM_MASS = {"kg", "t", "ton", "tonelada", "kilo", "kilogramo", "g"}
DIM_UNIT = {"ud", "ud.", "u", "und", "pza", "each", "sum", "pa", "unidad", "unidades", "pieza"}

def are_units_compatible(u1: str, u2: str) -> bool:
    """Verifica si dos unidades pertenecen a la misma familia atómica dimensional."""
    if not u1 or not u2:
        return True # Si uno no tiene unidad, no penalizar duramente por precaución
    
    clean_u1 = u1.strip().lower()
    clean_u2 = u2.strip().lower()
    
    if clean_u1 == clean_u2:
        return True
        
    for dim_group in [DIM_LENGTH, DIM_AREA, DIM_VOL, DIM_MASS, DIM_UNIT]:
        if clean_u1 in dim_group and clean_u2 in dim_group:
            return True
            
    # Fallback genérico: si no están en diccionarios conocidos, confiar en coincidencia substring sólo si son muy raras
    # Pero si uno es de un grupo conocido y el otro NO encajó arriba, son incompatibles
    known_units = DIM_LENGTH | DIM_AREA | DIM_VOL | DIM_MASS | DIM_UNIT
    if clean_u1 in known_units or clean_u2 in known_units:
        return False
        
    return clean_u1 in clean_u2 or clean_u2 in clean_u1

# Persistent cache backed by diskcache (SQLite)
cache = diskcache.Cache(CACHE_DIRECTORY)

client = AzureOpenAI(
    api_key=AZURE_OPENAI_KEY_EMBEDDING,
    api_version=AZURE_OPENAI_API_VERSION_EMBEDDING,
    azure_endpoint=AZURE_OPENAI_ENDPOINT_EMBEDDING
)

def get_embedding(text: str) -> List[float]:
    """
    Obtiene el embedding de un texto (con caché).
    Wrapper para get_embeddings_batch para un solo item.
    """
    if not text:
        return [0.0] * 1536
        
    results = get_embeddings_batch([text])
    return results[0]

def get_embeddings_batch(texts: List[str], batch_size: int = DEFAULT_BATCH_SIZE) -> List[List[float]]:
    """
    Obtiene embeddings para una lista de textos usando procesamiento por lotes y caché.
    
    Args:
        texts: Lista de textos a procesar
        batch_size: Tamaño del lote para la API (default: 16)
        
    Returns:
        Lista de vectores de embedding en el mismo orden
    """
    if not texts:
        return []
        
    results = [None] * len(texts)
    missing_indices = []
    missing_texts = []
    
    # 1. Verificar caché
    for i, text in enumerate(texts):
        if not text:
            results[i] = [0.0] * 1536
            continue
            
        # Normalizar clave de cache (trim y lower para consistencia básica, o raw)
        # Usamos raw text como key para no afectar semántica
        cache_key = f"emb_v1_{hash(text)}"
        cached_val = cache.get(cache_key)
        
        if cached_val is not None:
            results[i] = cached_val
        else:
            missing_indices.append(i)
            missing_texts.append(text)
            
    # 2. Procesar faltantes en lotes
    if missing_texts:
        print(f"[INFO] Generando embeddings para {len(missing_texts)} textos nuevos (Cache hit: {len(texts) - len(missing_texts)})")
        
        for i in range(0, len(missing_texts), batch_size):
            batch_texts = missing_texts[i : i + batch_size]
            batch_indices = missing_indices[i : i + batch_size]
            
            try:
                response = client.embeddings.create(
                    model=AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
                    input=batch_texts
                )
                
                # Procesar respuesta
                for j, data_item in enumerate(response.data):
                    embedding = data_item.embedding
                    original_idx = batch_indices[j]
                    text = batch_texts[j]
                    
                    # Guardar en resultados
                    results[original_idx] = embedding
                    
                    # Guardar en caché
                    cache_key = f"emb_v1_{hash(text)}"
                    cache.set(cache_key, embedding, expire=None) # Expire=None para persistencia infinita
                    
            except Exception as e:
                print(f"[ERROR] Error en batch de embeddings: {e}")
                # Fallback: rellenar con ceros para no romper el flujo
                for idx in batch_indices:
                     results[idx] = [0.0] * 1536
                     
    return results

def tokenize_for_bm25(text: str) -> List[str]:
    """
    Tokeniza texto para BM25: a minúsculas, mantiene alfanuméricos y estructurados (ej. 1x4mm, 1/2").
    Maneja unidades imperiales explícitamente y limpia meta-etiquetas de estructura.
    """
    if not text:
        return []
        
    # Eliminar Stopwords Estructurales inyectadas por boq_utils
    text = re.sub(r'\b(capítulo|subcapítulo|ítem|unidad|notas|caracteristicas)\b', ' ', text, flags=re.IGNORECASE)
    
    text = text.lower()
    # Normalizar pulgadas y pies para que no rompan el particionado de palabras
    text = text.replace('"', ' pulgada ').replace("''", ' pulgada ').replace("'", ' pie ')
    # Encuentra palabras, números y combinaciones comunes (letras, números, puntos, comas, guiones, barras)
    tokens = re.findall(r'\b\w+(?:[.,\-xX/]\w+)*\b', text)
    return tokens

def calculate_id_similarity(query_id: str, target_id: str) -> float:
    """
    Calcula la afinidad topológica entre dos identificadores jerárquicos (Pilar 2).
    """
    if not query_id or not target_id:
        return 0.0
        
    q_parts = str(query_id).split('.')
    t_parts = str(target_id).split('.')
    
    if query_id == target_id:
        return 1.0  # Coincidencia exacta
        
    if q_parts[0] == t_parts[0]:
        # Mismo prefijo/tronco principal
        if len(q_parts) == len(t_parts):
            return 0.7  # Mismo tronco y misma profundidad
        return 0.4  # Mismo tronco distinto nivel
        
    return 0.0

def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """
    Calcula la similitud coseno entre dos vectores y aplica Normalización Min-Max.
    """
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    
    if norm1 == 0 or norm2 == 0:
        return 0.0
    
    raw_sim = float(np.dot(v1, v2) / (norm1 * norm2))
    # Normalización Min-Max para text-embedding-ada-002: 
    # El modelo tiene un suelo empírico en ~0.70 para textos en el mismo idioma.
    # Trasladamos el rango [0.70, 1.00] al porcentaje útil [0.0, 1.0].
    return max(0.0, (raw_sim - 0.70) / 0.30)

def find_top_k_candidates_hierarchical(
    query_text: str,
    query_vec: List[float],
    query_chapter: str,
    v3_items: List[Dict],
    chapter_mapping: Dict[str, str],
    v3_bm25_corpus: Optional[BM25Plus] = None,
    bm25_weight: float = 0.3,
    k: int = 5,
    query_id: Optional[str] = None,
    query_unit: Optional[str] = None,
    v2_neighbors: Optional[List[Dict]] = None,
    rag_precedent_ids: Optional[List[str]] = None
) -> List[Dict]:
    """
    Encuentra los top K candidatos considerando la jerarquía de capítulos y búsqueda híbrida (Modelo Multi-Señal).
    
    Args:
        query_text: Texto original del ítem V2 para búsqueda léxica
        query_vec: Vector de embedding del ítem V2 para búsqueda semántica
        query_chapter: Descripción del capítulo del ítem V2
        v3_items: Lista de ítems V3 con sus embeddings, EN ORDEN DE APARICIÓN
        chapter_mapping: Mapeo de capítulos V2 -> V3
        v3_bm25_corpus: Corpus pre-indexado BM25 de V3
        bm25_weight: Peso del score léxico (BM25) sobre el score semántico
        k: Número de candidatos a retornar
        query_id: Identificador estructural del ítem V2 (ej: "1.2.3")
        query_unit: Unidad de medida del ítem V2
        v2_neighbors: Contexto espacial de V2 (Lista de dicts con embeddings de prev y next)
        rag_precedent_ids: Lista de ids V3 correspondientes a precedentes históricos detectados
    
    Returns:
        Lista de candidatos ordenados por score
    """
    candidates = []
    mapped_chapter = chapter_mapping.get(query_chapter, "")
    
    # Pre-calcular scores BM25 y normalizar
    bm25_scores = None
    if v3_bm25_corpus and v3_items:
        tokenized_query = tokenize_for_bm25(query_text)
        raw_scores = v3_bm25_corpus.get_scores(tokenized_query)
        
        # Evitar "Inflación de Ruido": 
        # Calculamos una expectativa de puntuación máxima basada en la longitud real del ítem,
        # para que coincidencias parciales mediocres no se inflen a un 100% solo por ser el "mejor de los peores".
        max_score = np.max(raw_scores)
        significant_tokens = [t for t in tokenized_query if len(t) > 2 and t not in STOPWORDS_ES]
        expected_max = len(significant_tokens) * 1.2
        denominator = max(max_score, expected_max, 10.0)
        bm25_scores = np.maximum(0, raw_scores) / denominator
    
    # Crear lookup por índice para rapidez
    # Asumimos que v3_items está ordenado secuencialmente
    
    for idx, item in enumerate(v3_items):
        # 1. Similitud vectorial (Dense)
        similarity = cosine_similarity(query_vec, item['embedding'])
        
        # 2. Score BM25 normalizado (Sparse)
        norm_bm25 = float(bm25_scores[idx]) if bm25_scores is not None else 0.0
        
        # Combinar Dense y Sparse (Hybrid Base Score)
        combined_base_sim = (similarity * (1.0 - bm25_weight)) + (norm_bm25 * bm25_weight)
        
        # Pilar 1: Unit Capping
        # Si la unidad diverge a nivel dimensional atómico limitamos el combined_base (no puede ser un match perfecto real)
        unit_penalty = 0.0
        if query_unit and item['item_obj'].unit:
            if not are_units_compatible(str(query_unit), str(item['item_obj'].unit)):
                 if combined_base_sim > UNIT_PENALTY_CAP:
                     unit_penalty = combined_base_sim - UNIT_PENALTY_CAP
                     combined_base_sim = UNIT_PENALTY_CAP

        # Bonus_Capítulo original (ahora puede convivir con el ID Bonus)
        chapter_bonus = 0.15 if item.get('chapter_desc', '') == mapped_chapter else 0.0
        
        # Pilar 2: Afinidad Topológica (ID Bonus)
        id_bonus = 0.0
        if query_id:
            id_sim = calculate_id_similarity(query_id, str(item['id']))
            id_bonus = id_sim * ID_BONUS_MAX
        
        # Pilar 3: Gravedad Metabólica (Cross-Sim Context Boost)
        spatial_score = 0.0
        if SPATIAL_CONTEXT_WEIGHT > 0:
            neighbor_sims = []
            
            # Comparación con vecinos del V3
            if idx > 0 and v3_items[idx-1].get('chapter_desc', '') == item.get('chapter_desc', ''):
                # Vecino anterior V3 (Solo si pertenece a la misma familia topológica)
                v3_prev_vec = v3_items[idx-1]['embedding']
                neighbor_sims.append(cosine_similarity(query_vec, v3_prev_vec))
                
                # Cross-Sim: ¿Se parece el vecino anterior V2 al vecino anterior V3?
                if v2_neighbors and len(v2_neighbors) > 0 and v2_neighbors[0]:
                    v2_prev_vec = v2_neighbors[0]['embedding']
                    cross_sim = cosine_similarity(v2_prev_vec, v3_prev_vec)
                    neighbor_sims.append(cross_sim * 1.5) # Damos más peso a la cross-sim real
                    
            if idx < len(v3_items) - 1 and v3_items[idx+1]['chapter_desc'] == item['chapter_desc']:
                # Vecino posterior V3 (Solo si pertenece a la misma familia topológica)
                v3_next_vec = v3_items[idx+1]['embedding']
                neighbor_sims.append(cosine_similarity(query_vec, v3_next_vec))
                
                # Cross-Sim: ¿Se parece el vecino posterior V2 al posterior V3?
                if v2_neighbors and len(v2_neighbors) > 1 and v2_neighbors[1]:
                    v2_next_vec = v2_neighbors[1]['embedding']
                    cross_sim = cosine_similarity(v2_next_vec, v3_next_vec)
                    neighbor_sims.append(cross_sim * 1.5)
            
            if neighbor_sims:
                avg_neighbor_sim = sum(neighbor_sims) / len(neighbor_sims)
                spatial_score = avg_neighbor_sim * SPATIAL_CONTEXT_WEIGHT

        # Pilar 4: Influencia RAG Precedentes
        rag_bonus = 0.0
        if rag_precedent_ids and str(item['id']) in rag_precedent_ids:
            rag_bonus = RAG_PRECEDENT_BONUS

        final_score = combined_base_sim + chapter_bonus + spatial_score + id_bonus + rag_bonus
        
        # Ceiling: Prevenir overconfidence puramente analítica > 1.00. 
        # RAG históric match obtiene 1.0 absoluto. Matemáticas vectoriales top 0.99.
        if rag_bonus > 0:
            final_score = 1.0
        else:
            final_score = min(0.99, final_score)
        
        # Obtener vecinos para la UI (si existen)
        prev_ctx = None
        if idx > 0:
            prev_obj = v3_items[idx - 1]
            if prev_obj['chapter_desc'] == item['chapter_desc']:
                 prev_ctx = {
                     "id": str(prev_obj['id']),
                     "description": prev_obj['item_obj'].description[:100],
                     "unit": prev_obj['item_obj'].unit
                 }

        next_ctx = None
        if idx < len(v3_items) - 1:
            next_obj = v3_items[idx + 1]
            if next_obj['chapter_desc'] == item['chapter_desc']:
                next_ctx = {
                    "id": str(next_obj['id']),
                    "description": next_obj['item_obj'].description[:100],
                    "unit": next_obj['item_obj'].unit
                }

        candidates.append({
            "id": str(item['id']),
            "desc": item['item_obj'].description,
            "unit": item['item_obj'].unit,
            "chapter": item['chapter_desc'],
            "subchapter": item.get('subchapter_desc', ''),
            "item_obj": item['item_obj'],
            "score": final_score,
            "components": {
                "base_sim": combined_base_sim,
                "dense_sim": similarity,
                "norm_bm25": norm_bm25,
                "chapter_bonus": chapter_bonus,
                "spatial_boost": spatial_score,
                "id_bonus": id_bonus,
                "rag_bonus": rag_bonus,
                "unit_penalty": unit_penalty
            },
            "source": "Historical" if rag_bonus > 0 else "Vector",
            "prev_item": prev_ctx,
            "next_item": next_ctx
        })
    
    # Ordenar por score descendente y retornar top K
    candidates.sort(key=lambda x: x['score'], reverse=True)
    return candidates[:k]
