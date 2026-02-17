import sys
import os
import json
from dotenv import load_dotenv

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.openai_extractor import refine_mapping_with_llm
from models.boq_models import BoQItem, MatchSuggestion, ItemMapping

# Cargar variables de entorno
load_dotenv()

def create_dummy_item(id_val, desc, unit, notes="", chars=[]):
    return BoQItem(
        item_number=id_val,
        description=desc,
        unit=unit,
        quantity=1.0,
        unit_price=10.0,
        total_price=10.0,
        notes=notes,
        characteristics=chars
    )

def test_detailed_mapping():
    print("Iniciando prueba de mapeo detallado...")
    
    # 1. Crear ítem V2 dummy
    v2_item_obj = create_dummy_item("2.1", "Muro de ladrillo perforado", "m2", "Espesor 12cm", ["Acustico"])
    v2_ctx = {
        "id": v2_item_obj.item_number,
        "text_for_embedding": f"{v2_item_obj.description} | {v2_item_obj.notes}",
        "item_obj": v2_item_obj,
        "chapter_desc": "Albañilería",
        "subchapter_desc": "Cerramientos"
    }
    
    # 2. Crear candidatos V3 dummy
    v3_cands = []
    
    cand1_obj = create_dummy_item("3.5", "Fabrica de ladrillo perforado tosco", "m2", "Para revestir", ["Fonorresistente"])
    v3_cands.append({
        "id": cand1_obj.item_number,
        "desc": cand1_obj.description,
        "unit": cand1_obj.unit,
        "item_obj": cand1_obj,
        "score": 0.88,
        "source": "Vector"
    })
    
    cand2_obj = create_dummy_item("3.6", "Muro bloque hormigon", "m2")
    v3_cands.append({
        "id": cand2_obj.item_number,
        "desc": cand2_obj.description,
        "unit": cand2_obj.unit,
        "item_obj": cand2_obj,
        "score": 0.60,
        "source": "Vector"
    })

    # 3. Ejecutar refinamiento
    print("Llamando a refine_mapping_with_llm (esto usa Azure OpenAI)...")
    try:
        mapping_result = refine_mapping_with_llm(v2_item_ctx=v2_ctx, candidates=v3_cands)
        
        # 4. Verificar estructura
        print("\nResultado obtenido:")
        print(f"V2 ID: {mapping_result.v2_item_id}")
        
        if mapping_result.v2_full_item:
            print("[OK] v2_full_item presente")
        else:
            print("[X] v2_full_item FALTANTE")

        print(f"Top Suggestions: {len(mapping_result.top_5_suggestions)}")
        
        for idx, sug in enumerate(mapping_result.top_5_suggestions):
            print(f"\n  Suggestion {idx+1}: {sug.v3_item_id} - {sug.v3_description}")
            print(f"  Score: {sug.score}")
            print(f"  Reasoning: {sug.reasoning}")
            
            if sug.v3_full_item:
                print("  [OK] v3_full_item presente")
                print(f"     Notas en objeto V3: {sug.v3_full_item.notes}")
            else:
                print("  [X] v3_full_item FALTANTE")

        # 5. Guardar JSON de prueba
        output_path = "tests/test_output_mapping.json"
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(mapping_result.model_dump_json(indent=2))
        print(f"\nJSON de prueba guardado en {output_path}")
        
    except Exception as e:
        print(f"[X] Error durante la prueba: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_detailed_mapping()
