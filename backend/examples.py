"""
Ejemplo de uso programático del sistema BoQ.
Demuestra cómo usar las diferentes funciones del sistema.
"""

from models.boq_models import BoQ, BoQChapter, BoQSubchapter, BoQItem
from services.boq_utils import merge_boq_structures, flatten_boq_items
from services.vector_engine import get_embedding, cosine_similarity
from services.feedback_service import FeedbackManager
import json

def example_create_boq_manually():
    """Ejemplo: Crear un BoQ manualmente (sin PDF)."""
    print("\n" + "="*80)
    print("📝 EJEMPLO 1: Crear BoQ Manualmente")
    print("="*80 + "\n")
    
    # Crear ítems
    item1 = BoQItem(
        item_number="1.1.1",
        description="Excavación de terreno",
        unit="m3",
        quantity=100.0,
        unit_price=15.50,
        total_price=1550.0,
        notes="Incluye carga y transporte",
        characteristics=["Manual", "Terreno blando"]
    )
    
    item2 = BoQItem(
        item_number="1.1.2",
        description="Relleno compactado",
        unit="m3",
        quantity=80.0,
        unit_price=12.00,
        total_price=960.0,
        notes="Compactación al 95% Proctor",
        characteristics=["Mecánica", "Material seleccionado"]
    )
    
    # Crear subcapítulo
    subchapter = BoQSubchapter(
        subchapter_number="1.1",
        description="Movimiento de tierras",
        items=[item1, item2]
    )
    
    # Crear capítulo
    chapter = BoQChapter(
        chapter_number="1",
        description="Trabajos Preliminares",
        content=[subchapter]
    )
    
    # Crear BoQ completo
    boq = BoQ(
        project_name="Proyecto de Ejemplo",
        content=[chapter]
    )
    
    # Guardar a JSON
    output_file = "boq_extractor_embeddings/outputs/ejemplo_manual.json"
    import os
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(boq.model_dump_json(indent=2))
    
    print(f"✅ BoQ creado y guardado en: {output_file}")
    print(f"   Proyecto: {boq.project_name}")
    print(f"   Capítulos: {len(boq.chapters)}")
    print(f"   Total ítems: {sum(len(sub.items) for chap in boq.chapters for sub in chap.subchapters)}")

