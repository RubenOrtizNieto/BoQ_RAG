import numpy as np
from typing import List, Dict, Optional, Any
import os
import diskcache
import re
from rank_bm25 import BM25Plus
from openai import AzureOpenAI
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

def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """
    Calcula la similitud coseno entre dos vectores.
    """
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    
    if norm1 == 0 or norm2 == 0:
        return 0.0
    
    return np.dot(v1, v2) / (norm1 * norm2)

def find_top_k_candidates_hierarchical(
    query_text: str,
    query_vec: List[float],
    query_chapter: str,
    v3_items: List[Dict],
    chapter_mapping: Dict[str, str],
    v3_bm25_corpus: Optional[BM25Plus] = None,
    bm25_weight: float = 0.3,
    k: int = 5
) -> List[Dict]:
    """
    Encuentra los top K candidatos considerando la jerarquía de capítulos y búsqueda híbrida.
    Incluye contexto espacial (ítems vecinos).
    
    Args:
        query_text: Texto original del ítem V2 para búsqueda léxica
        query_vec: Vector de embedding del ítem V2 para búsqueda semántica
        query_chapter: Descripción del capítulo del ítem V2
        v3_items: Lista de ítems V3 con sus embeddings, EN ORDEN DE APARICIÓN
        chapter_mapping: Mapeo de capítulos V2 -> V3
        v3_bm25_corpus: Corpus pre-indexado BM25 de V3
        bm25_weight: Peso del score léxico (BM25) sobre el score semántico
        k: Número de candidatos a retornar
    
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
        # Si el max score es muy bajo (ej. coincidencias casuales de "de", "en"), 
        # caparlo a un mínimo de 10.0 hace que el score normalizado caiga a casi 0.
        max_score = np.max(raw_scores)
        denominator = max(max_score, 10.0)
        bm25_scores = np.maximum(0, raw_scores) / denominator
    
    # Crear lookup por índice para rapidez
    # Asumimos que v3_items está ordenado secuencialmente
    
    for idx, item in enumerate(v3_items):
        # Calcular similitud vectorial (Dense)
        similarity = cosine_similarity(query_vec, item['embedding'])
        
        # Obtener score BM25 normalizado (Sparse)
        norm_bm25 = bm25_scores[idx] if bm25_scores is not None else 0.0
        
        # Combinar Dense y Sparse (Hybrid Base Score)
        combined_base_sim = (similarity * (1.0 - bm25_weight)) + (norm_bm25 * bm25_weight)
        
        # Bonus si coincide el capítulo
        chapter_bonus = 0.15 if item['chapter_desc'] == mapped_chapter else 0.0
        
        # Spatial Context Boost: Check similarity with neighbors
        spatial_score = 0.0
        if SPATIAL_CONTEXT_WEIGHT > 0:
            neighbor_sims = []
            if idx > 0:
                neighbor_sims.append(cosine_similarity(query_vec, v3_items[idx-1]['embedding']))
            if idx < len(v3_items) - 1:
                neighbor_sims.append(cosine_similarity(query_vec, v3_items[idx+1]['embedding']))
            
            if neighbor_sims:
                avg_neighbor_sim = sum(neighbor_sims) / len(neighbor_sims)
                spatial_score = avg_neighbor_sim * SPATIAL_CONTEXT_WEIGHT

        final_score = combined_base_sim + chapter_bonus + spatial_score
        
        # Obtener vecinos (si existen)
        prev_ctx = None
        if idx > 0:
            prev_obj = v3_items[idx - 1]
            # Solo si son del mismo subcapítulo o capítulo para relevancia local
            if prev_obj['chapter_desc'] == item['chapter_desc']:
                 prev_ctx = {
                     "id": prev_obj['id'],
                     "description": prev_obj['item_obj'].description[:100], # Truncar para no saturar
                     "unit": prev_obj['item_obj'].unit
                 }

        next_ctx = None
        if idx < len(v3_items) - 1:
            next_obj = v3_items[idx + 1]
            if next_obj['chapter_desc'] == item['chapter_desc']:
                next_ctx = {
                    "id": next_obj['id'],
                    "description": next_obj['item_obj'].description[:100],
                    "unit": next_obj['item_obj'].unit
                }

        candidates.append({
            "id": item['id'],
            "desc": item['item_obj'].description,
            "unit": item['item_obj'].unit,
            "chapter": item['chapter_desc'],
            "subchapter": item['subchapter_desc'],
            "item_obj": item['item_obj'],  # Objeto completo para contexto detallado
            "score": final_score,
            "components": {
                "base_sim": combined_base_sim,
                "dense_sim": similarity,
                "norm_bm25": norm_bm25,
                "chapter_bonus": chapter_bonus,
                "spatial_boost": spatial_score
            },
            "source": "Vector",
            "prev_item": prev_ctx,
            "next_item": next_ctx
        })
    
    # Ordenar por score descendente y retornar top K
    candidates.sort(key=lambda x: x['score'], reverse=True)
    return candidates[:k]
