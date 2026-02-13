import pandas as pd
import os
from typing import List, Dict, Optional
from models.boq_models import ExcelFeedbackRow, MatchResolution
from services.feedback_service import FeedbackManager

class ExcelFeedbackProcessor:
    def __init__(self, feedback_manager: FeedbackManager):
        self.feedback_manager = feedback_manager
        self.required_columns = [
            "v2_item_id", 
            "v2_description", 
            "ai_suggested_v3_id", 
            "correct_v3_id", 
            "correct_v3_description",
            "reviewer_notes",
            "status"
        ]

    def process_excel(self, excel_path: str) -> Dict[str, int]:
        """
        Lee un archivo Excel (todas las hojas) y procesa el feedback.
        Busca específicamente la columna 'Corrección de mapeo final'.
        """
        if not os.path.exists(excel_path):
            raise FileNotFoundError(f"No se encontró el archivo: {excel_path}")

        stats = {
            "total_rows": 0,
            "processed": 0,
            "corrections_added": 0,
            "global_rules_added": 0,
            "skipped": 0,
            "errors": 0
        }

        # Leer todas las hojas del Excel
        try:
            xls = pd.read_excel(excel_path, sheet_name=None) # Retorna dict {nombre_hoja: DataFrame}
        except Exception as e:
            raise ValueError(f"Error al leer el Excel: {e}")

        print(f"\nProcesando archivo Excel: {len(xls)} hojas encontradas.")

        for sheet_name, df in xls.items():
            # --- 1. Procesar Reglas Globales (solo si la hoja se llama así) ---
            if sheet_name == 'Global_Feedback_Rules':
                print(f"   Procesando Reglas Globales en hoja '{sheet_name}'...")
                self._process_global_rules(df, stats)
                continue

            # --- 2. Procesar Hojas de Subcapítulos/Ítems ---
            print(f"   Procesando hoja '{sheet_name}' ({len(df)} filas)...")
            self._process_items_sheet(df, stats)

        return stats

    def _process_global_rules(self, df: pd.DataFrame, stats: Dict[str, int]):
        try:
            for index, row in df.iterrows():
                if index == 0 and str(row.get('Global_Rule_Description', '')).startswith("EJEMPLO:"):
                    continue 
                
                desc = row.get('Global_Rule_Description')
                if pd.notna(desc) and str(desc).strip():
                    keywords_str = row.get('Applicable_Context_Keywords', '')
                    keywords = [k.strip() for k in str(keywords_str).split(',') if k.strip()]
                    
                    self.feedback_manager.add_global_rule(str(desc).strip(), keywords)
                    stats["global_rules_added"] += 1
                    print(f"     + Regla Global: {str(desc)[:40]}...")
        except Exception as e:
            print(f"     ⚠️ Error en reglas globales: {e}")

    def _process_items_sheet(self, df: pd.DataFrame, stats: Dict[str, int]):
        stats["total_rows"] += len(df)
        
        # Mapeo de columnas flexible pero priorizando la solicitada
        # Buscamos 'Corrección de mapeo final' o 'Final Mapping Correction' etc.
        correction_col = None
        for col in df.columns:
            if "corrección de mapeo final" in str(col).lower():
                correction_col = col
                break
        
        if not correction_col:
            # Si no existe, buscamos las columnas estandar viejos por compatibilidad
            if 'correct_v3_id' in df.columns:
                correction_col = 'correct_v3_id'
            # Si no, asumimos que no hay correcciones en esta hoja (o es solo reporte)
        
        for index, row in df.iterrows():
            try:
                # Normalizar fila
                row_data = row.where(pd.notnull(row), None).to_dict()
                
                # Obtener ID y Descripción de V2 para identificar el caso
                v2_id = row_data.get('v2_item_id')
                v2_desc = row_data.get('v2_description')
                
                if not v2_id or not v2_desc:
                    continue # Fila vacía o encabezado malformado

                has_correction = False
                final_v3_id = None
                final_v3_desc = None
                comment = row_data.get('reviewer_notes') or ""
                resolution = "correct"

                # --- Lógica Avanzada de Parsing de Feedback ---
                
                # 1. Obtener texto de corrección
                raw_correction = ""
                if correction_col and row_data.get(correction_col):
                    raw_correction = str(row_data.get(correction_col)).strip()

                final_v3_id = None
                final_v3_desc = None
                intent = "UNKNOWN" # VALIDATE, CORRECT, IGNORE, UNKNOWN
                
                # 2. Clasificación de Intención y Extracción
                import re
                
                # A. Validación de Sugerencias ("Sugerencia 1 correcta")
                sug_match = re.search(r"Sugerencia\s+(\d+)", raw_correction, re.IGNORECASE)
                if sug_match:
                    sug_idx = int(sug_match.group(1))
                    # Buscar columna de sugerencia (ej: "Sugerencia 1")
                    sug_col_name = f"Sugerencia {sug_idx}"
                    # Intentar buscar columna flexiblemente
                    target_col = next((c for c in df.columns if str(c).strip().lower() == sug_col_name.lower()), None)
                    
                    if target_col and pd.notna(row_data.get(target_col)):
                        # Extraer ID del texto de la sugerencia "[SCORE] \n ID: X \n ..."
                        sug_text = str(row_data.get(target_col))
                        id_match = re.search(r"ID:\s*([A-Za-z0-9._-]+)", sug_text)
                        if id_match:
                            final_v3_id = id_match.group(1)
                            intent = "VALIDATE"
                            comment = f"Validación humana: {raw_correction}. {comment}"
                
                # B. Corrección Explícita (ID directo o "Corresponde con...")
                if not final_v3_id:
                    # Buscar patrones de ID (ej: CIVWOR.ACR_GN_010)
                    # Asumimos formato alfanumérico con puntos/guiones, min 3 chars
                    possible_ids = re.findall(r"\b[A-Za-z]{2,}[._-][A-Za-z0-9._-]+\b", raw_correction)
                    
                    if possible_ids:
                        # Tomar el primer ID encontrado candidato
                        intent = "CORRECT"
                        final_v3_id = possible_ids[0]
                        comment = f"Corrección explícita: {raw_correction}. {comment}"
                    elif " - " in raw_correction: # Formato "ID - Desc"
                         parts = raw_correction.split(" - ", 1)
                         if len(parts[0]) > 3:
                             final_v3_id = parts[0].strip()
                             final_v3_desc = parts[1].strip()
                             intent = "CORRECT"
                
                # C. Descarte / No es ítem
                # Solo verificamos descarte si no hemos encontrado una acción clara
                if intent == "UNKNOWN":
                    ignore_keywords = ["no es un item", "no es un ítem", "título", "titulo", "engloba"] # "general" eliminado por ser ambiguo
                    if any(k in raw_correction.lower() for k in ignore_keywords):
                        intent = "IGNORE"
                        # Aquí podríamos guardar en una lista negra futura
                
                # D. Reglas Globales Implícitas
                rule_keywords = ["regla", "siempre", "todos los casos", "como norma", "criterio"]
                if any(k in raw_correction.lower() for k in rule_keywords):
                    # Promover comentario a posible regla global
                    self.feedback_manager.add_global_rule(
                        description=f"REGLA SUGERIDA: {raw_correction}",
                        context_keywords=[v2_desc.split()[0]] # Keyword simple basada en primer palabra
                    )
                    stats["global_rules_added"] += 1

                # 3. Guardar Feedback Procesado
                if intent in ["VALIDATE", "CORRECT"] and final_v3_id:
                    self.feedback_manager.add_feedback(
                        v2_text=f"{v2_desc} | {row_data.get('v2_unit', '')}", # Contexto enriquecido
                        v3_id=final_v3_id,
                        v3_desc=final_v3_desc or "Descripción extraida de corrección",
                        comment=comment,
                        resolution=MatchResolution.CORRECT
                    )
                    stats["corrections_added"] += 1
                elif intent == "IGNORE":
                    stats["skipped"] += 1
                else:
                    # Si no pudimos clasificar pero hay texto, lo guardamos como comentario genérico si hay SUGERIDO
                    suggested = str(row_data.get('ai_suggested_v3_id') or "").strip()
                    if suggested and raw_correction:
                         self.feedback_manager.add_feedback(
                            v2_text=f"{v2_desc}",
                            v3_id=suggested, # Asumimos que validan el sugerido con comentario, o es ambiguo
                            v3_desc="Validación Ambigua",
                            comment=f"Comentario Humano: {raw_correction}",
                            resolution=MatchResolution.AMBIGUOUS
                        )
                         stats["corrections_added"] += 1
                
                stats["processed"] += 1

            except Exception as e:
                # print(f"Error fila {index}: {e}")
                stats["errors"] += 1
