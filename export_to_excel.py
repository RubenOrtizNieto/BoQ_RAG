import json
import os
import pandas as pd
from models.boq_models import MappingReport

REPORT_PATH = "boq_extractor_embeddings/outputs/extractions/final_mapping_report.json"
EXCEL_OUTPUT_PATH = "Data/report_for_review.xlsx"

def export_report_to_excel():
    """
    Lee el reporte JSON y lo exporta a Excel para facilitar la revisión humana.
    Incluye contexto espacial y hoja de reglas globales.
    """
    if not os.path.exists(REPORT_PATH):
        print("❌ No se encontró reporte de mapeo.")
        print("   Ejecuta primero 'python boq_pipeline.py' para generar el reporte.")
        return

    try:
        with open(REPORT_PATH, 'r', encoding="utf-8") as f:
            report_data = json.load(f)
            
        mappings = report_data.get('mappings', [])
        
        if not mappings:
            print("⚠️ El reporte está vacío.")
            return

        # Preparar datos para DataFrame
        rows = []
        for m in mappings:
            best_match_id = m.get('best_match_v3_id')
            best_match_desc = ""
            best_match_score = 0.0
            
            # Contexto de Vecindad
            v3_prev_item = ""
            v3_next_item = ""
            
            # Buscar descripción del best match en sugerencias
            if m.get('top_5_suggestions'):
                for sug in m['top_5_suggestions']:
                    if sug['v3_item_id'] == best_match_id:
                        best_match_desc = sug['v3_description']
                        best_match_score = sug['score']
                        
                        # Extraer contexto espacial
                        if sug.get('prev_item'):
                            v3_prev_item = f"[{sug['prev_item']['id']}] {sug['prev_item']['description']}"
                        if sug.get('next_item'):
                            v3_next_item = f"[{sug['next_item']['id']}] {sug['next_item']['description']}"
                        break
            
            row = {
                "v2_item_id": m['v2_item_id'],
                "v2_description": m['v2_description'],
                "ai_suggested_v3_id": best_match_id,
                "ai_suggested_v3_desc": best_match_desc,
                "confidence_score": best_match_score,
                "v3_prev_item_context": v3_prev_item, # NUEVO: Contexto espacial
                "v3_next_item_context": v3_next_item, # NUEVO: Contexto espacial
                "correct_v3_id": "", # Para completar por el revisor
                "correct_v3_description": "", # Para completar por el revisor
                "reviewer_notes": "", # Para comentarios
                "resolution_type": "pending" # correct, incorrect, context_missing, complex_case
            }
            rows.append(row)

        df_mappings = pd.DataFrame(rows)
        
        # Crear DataFrame para Hoja de Feedback Global
        df_global = pd.DataFrame(columns=["Global_Rule_Description", "Applicable_Context_Keywords"])
        # Agregar fila de ejemplo
        df_global.loc[0] = ["EJEMPLO: Si la unidad es m3 y menciona 'hormigón', mapear siempre a Capítulo 03", "hormigón, m3"]
        
        # Crear directorio si no existe
        os.makedirs(os.path.dirname(EXCEL_OUTPUT_PATH), exist_ok=True)
        
        # Guardar Excel con múltiples hojas
        with pd.ExcelWriter(EXCEL_OUTPUT_PATH, engine='openpyxl') as writer:
            df_mappings.to_excel(writer, index=False, sheet_name='Item_Review')
            df_global.to_excel(writer, index=False, sheet_name='Global_Feedback_Rules')
            
            # Ajustar ancho de columnas Item_Review
            worksheet = writer.sheets['Item_Review']
            worksheet.column_dimensions['A'].width = 15 # v2_id
            worksheet.column_dimensions['B'].width = 50 # v2_desc
            worksheet.column_dimensions['C'].width = 15 # suggested_id
            worksheet.column_dimensions['D'].width = 50 # suggested_desc
            worksheet.column_dimensions['E'].width = 10 # score
            worksheet.column_dimensions['F'].width = 40 # prev_item
            worksheet.column_dimensions['G'].width = 40 # next_item
            worksheet.column_dimensions['H'].width = 15 # correct_id
            worksheet.column_dimensions['I'].width = 50 # correct_desc
            worksheet.column_dimensions['J'].width = 40 # notes
            worksheet.column_dimensions['K'].width = 15 # resolution
            
            # Ajustar ancho columnas Global
            global_sheet = writer.sheets['Global_Feedback_Rules']
            global_sheet.column_dimensions['A'].width = 80
            global_sheet.column_dimensions['B'].width = 40

        print("\n" + "="*80)
        print("📊 REPORTE AVANZADO EXPORTADO A EXCEL")
        print("="*80)
        print(f"   Archivo: {EXCEL_OUTPUT_PATH}")
        print(f"   Total ítems: {len(rows)}")
        print("\n   Instrucciones para el revisor:")
        print("   1. Pestaña 'Item_Review': Revisa los mapeos.")
        print("      - Usa 'v3_prev_item' y 'v3_next_item' para ver si encaja en el bloque.")
        print("      - Si es INCORRECTO, llena correct_v3_id/desc.")
        print("      - Selecciona 'resolution_type' (incorrect, context_missing, etc).")
        print("   2. Pestaña 'Global_Feedback_Rules': Agrega reglas generales que la IA deba aprender.")
        print("      - Ej: 'Nunca mapear X a Y', 'Priorizar unidad sobre descripción en Z'.")
        print("   3. Guarda y ejecuta 'python import_feedback_from_excel.py'.")
        print("="*80 + "\n")

    except Exception as e:
        print(f"❌ Error al exportar: {e}")

if __name__ == "__main__":
    export_report_to_excel()
