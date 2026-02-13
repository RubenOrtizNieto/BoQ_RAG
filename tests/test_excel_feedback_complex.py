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
    
    def add_feedback(self, v2_text, v3_id, v3_desc, comment, resolution):
        self.added_feedback.append({
            "v2_text": v2_text,
            "v3_id": v3_id,
            "v3_desc": v3_desc,
            "comment": comment,
            "resolution": resolution
        })
        print(f"   [MOCK DB] Feedback Guardado: {v3_id} ({resolution})")

    def add_global_rule(self, description, context_keywords):
        self.added_rules.append({
            "description": description,
            "keywords": context_keywords
        })
        print(f"   [MOCK DB] Regla Global Guardada: {description}")

def test_complex_excel_feedback():
    print("Iniciando prueba de procesamiento Excel complejo...")
    
    # 1. Crear DataFrame simulando el Excel del usuario
    data = {
        # Columnas estándar
        "v2_item_id": ["2.1", "2.2", "2.3"],
        "v2_description": [
            "Complete road execution", 
            "Clearing and Grubbing", 
            "Excavation including transport"
        ],
        "v2_unit": ["Lump Sum", "m2", "m3"],
        "ai_suggested_v3_id": ["CIVWOR.ACR_GN_010", "CIVWOR.IRO_EW_010", "W.CIVWOR.INR.EA.693"],
        
        # Columnas de Sugerencias (Simuladas)
        "Sugerencia 1": [
            "[0.830838] \nID: CIVWOR.ACR_GN_010\nDESC: Existing public road...", 
            "[0.914758] \nID: CIVWOR.IRO_EW_010\nDESC: Clearing and Grubbing...",
            ""
        ],
        "Sugerencia 2": [
             "[0.820309] \nID: CIVWOR.ACR_GN_020\nDESC: Public Road intersection...",
             "[0.793621] \nID: CIVWOR.CPC_EW_010\nDESC: Clearing and Grubbing...",
             ""
        ],

        # Columna de Corrección (Feedback Humano)
        "Corrección de Mapeo Final": [
            # Caso 1: Regla General / Ninguna opción (IGNORE implícito o regla)
            "Ninguna de las opciones sugeridas. Este es un item general... Como regla general, este tiem se corresponde con el CIVWOR.ACR_GN_030...",
            
            # Caso 2: Validación de Sugerencia + Regla
            "Sugerencia 1 correcta. El resto no... Sería necesario implementar una regla para que...",
            
            # Caso 3: No es un ítem (IGNORE)
            "Este no es un item como tal, es el nombre que engloba..."
        ]
    }
    
    df = pd.DataFrame(data)
    
    # 2. Inicializar Procesador con Mock
    mock_mgr = MockFeedbackManager()
    processor = ExcelFeedbackProcessor(mock_mgr)
    
    # 3. Procesar DataFrame directamente (bypass de lectura de archivo para el test)
    # Usamos _process_items_sheet directamente
    stats = {
        "total_rows": 0, "processed": 0, "corrections_added": 0, 
        "global_rules_added": 0, "skipped": 0, "errors": 0
    }
    
    print("\nProcesando hoja simulada...")
    processor._process_items_sheet(df, stats)
    
    # 4. Verificaciones
    print("\n--- Resultados de Verificación ---")
    
    # Verificar Caso 1: Regla Global detectada y Corrección Explícita
    # El texto menciona "se corresponde con el CIVWOR.ACR_GN_030" -> Debería capturar ese ID
    case1 = next((f for f in mock_mgr.added_feedback if f['v3_id'] == 'CIVWOR.ACR_GN_030'), None)
    if case1:
        print("[OK] Caso 1 (Texto Complejo): ID CIVWOR.ACR_GN_030 extraído correctamente.")
        print(f"     Comentario: {case1['comment'][:50]}...")
    else:
        print("[FAIL] Caso 1: No se extrajo el ID CIVWOR.ACR_GN_030 del texto largo.")

    # Verificar Regla Global del Caso 1
    rule1 = next((r for r in mock_mgr.added_rules if "regla general" in r['description'].lower()), None)
    if rule1:
        print("[OK] Regla Global 1 detectada.")
    else:
        print("[FAIL] Regla Global 1 NO detectada.")

    # Verificar Caso 2: Validación de Sugerencia 1
    # Sugerencia 1 tiene ID: CIVWOR.IRO_EW_010
    case2 = next((f for f in mock_mgr.added_feedback if f['v3_id'] == 'CIVWOR.IRO_EW_010'), None)
    if case2 and case2['resolution'] == MatchResolution.CORRECT: # Ojo: VALIDATE -> CORRECT en db
        print("[OK] Caso 2 (Sugerencia 1): ID CIVWOR.IRO_EW_010 validado correctamente.")
    else:
        print(f"[FAIL] Caso 2: Fallo en validación de sugerencia. Feedback: {mock_mgr.added_feedback}")

    # Verificar Caso 3: Ignore
    # No debería haber feedback para el item 2.3
    case3 = next((f for f in mock_mgr.added_feedback if "Excavation" in f['v2_text']), None)
    if not case3:
        print("[OK] Caso 3 (No es item): Correctamente ignorado (no guardado en DB).")
    else:
        print("[FAIL] Caso 3: Se guardó feedback erróneamente.")

    print(f"\nEstadísticas Finales: {stats}")

if __name__ == "__main__":
    test_complex_excel_feedback()
