import sys
import os
import pandas as pd
# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.excel_feedback_processor import ExcelFeedbackProcessor
from services.feedback_service import FeedbackManager
from models.boq_models import MatchResolution

# Mock del FeedbackManager para no escribir en disco real
class MockFeedbackManager(FeedbackManager):
    def __init__(self):
        self.added_feedback = []
        self.added_rules = []
    
    def add_feedback(self, v2_text, v3_id, v3_desc, comment, resolution=None):
        self.added_feedback.append({
            "v2_text": v2_text,
            "v3_id": v3_id,
            "v3_desc": v3_desc,
            "comment": comment,
            "resolution": resolution
        })
        print(f"   [MOCK DB] Feedback Guardado: {v3_id}")

    def add_global_rule(self, description, context_keywords):
        self.added_rules.append({
            "description": description,
            "keywords": context_keywords
        })
        print(f"   [MOCK DB] Regla Global Guardada: {description}")

def test_complex_excel_feedback():
    print("Iniciando prueba de procesamiento Excel complejo con formato V3...")
    
    # Datos de Sugerencia Ejemplo
    sug_1_content = """[0.830838] 
ID: CIVWOR.ACR_GN_010
DESC: Existing public road improvements including upgrades according to road survey
UNIT: Lump Sum | QTY: 1.0 | UP: 119040.0
UBIC: 3 - 3.1
REASON: Similar al anterior..."""

    # 1. Crear DataFrame con el nuevo formato
    data = {
        "Capítulo V3": ["2", "2", "2"],
        "Subcapítulo V3": ["2.1", "2.1", "2.1"],
        "Información Ítem V3": [
            "ID: W.CIVWOR.INR.GF.643\nDESC: Complete road execution according to Project requirements, including furnish of all required material and works execution\nUNIT: Lump Sum | QTY: 0.0\nPRICE: 0.0 | TOTAL: 0.0",
            "ID: W.CIVWOR.INR.GF.644\nDESC: Clearing and Grubbing...\nUNIT: m2 | QTY: 100\nPRICE: 10.0 | TOTAL: 1000.0",
            "ID: W.CIVWOR.INR.GF.645\nDESC: Excavation...\nUNIT: m3 | QTY: 50\nPRICE: 20.0 | TOTAL: 1000.0"
        ],
        "Sugerencia 1": [
            sug_1_content, 
            "ID: SUG.V3.CORRECT\nDESC: Correct Suggestion",
            ""
        ],
        "Sugerencia 2": ["", "", ""],
        "Corrección de Mapeo Final": [
            # Caso 1: Texto largo con ID explícito al final (W. o alfanumérico)
            "Ninguna de las opciones sugeridas. Este es un item general... Como regla general, este tiem se corresponde con el CIVWOR.ACR_GN_030 del v2.0...",
            
            # Caso 2: Validación de Sugerencia 1
            "Sugerencia 1 correcta.",
            
            # Caso 3: Descarte (aunque el feedback se guarda, se registra el comentario)
            "Este no es un ítem como tal."
        ]
    }
    
    df = pd.DataFrame(data)
    
    # 2. Inicializar Procesador con Mock
    mock_mgr = MockFeedbackManager()
    processor = ExcelFeedbackProcessor(mock_mgr)
    
    # 3. Procesar
    stats = {
        "total_rows": 0, "processed": 0, "corrections_added": 0, 
        "global_rules_added": 0, "skipped": 0, "errors": 0
    }
    
    print("\nProcesando hoja simulada con formato nuevo...")
    processor._process_items_sheet(df, stats)
    
    # 4. Verificaciones
    print("\n--- Resultados de Verificación ---")
    
    # Verificar Caso 1: ID extraído del texto largo
    case1 = next((f for f in mock_mgr.added_feedback if f['v3_id'] == 'CIVWOR.ACR_GN_030'), None)
    if case1:
        print("[OK] Caso 1: ID CIVWOR.ACR_GN_030 extraído correctamente del comentario.")
        print(f"     Contexto V2 procesado: {case1['v2_text']}")
    else:
        print(f"[FAIL] Caso 1: No se extrajo el ID. Feedback found: {mock_mgr.added_feedback}")

    # Verificar Regla Global en Caso 1
    rule1 = next((r for r in mock_mgr.added_rules if "regla general" in r['description'].lower()), None)
    if rule1:
        print("[OK] Regla Global detectada correctamente.")

    # Verificar Caso 2: Validación de Sugerencia 1 (ID: SUG.V3.CORRECT)
    case2 = next((f for f in mock_mgr.added_feedback if f['v3_id'] == 'SUG.V3.CORRECT'), None)
    if case2:
        print("[OK] Caso 2: Sugerencia 1 validada correctamente.")
    else:
        print(f"[FAIL] Caso 2: Fallo en validación de sugerencia. {mock_mgr.added_feedback}")

    print(f"\nEstadísticas Finales: {stats}\n")

if __name__ == "__main__":
    test_complex_excel_feedback()
