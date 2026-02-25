import sys
import os

# Ajustar PYTHONPATH
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from services.vector_engine import get_embedding, cosine_similarity

def test_symmetry():
    # Simula la V3
    rich_v3 = "Capítulo: Fontanería | Subcapítulo: Grifería | Ítem: Suministro e instalación de Ladrillo caravista | Unidad: m2"
    emb_v3 = get_embedding(rich_v3)

    # Simula el query V2 SIN descomponer (identico)
    rich_v2 = rich_v3
    emb_v2_full = get_embedding(rich_v2)

    # Simula el query V2 descompuesto SIN ENVOLVER (Error Previo)
    sub_desc = "Suministro e instalación de Ladrillo caravista"
    emb_v2_sub_broken = get_embedding(sub_desc)
    
    # Simula la nueva logica de EMVOLVER la query descompuesta
    chap = "Fontanería"
    subchap = "Grifería"
    unit = "m2"
    sub_text = sub_desc
    # Mismo string exacto que se usa en boq_pipeline ahora:
    rich_sub_text = (
        f"Capítulo: {chap} | "
        f"Subcapítulo: {subchap} | "
        f"Ítem: {sub_text} | "
        f"Unidad: {unit}"
    ).strip()
    emb_v2_sub_fixed = get_embedding(rich_sub_text)

    sim_full = cosine_similarity(emb_v2_full, emb_v3)
    sim_broken = cosine_similarity(emb_v2_sub_broken, emb_v3)
    sim_fixed = cosine_similarity(emb_v2_sub_fixed, emb_v3)

    print(f"Similarity FULL vs FULL (Identical): {sim_full:.4f}")
    print(f"Similarity BROKEN (Raw Desc) vs FULL V3: {sim_broken:.4f}")
    print(f"Similarity FIXED (Wrapped Desc) vs FULL V3: {sim_fixed:.4f}")

if __name__ == '__main__':
    test_symmetry()
