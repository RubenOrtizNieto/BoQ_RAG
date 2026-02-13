import json
import os
from services.feedback_service import FeedbackManager
from models.boq_models import MappingReport

REPORT_PATH = "boq_extractor_embeddings/outputs/extractions/final_mapping_report.json"

def manual_training_loop():
    """
    Script interactivo para entrenar el modelo con correcciones humanas.
    Permite revisar las sugerencias de mapeo y corregirlas cuando sea necesario.
    """
    manager = FeedbackManager()
    
    if not os.path.exists(REPORT_PATH):
        print("❌ No se encontró reporte de mapeo.")
        print("   Ejecuta primero 'python boq_pipeline.py' para generar el reporte.")
        return

    with open(REPORT_PATH, 'r', encoding="utf-8") as f:
        report_data = json.load(f)
    
    print("\n" + "="*80)
    print("🎓 ENTRENAMIENTO MANUAL DEL MODELO DE MAPEO")
    print("="*80)
    print("\nRevisaremos las sugerencias de la IA.")
    print("Tu feedback se guardará y mejorará las ejecuciones futuras.\n")
    
    mappings = report_data.get('mappings', [])
    total = len(mappings)
    corrected = 0
    
    for idx, m in enumerate(mappings):
        print(f"\n{'─'*80}")
        print(f"ÍTEM {idx + 1}/{total}")
        print(f"{'─'*80}")
        print(f"\n📌 ITEM V2:")
        print(f"   ID: {m['v2_item_id']}")
        print(f"   Descripción: {m['v2_description']}")
        
        print(f"\n🤖 MATCH ACTUAL DE LA IA:")
        print(f"   V3 ID: {m.get('best_match_v3_id', 'SIN MATCH')}")
        
        if m.get('historical_match_used'):
            print(f"   🧠 [MATCH HISTÓRICO USADO]")
        
        if m.get('top_5_suggestions'):
            top1 = m['top_5_suggestions'][0]
            print(f"   Descripción: {top1['v3_description']}")
            print(f"   Score: {top1['score']:.3f}")
            print(f"   Razón: {top1['reasoning']}")
        
        print(f"\n┌─ ACCIONES ────────────────────────────────────────────────┐")
        print(f"│ [Enter] Aceptar este match                                │")
        print(f"│ [C]     Corregir el match                                 │")
        print(f"│ [S]     Saltar (no guardar feedback)                       │")
        print(f"│ [V]     Ver todas las sugerencias                         │")
        print(f"│ [Q]     Salir del entrenamiento                           │")
        print(f"└────────────────────────────────────────────────────────────┘")
        
        action = input("\n➤ Acción: ").lower().strip()
        
        if action == 'q':
            print("\n👋 Saliendo del entrenamiento...")
            break
        
        elif action == 'v':
            print("\n📋 TODAS LAS SUGERENCIAS:")
            suggestions = m.get('top_5_suggestions', [])
            for sidx, sug in enumerate(suggestions):
                print(f"\n   [{sidx}] ID: {sug['v3_item_id']}")
                print(f"       Desc: {sug['v3_description']}")
                print(f"       Score: {sug['score']:.3f}")
                print(f"       Razón: {sug['reasoning']}")
            
            # Volver a preguntar
            action = input("\n➤ Acción [Enter/C/S/Q]: ").lower().strip()
        
        if action == 'c':
            print("\n🔧 MODO CORRECCIÓN")
            suggestions = m.get('top_5_suggestions', [])
            
            print("\nOpciones:")
            for sidx, sug in enumerate(suggestions):
                print(f"   [{sidx}] {sug['v3_item_id']} - {sug['v3_description'][:60]}...")
            print(f"   [M]   Ingresar manualmente un ID diferente")
            
            selection = input("\n➤ Selecciona [0-4] o [M]: ").strip()
            
            selected_id = ""
            selected_desc = ""
            
            if selection.lower() == 'm':
                selected_id = input("   Ingresa el ID V3 correcto: ").strip()
                selected_desc = input("   Ingresa la descripción (opcional): ").strip()
            elif selection.isdigit() and int(selection) < len(suggestions):
                sel_obj = suggestions[int(selection)]
                selected_id = sel_obj['v3_item_id']
                selected_desc = sel_obj['v3_description']
            else:
                print("   ⚠️  Selección inválida, saltando...")
                continue
            
            comment = input("\n💬 ¿Por qué es este el correcto? (ej: 'las notas indican material específico'): ").strip()
            
            # Guardar feedback
            manager.add_feedback(
                v2_text=m['v2_description'],
                v3_id=selected_id,
                v3_desc=selected_desc,
                comment=comment or "Corrección manual"
            )
            
            corrected += 1
            print("   ✅ Feedback guardado. El modelo aprenderá de esto.")
        
        elif action == 's':
            print("   ⏭️  Saltado.")
            continue
        
        else:  # Enter o cualquier otra cosa = aceptar
            print("   ✓ Aceptado.")
    
    print("\n" + "="*80)
    print("📊 RESUMEN DEL ENTRENAMIENTO")
    print("="*80)
    print(f"   Total de ítems revisados: {idx + 1}")
    print(f"   Correcciones guardadas: {corrected}")
    print(f"   Base de datos: {len(manager.db.cases)} casos totales")
    print("="*80 + "\n")

if __name__ == "__main__":
    manual_training_loop()
