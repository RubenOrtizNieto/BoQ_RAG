import numpy as np
from services.vector_engine import find_top_k_candidates_hierarchical, tokenize_for_bm25
from rank_bm25 import BM25Plus

# Mock V3 items
v3_items = [
    {
        "id": "V3.01",
        "chapter_desc": "Climatización",
        "item_obj": type("obj", (object,), {"description": "Tubería de cobre 1/2\"", "unit": "m"})(),
        "embedding": [0.9, 0.1]
    },
    {
        "id": "V3.02",
        "chapter_desc": "Climatización",
        "item_obj": type("obj", (object,), {"description": "Tubería de cobre 3/4\"", "unit": "m"})(),
        "embedding": [0.95, 0.05]
    },
    {
        "id": "V3.03",
        "chapter_desc": "Movimiento de tierras",
        "item_obj": type("obj", (object,), {"description": "Excavación en zanja", "unit": "m3"})(),
        "embedding": [0.1, 0.9]
    }
]

# Build BM25 corpus
v3_texts = [item["item_obj"].description for item in v3_items]
print("Textos V3 originales:", v3_texts)
tokenized_v3 = [tokenize_for_bm25(text) for text in v3_texts]
v3_bm25_corpus = BM25Plus(tokenized_v3)
print("Tokens V3 procesados:", tokenized_v3)

# Query: "Tubería 1/2 pulgada" 
query_text = 'Tubería de refrigerante 1/2" en falso techo'

tokenized_query = tokenize_for_bm25(query_text)
raw_scores = v3_bm25_corpus.get_scores(tokenized_query)
print("\nTokens query:", tokenized_query)
print("Raw Scores (BM25Plus):", raw_scores)

max_score = np.max(raw_scores)
denominator = max(max_score, 10.0)
bm25_scores = np.maximum(0, raw_scores) / denominator

print("Normalized (Capped to 10.0 max):", bm25_scores)
