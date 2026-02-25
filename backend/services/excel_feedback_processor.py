import pandas as pd
import os
import re
from typing import List, Dict, Optional
from models.boq_models import ExcelFeedbackRow, MatchResolution
from services.feedback_service import FeedbackManager
from services.openai_extractor import analyze_feedback_with_ai

class ExcelFeedbackProcessor:
    def __init__(self, feedback_manager: FeedbackManager):
        self.feedback_manager = feedback_manager
        # Columnas actualizadas según el nuevo formato
        self.required_columns = [
            "Capítulo V3", 
            "Subcapítulo V3", 
            "Información Ítem V3", 
            "Corrección de Mapeo Final"
        ]

    def _parse_v3_info(self, text: str) -> Dict[str, Optional[str]]:
        """
        Extrae ID, DESC y UNIT de una celda de Información Ítem V3.
        """
        if not text or not isinstance(text, str):
            return {"id": None, "desc": None, "unit": None}
            
        res: Dict[str, Optional[str]] = {"id": None, "desc": None, "unit": None}
        
        # Regex para extraer campos
        id_match = re.search(r"ID:\s*([^\n\r]+)", text)
        desc_match = re.search(r"DESC:\s*([^\n\r]+)", text)
        unit_match = re.search(r"UNIT:\s*([^|\n\r]+)", text)
        
        if id_match: res["id"] = id_match.group(1).strip()
        if desc_match: res["desc"] = desc_match.group(1).strip()
        if unit_match: res["unit"] = unit_match.group(1).strip()
        
        return res

    def _parse_id_from_suggestion(self, text: str) -> Optional[str]:
        """
        Extrae el ID de una celda de Sugerencia X.
        """
        if not text or not isinstance(text, str):
            return None
        # Buscar el patrón ID: XXXX
        match = re.search(r"ID:\s*([A-Za-z0-9._-]+)", text)
        return match.group(1).strip() if match else None

    def process_excel(self, excel_path: str) -> Dict[str, int]:
        """
        Lee un archivo Excel y procesa el feedback.
        """
        if not os.path.exists(excel_path):
            raise FileNotFoundError(f"No se encontró el archivo: {excel_path}")

        stats = {
            "total_rows": 0,
            "processed": 0,
            "corrections_added": 0,
            "global_rules_added": 0,
            "skipped": 0,
            "skipped_by_missing_v2_id": 0,
            "errors": 0
        }

        try:
            xls = pd.read_excel(excel_path, sheet_name=None)
        except Exception as e:
            raise ValueError(f"Error al leer el Excel: {e}")

        for sheet_name, df in xls.items():
            if sheet_name == 'Global_Feedback_Rules':
                self._process_global_rules(df, stats)
                continue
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
        except Exception as e:
            print(f"     ⚠️ Error en reglas globales: {e}")

    def _process_items_sheet(self, df: pd.DataFrame, stats: Dict[str, int]):
        stats["total_rows"] += len(df)
        
        # Mapeo de columnas
        info_col = next((c for c in df.columns if "información ítem v3" in str(c).lower()), None)
        correction_col = next((c for c in df.columns if "corrección de mapeo final" in str(c).lower()), None)
        
        if not info_col or not correction_col:
            # Reintentar con nombres exactos si el lower-fuzzy falla
            info_col = "Información Ítem V3" if "Información Ítem V3" in df.columns else info_col
            correction_col = "Corrección de Mapeo Final" if "Corrección de Mapeo Final" in df.columns else correction_col

        if not info_col or not correction_col:
            return

        for index, row in df.iterrows():
            try:
                row_data = row.where(pd.notnull(row), None).to_dict()
                
                # Intentar obtener info del ítem origen (V2) con nombres flexibles
                v2_id_col = next((c for c in df.columns if "v2_item_id" in str(c).lower() or "id v2" in str(c).lower()), None)
                v2_desc_col = next((c for c in df.columns if "v2_description" in str(c).lower() or "descripción v2" in str(c).lower()), None)
                v2_chap_col = next((c for c in df.columns if "v2_chapter" in str(c).lower() or "capítulo v2" in str(c).lower()), None)
                v2_sub_col = next((c for c in df.columns if "v2_subchapter" in str(c).lower() or "subcapítulo v2" in str(c).lower()), None)

                # Fallback a parsear la columna de info si no existen columnas separadas
                v2_info = self._parse_v3_info(row_data.get(info_col))
                
                # Riesgo Crítico Saneado: NUNCA usar v2_info["id"] o desc para V2, pues pertenece a V3.
                v2_id = row_data.get(v2_id_col)
                
                if not v2_id:
                    stats["skipped_by_missing_v2_id"] += 1
                    continue

                v2_desc = row_data.get(v2_desc_col)
                if not v2_desc:
                     continue
                     
                v2_unit = v2_info["unit"] # Aquí tal vez también debamos evitarlo, pero no es crítico
                v2_chap = row_data.get(v2_chap_col) or ""
                v2_sub = row_data.get(v2_sub_col) or ""

                raw_feedback = str(row_data.get(correction_col) or "").strip()
                if not raw_feedback:
                    continue

                # Preparar contexto de sugerencias para la IA
                suggestions_ctx = ""
                for i in range(1, 13):
                    sug_col = next((c for c in df.columns if str(c).strip().lower() == f"sugerencia {i}"), None)
                    if sug_col and pd.notna(row_data.get(sug_col)):
                        suggestions_ctx += f"Sugerencia {i}: {row_data[sug_col]}\n"

                # 1. Análisis con IA del feedback en lenguaje natural
                analysis = analyze_feedback_with_ai(raw_feedback, suggestions_ctx)
                
                # 2. Procesar Regla Global si se detecta
                if analysis.is_global_rule and analysis.global_rule_description:
                    self.feedback_manager.add_global_rule(
                        description=analysis.global_rule_description,
                        context_keywords=[v2_desc.split()[0]] if v2_desc else []
                    )
                    stats["global_rules_added"] += 1

                # 3. Guardar Feedback Basado en la Intención de la IA
                if analysis.intent in [MatchResolution.VALIDATE, MatchResolution.CORRECT]:
                    if analysis.suggested_v3_ids:
                        # RECONSTRUCCIÓN DE CONTEXTO RICO PARA SIMILITUD RAG
                        # Debe coincidir con boq_utils.flatten_boq_items
                        rich_context = (
                            f"Capítulo: {v2_chap} | "
                            f"Subcapítulo: {v2_sub} | "
                            f"Ítem: {v2_desc} | "
                            f"Unidad: {v2_unit or ''}"
                        ).strip()

                        import re
                        valid_ids = []
                        for tid in analysis.suggested_v3_ids:
                            tid_clean = str(tid).strip()
                            # Validar topología estructural aproximada (Alfanumérico, puntos, guiones. Sin espacios).
                            if re.match(r'^[\w\.\-]+$', tid_clean) and len(tid_clean) < 40:
                                valid_ids.append(tid_clean)

                        for target_id in valid_ids:
                            self.feedback_manager.add_feedback(
                                v2_text=rich_context,
                                v3_id=target_id,
                                v3_desc="Validado/Corregido por humano (Procesado por IA)",
                                comment=analysis.reasoning,
                                resolution=analysis.intent.value,
                                v2_id=v2_id
                            )
                        stats["corrections_added"] += len(analysis.suggested_v3_ids)
                
                stats["processed"] += 1

            except Exception as e:
                print(f"Error procesando fila {index}: {e}")
                stats["errors"] += 1

