import sys
import os
import json
from dotenv import load_dotenv
# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.feedback_service import FeedbackManager

# Cargar variables de entorno
load_dotenv()

def test_rag_enhancements():
    print("Iniciando prueba de mejoras RAG...")
    
    # 1. Inicializar FeedbackManager
    fb_manager = FeedbackManager()
    
    # 2. Agregar casos dummy similares
    print("Agregando casos de prueba...")
    v2_base = "Partida de ladrillo hueco 12cm"
    
    # Caso 1: Muy similar
    fb_manager.add_feedback(
        v2_text="Partida de ladrillo hueco 12cm", 
        v3_id="LH-12", 
        v3_desc="Ladrillo Hueco 12cm Standard", 
        comment="Corrección exacta"
    )
    
    # Caso 2: Similar pero con variación
    fb_manager.add_feedback(
        v2_text="Partida de ladrillo hueco 12cm acustico", 
        v3_id="LH-12-A", 
        v3_desc="Ladrillo Hueco 12cm Acústico", 
        comment="Variante acústica"
    )
    
    # Caso 3: Diferente (no debería salir)
    fb_manager.add_feedback(
        v2_text="Ventana de aluminio", 
        v3_id="AL-01", 
        v3_desc="Ventana Alu", 
        comment="Nada que ver"
    )

    # 3. Probar find_similar_cases
    query = "Ladrillo hueco de 12 cms" # Ligeramente diferente
    print(f"\nBuscando precedentes para: '{query}'")
    
    # Usar umbral relajado 0.82
    precedents = fb_manager.find_similar_cases(query, threshold=0.82, top_k=3)
    
    print(f"Encontrados: {len(precedents)}")
    
    if len(precedents) >= 2:
        print("[OK] Se encontraron múltiples precedentes (comportamiento esperado)")
    else:
        print("[WARN] Se esperaba encontrar al menos 2 precedentes")

    for idx, case in enumerate(precedents):
        print(f"  {idx+1}. ID V3: {case.correct_v3_id} | Comentario: {case.user_comment}")
        
    # Limpiar datos de prueba (opcional, o usar un DB temporal)
    # Por ahora solo verificamos la lógica de recuperación

if __name__ == "__main__":
    test_rag_enhancements()