def example_flatten_and_embed():
    """Ejemplo: Aplanar estructura y generar embeddings."""
    print("\n" + "="*80)
    print("🔍 EJEMPLO 2: Aplanar y Generar Embeddings")
    print("="*80 + "\n")
    
    # Cargar BoQ de ejemplo
    example_file = "boq_extractor_embeddings/outputs/ejemplo_manual.json"
    
    try:
        with open(example_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            boq = BoQ.model_validate(data)
        
        # Aplanar
        flat_items = flatten_boq_items(boq)
        
        print(f"📊 Ítems aplanados: {len(flat_items)}")
        
        for item in flat_items:
            print(f"\n   ID: {item['id']}")
            print(f"   Texto para embedding:")
            print(f"   {item['text_for_embedding'][:100]}...")
            
            # Generar embedding (comentado para no consumir API en ejemplo)
            # embedding = get_embedding(item['text_for_embedding'])
            # print(f"   Embedding dimensión: {len(embedding)}")
        
        print("\n✅ Estructura aplanada correctamente")
        
    except FileNotFoundError:
        print(f"⚠️  Primero ejecuta example_create_boq_manually() para crear el archivo")

def example_feedback_system():
    """Ejemplo: Usar el sistema de feedback."""
    print("\n" + "="*80)
    print("🧠 EJEMPLO 3: Sistema de Feedback")
    print("="*80 + "\n")
    
    manager = FeedbackManager()
    
    print(f"📚 Base de datos actual: {len(manager.db.cases)} casos")
    
    # Agregar un caso de ejemplo (comentado para no modificar la DB real)
    """
    manager.add_feedback(
        v2_text="Hormigón HA-25 con aditivo impermeabilizante",
        v3_id="3.2.5",
        v3_desc="Hormigón HA-25 con aditivos especiales",
        comment="Las notas indican impermeabilización específica"
    )
    print("✅ Feedback agregado")
    """
    
    # Buscar precedente
    test_text = "Hormigón HA-25 con impermeabilización"
    precedent = manager.find_precedent(test_text, threshold=0.85)
    
    if precedent:
        print(f"\n🔍 Precedente encontrado:")
        print(f"   V3 ID: {precedent.correct_v3_id}")
        print(f"   Descripción: {precedent.correct_v3_description}")
        print(f"   Comentario: {precedent.user_comment}")
    else:
        print("\n⚠️  No se encontró precedente para este texto")
        print("   (Esto es normal si no has entrenado el sistema aún)")

def example_similarity_search():
    """Ejemplo: Búsqueda por similitud."""
    print("\n" + "="*80)
    print("🎯 EJEMPLO 4: Búsqueda por Similitud")
    print("="*80 + "\n")
    
    # Textos de ejemplo
    text1 = "Excavación manual de terreno blando"
    text2 = "Excavación mecánica de tierra"
    text3 = "Pintura de fachada exterior"
    
    print("Comparando similitud entre textos:\n")
    
    # Nota: Comentado para no consumir API
    # En uso real, descomentar estas líneas:
    """
    emb1 = get_embedding(text1)
    emb2 = get_embedding(text2)
    emb3 = get_embedding(text3)
    
    sim_1_2 = cosine_similarity(emb1, emb2)
    sim_1_3 = cosine_similarity(emb1, emb3)
    sim_2_3 = cosine_similarity(emb2, emb3)
    
    print(f"   '{text1}' vs '{text2}'")
    print(f"   Similitud: {sim_1_2:.4f}\n")
    
    print(f"   '{text1}' vs '{text3}'")
    print(f"   Similitud: {sim_1_3:.4f}\n")
    
    print(f"   '{text2}' vs '{text3}'")
    print(f"   Similitud: {sim_2_3:.4f}\n")
    """
    
    print("⚠️  Ejemplo deshabilitado para no consumir API")
    print("   Descomenta el código en el script para probarlo")

def example_merge_boqs():
    """Ejemplo: Fusionar dos BoQs."""
    print("\n" + "="*80)
    print("🔗 EJEMPLO 5: Fusionar BoQs")
    print("="*80 + "\n")
    
    # BoQ maestro
    boq_master = BoQ(
        project_name="Proyecto Principal",
        content=[
            BoQChapter(
                chapter_number="1",
                description="Cimentación",
                content=[
                    BoQSubchapter(
                        subchapter_number="1.1",
                        description="Excavaciones",
                        items=[
                            BoQItem(
                                item_number="1.1.1",
                                description="Excavación zapatas",
                                unit="m3",
                                quantity=50.0,
                                unit_price=20.0,
                                total_price=1000.0
                            )
                        ]
                    )
                ]
            )
        ]
    )
    
    # BoQ parcial a fusionar
    boq_partial = BoQ(
        project_name="Actualización",
        content=[
            BoQChapter(
                chapter_number="1",
                description="Cimentación",
                content=[
                    BoQSubchapter(
                        subchapter_number="1.1",
                        description="Excavaciones",
                        items=[
                            BoQItem(
                                item_number="1.1.2",
                                description="Relleno compactado",
                                unit="m3",
                                quantity=40.0,
                                unit_price=15.0,
                                total_price=600.0
                            )
                        ]
                    )
                ]
            )
        ]
    )
    
    print(f"Master antes: {sum(len(sub.items) for ch in boq_master.chapters for sub in ch.subchapters)} ítems")
    print(f"Parcial: {sum(len(sub.items) for ch in boq_partial.chapters for sub in ch.subchapters)} ítems")
    
    # Fusionar
    boq_merged = merge_boq_structures(boq_master, boq_partial)
    
    print(f"\n✅ Después de fusionar: {sum(len(sub.items) for ch in boq_merged.chapters for sub in ch.subchapters)} ítems")
    
    for chapter in boq_merged.chapters:
        print(f"\n   Capítulo {chapter.chapter_number}: {chapter.description}")
        for sub in chapter.subchapters:
            print(f"      Subcapítulo {sub.subchapter_number}: {sub.description}")
            for item in sub.items:
                print(f"         - {item.item_number}: {item.description}")

def main():
    """Ejecuta todos los ejemplos."""
    print("\n" + "🎓 " + "="*76)
    print("🎓 EJEMPLOS DE USO DEL SISTEMA BOQ")
    print("🎓 " + "="*76)
    
    print("\nEstos ejemplos muestran cómo usar el sistema programáticamente.")
    print("Algunos ejemplos están parcialmente deshabilitados para no consumir API.")
    
    try:
        example_create_boq_manually()
        example_flatten_and_embed()
        example_merge_boqs()
        example_feedback_system()
        example_similarity_search()
        
        print("\n" + "="*80)
        print("✅ EJEMPLOS COMPLETADOS")
        print("="*80 + "\n")
        
    except Exception as e:
        print(f"\n❌ Error en ejemplos: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
