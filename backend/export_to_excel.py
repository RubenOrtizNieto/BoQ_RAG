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

    # Helper para formatear celda rica
    def format_rich_item(id_val, desc, unit, qty, up, score=None, reason=None, source=None):
        header = f"[{score:.6f}]" if score is not None else ""
        
        # Construir partes
        parts = []
        if header: parts.append(header)
        parts.append(f"ID: {id_val}")
        parts.append(f"DESC: {desc}")
        parts.append(f"UNIT: {unit} | QTY: {qty} | UP: {up}")
        if source: parts.append(f"SOURCE: {source}")
        if reason: parts.append(f"REASON: {reason}")
        
        return "\n".join(parts)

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
            # Datos V2
            v2_full = m.get('v2_full_item') or {}
            v2_rich = format_rich_item(
                id_val=m['v2_item_id'],
                desc=m['v2_description'],
                unit=v2_full.get('unit', ''),
                qty=v2_full.get('quantity', 0),
                up=v2_full.get('unit_price', 0),
                score=None
            )

            # Procesar Top 3 Sugerencias
            suggestions = m.get('top_5_suggestions', [])[:3]
            
            # Inicializar keys para 3 sugerencias
            sug_rich_list = ["", "", ""]
            
            for i, sug in enumerate(suggestions):
                # 1. Info Sugerencia
                v3_full = sug.get('v3_full_item') or {}
                # Obtener ubicación (chapter - sub)
                v3_chap = sug.get('v3_chapter', "")
                v3_sub = sug.get('v3_subchapter', "")
                v3_loc = f"{v3_chap} - {v3_sub}".strip(" -")
                
                main_rich = format_rich_item(
                    id_val=sug['v3_item_id'],
                    desc=sug['v3_description'],
                    unit=v3_full.get('unit', ''),
                    qty=v3_full.get('quantity', 0),
                    up=v3_full.get('unit_price', 0),
                    score=sug['score'],
                    reason=sug['reasoning'],
                    source=sug.get('source', 'LLM')
                )
                if v3_loc: main_rich += f"\nUBIC: {v3_loc}"

                # 2. Elemento Anterior
                prev_text = ""
                if sug.get('prev_item'):
                    p = sug['prev_item']
                    # Intentar obtener ubicación si existe en NeighborContext
                    p_loc = f"{p.get('chapter', '')} - {p.get('subchapter', '')}".strip(" -")
                    prev_text = f"ELEMENTOS CERCANOS\nID: {p['id']}\nDESC: {p['description']}\nUNIT: {p['unit']}"
                    if p_loc: prev_text += f"\nUBIC: {p_loc}"

                # 3. Elemento Posterior
                next_text = ""
                if sug.get('next_item'):
                    n = sug['next_item']
                    n_loc = f"{n.get('chapter', '')} - {n.get('subchapter', '')}".strip(" -")
                    next_text = f"ELEMENTOS CERCANOS POSTERIOR\nID: {n['id']}\nDESC: {n['description']}\nUNIT: {n['unit']}"
                    if n_loc: next_text += f"\nUBIC: {n_loc}"

                # Combinar en Mega Celda
                parts = [main_rich]
                if prev_text:
                    parts.append("-----------")
                    parts.append(prev_text)
                if next_text:
                    parts.append("\n" + next_text) # Salto de línea extra visual
                
                sug_rich_list[i] = "\n".join(parts)

            row = {
                "v2_item_rich": v2_rich,
                "v2_chapter": m.get('v2_chapter', ""),
                "v2_subchapter": m.get('v2_subchapter', ""),
                "ai_suggestion_1_rich": sug_rich_list[0],
                "ai_suggestion_2_rich": sug_rich_list[1],
                "ai_suggestion_3_rich": sug_rich_list[2],
                "correct_v3_id": "", # (Para varios destinos, formato: W.1; W.2)
                "correct_v3_description": "", # Para completar por el revisor
                "reviewer_notes": "", # Para comentarios
                "resolution_type": "pending" # correct, incorrect, context_missing, complex_case
            }
            rows.append(row)

        # Crear DataFrame para Hoja de Feedback Global
        df_global = pd.DataFrame(columns=["Global_Rule_Description", "Applicable_Context_Keywords"])
        df_global.loc[0] = ["EJEMPLO: Si la unidad es m3 y menciona 'hormigón', mapear siempre a Capítulo 03", "hormigón, m3"]
        
        # Crear directorio si no existe
        os.makedirs(os.path.dirname(EXCEL_OUTPUT_PATH), exist_ok=True)
        
        # Guardar Excel con múltiples hojas (una por subcapítulo + globales)
        with pd.ExcelWriter(EXCEL_OUTPUT_PATH, engine='openpyxl') as writer:
            
            # 1. Agrupar por Subcapítulo
            full_df = pd.DataFrame(rows)
            # Manejar casos sin subcapítulo
            if 'v2_subchapter' not in full_df.columns:
                 full_df['v2_subchapter'] = "Sin Subcapítulo"
            
            full_df['v2_subchapter'] = full_df['v2_subchapter'].fillna("Sin Subcapítulo").replace("", "Sin Subcapítulo")
            
            subchapters = full_df['v2_subchapter'].unique()
            print(f"   📂 Dividiendo en {len(subchapters)} hojas de subcapítulos...")

            for sub_name in subchapters:
                sub_df = full_df[full_df['v2_subchapter'] == sub_name]
                
                # Limpiar nombre de hoja
                safe_name = str(sub_name)[:30].replace("/", "-").replace("\\", "-").replace("?", "").replace("*", "").replace("[", "").replace("]", "").replace(":", "")
                if safe_name in writer.book.sheetnames:
                    safe_name = f"{safe_name[:28]}_{len(writer.book.sheetnames)}"

                sub_df.to_excel(writer, index=False, sheet_name=safe_name)
                
                # Ajustar ancho de columnas y estilos
                worksheet = writer.sheets[safe_name]
                
                # Configurar anchos y ajuste de texto (Wrap Text)
                # from openpyxl.utils import get_column_letter (No necesario si usamos literales)
                
                column_widths = {
                    'A': 50, # v2_item_rich
                    'B': 20, # v2_chapter
                    'C': 20, # v2_subchapter
                    'D': 60, # ai_suggestion_1_rich (Mega Celda)
                    'E': 60, # ai_suggestion_2_rich (Mega Celda)
                    'F': 60, # ai_suggestion_3_rich (Mega Celda)
                    'G': 15, # correct_id
                    'H': 40, # correct_desc
                    'I': 30, # notes
                    'J': 15  # resolution
                }

                for col_name, width in column_widths.items():
                    worksheet.column_dimensions[col_name].width = width

                # Aplicar Wrap Text a todas las celdas
                for row in worksheet.iter_rows():
                    for cell in row:
                        cell.alignment = cell.alignment.copy(wrap_text=True, vertical='top')
            
            # 2. Hoja de Reglas Globales
            df_global.to_excel(writer, index=False, sheet_name='Global_Feedback_Rules')
            global_sheet = writer.sheets['Global_Feedback_Rules']
            global_sheet.column_dimensions['A'].width = 80
            global_sheet.column_dimensions['B'].width = 40

        print("\n" + "="*80)
        print("📊 REPORTE AVANZADO EXPORTADO A EXCEL (Multi-Hoja + Celdas Ricas)")
        print("="*80)
        print(f"   Archivo: {EXCEL_OUTPUT_PATH}")
        print(f"   Total ítems: {len(rows)}")
        print(f"   Total hojas: {len(subchapters) + 1}")
        print("\n   Instrucciones para el revisor:")
        print("   1. Navega por las hojas de cada SUB-CAPÍTULO.")
        print("   2. Revisa los mapeos V2 -> V3.")
        print("   3. Si es INCORRECTO, llena correct_v3_id/desc (Para varios destinos, usa formato: W.1; W.2).")
        print("   4. Pestaña 'Global_Feedback_Rules': Agrega reglas generales.")
        print("   5. Guarda y ejecuta 'python import_feedback_from_excel.py'.")
        print("="*80 + "\n")

    except Exception as e:
        print(f"❌ Error al exportar: {e}")

if __name__ == "__main__":
    export_report_to_excel()
