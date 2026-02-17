import numpy as np
from typing import List, Dict, Optional
from openai import AzureOpenAI
from config.settings import (
    AZURE_OPENAI_ENDPOINT_EMBEDDING,
    AZURE_OPENAI_KEY_EMBEDDING,
    AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
    AZURE_OPENAI_API_VERSION_EMBEDDING
)

client = AzureOpenAI(
    api_key=AZURE_OPENAI_KEY_EMBEDDING,
    api_version=AZURE_OPENAI_API_VERSION_EMBEDDING,
    azure_endpoint=AZURE_OPENAI_ENDPOINT_EMBEDDING
)

def get_embedding(text: str) -> List[float]:
    """
    Obtiene el embedding de un texto usando Azure OpenAI.
    """
    try:
        response = client.embeddings.create(
            model=AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
            input=text
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"Error al obtener embedding: {e}")
        # Retornar un vector vacío en caso de error
        return [0.0] * 1536  # Tamaño estándar de embeddings de OpenAI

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
    query_vec: List[float],
    query_chapter: str,
    v3_items: List[Dict],
    chapter_mapping: Dict[str, str],
    k: int = 5
) -> List[Dict]:
    """
    Encuentra los top K candidatos considerando la jerarquía de capítulos.
    Incluye contexto espacial (ítems vecinos).
    
    Args:
        query_vec: Vector de embedding del ítem V2
        query_chapter: Descripción del capítulo del ítem V2
        v3_items: Lista de ítems V3 con sus embeddings, EN ORDEN DE APARICIÓN
        chapter_mapping: Mapeo de capítulos V2 -> V3
        k: Número de candidatos a retornar
    
    Returns:
        Lista de candidatos ordenados por score
    """
    candidates = []
    mapped_chapter = chapter_mapping.get(query_chapter, "")
    
    # Crear lookup por índice para rapidez
    # Asumimos que v3_items está ordenado secuencialmente
    
    for idx, item in enumerate(v3_items):
        # Calcular similitud vectorial
        similarity = cosine_similarity(query_vec, item['embedding'])
        
        # Bonus si coincide el capítulo
        chapter_bonus = 0.15 if item['chapter_desc'] == mapped_chapter else 0.0
        
        final_score = similarity + chapter_bonus
        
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
            "item_obj": item['item_obj'],  # Objeto completo para contexto detallado
            "score": final_score,
            "source": "Vector",
            "prev_item": prev_ctx,
            "next_item": next_ctx
        })
    
    # Ordenar por score descendente y retornar top K
    candidates.sort(key=lambda x: x['score'], reverse=True)
    return candidates[:k]
