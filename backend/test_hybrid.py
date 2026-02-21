import numpy as np
from services.vector_engine import find_top_k_candidates_hierarchical, tokenize_for_bm25
from rank_bm25 import BM25Okapi

# Mock V3 items
v3_items = [
    {
        "id": "V3.01",
        "chapter_desc": "Eléctrico",
        "item_obj": type("obj", (object,), {"description": "Cable 1x4mm de cobre", "unit": "m"})(),
        "embedding": [0.9, 0.1] # High semantic similarity to "Cable"
    },
    {
        "id": "V3.02",
        "chapter_desc": "Eléctrico",
        "item_obj": type("obj", (object,), {"description": "Cable 1x6mm de cobre", "unit": "m"})(),
        "embedding": [0.95, 0.05] # Even higher semantic similarity, but wrong number
    }
]

# Build BM25 corpus
v3_texts = [item["item_obj"].description for item in v3_items]
tokenized_v3 = [tokenize_for_bm25(text) for text in v3_texts]
v3_bm25_corpus = BM25Okapi(tokenized_v3)

# Query: "Cable 1x4mm"
query_text = "Instalación de Cable 1x4mm de cobre libre de halógenos"
query_vec = [0.92, 0.08] # Closer to V3.01, but in OpenAI both 1x4 and 1x6 would be almost identical
query_chapter = "Instalaciones Eléctricas"
chapter_mapping = {"Instalaciones Eléctricas": "Eléctrico"}

candidates = find_top_k_candidates_hierarchical(
    query_text=query_text,
    query_vec=query_vec,
    query_chapter=query_chapter,
    v3_items=v3_items,
    chapter_mapping=chapter_mapping,
    v3_bm25_corpus=v3_bm25_corpus,
    bm25_weight=0.5, # 50% BM25 weight for test
    k=2
)

print("\n--- RESULTADOS HÍBRIDOS (Peso Léxico 50%) ---")
for c in candidates:
    print(f"ID: {c['id']} | Desc: {c['desc']}")
    print(f"Total Score: {c['score']:.3f} | Dense: {c['components']['dense_sim']:.3f} | BM25: {c['components']['norm_bm25']:.3f}")
    print("-" * 50)
