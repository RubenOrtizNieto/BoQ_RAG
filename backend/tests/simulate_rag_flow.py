import os
import sys
import json
import asyncio
from datetime import datetime
from copy import deepcopy

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.boq_models import MappingReport, ItemMapping, MatchSuggestion, BoQItem
from boq.api.main import submit_feedback, FeedbackSubmission, MappingCorrection
from boq.api.auth import fake_users_db
from boq.api.service import job_manager, Job, JobStatus
from services.feedback_service import FeedbackManager
from services.openai_extractor import refine_mapping_with_llm

async def run_simulation():
    print("--- EMPEZANDO SIMULACIÓN DE FEEDBACK RAG ---")
    
    # 1. Crear un trabajo simulado y Reporte Inicial
    job_id = "test_rag_feedback_job"
    
    # Register job in manager
    job_manager.jobs[job_id] = Job(id=job_id, status=JobStatus.COMPLETED)
    
    job_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "boq_extractor_embeddings", "outputs", "jobs", job_id)
    os.makedirs(job_dir, exist_ok=True)
    job_manager.jobs[job_id].result_path = os.path.join(job_dir, "v3_filled_boq_dummy.xlsx")

    # Mock full item
    v2_full = BoQItem(item_number="1.1", description="Tendido de tubería PVC de 110mm en zanja", unit="m")
    
    initial_report = MappingReport(
        project_title="Test RAG",
        mappings=[
            ItemMapping(
                v2_item_id="item_v2_1",
                v2_description="Tendido de tubería PVC de 110mm en zanja",
                v2_full_item=v2_full,
                v2_chapter="Instalaciones",
                v2_subchapter="Saneamiento",
                best_match_v3_id=None,
                top_5_suggestions=[]
            )
        ]
    )
    
    report_path = os.path.join(job_dir, "mapping_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(initial_report.model_dump_json(indent=2))

    print(f"\n[1] Creado reporte inicial en {report_path}")

    # 2. Simular envío desde el Frontend (React)
    feedback_submission = FeedbackSubmission(
        job_id=job_id,
        corrections=[
            MappingCorrection(
                v2_item_id="item_v2_1",
                selected_v3_id="W.SAN.01",
                status="confirmed",
                comment="Siempre que sea PVC de 110mm asignar a W.SAN.01"
            )
        ]
    )
    
    print("\n[2] Simulando llamada POST /feedback/{job_id} desde el Frontend...")
    mock_user = fake_users_db["admin"]
    result = await submit_feedback(job_id=job_id, feedback=feedback_submission, current_user=mock_user)
    print("Resultado API:", result)
    
    # 3. Comprobar que FeedbackManager guardó el contexto rico
    print("\n[3] Verificando FeedbackManager DB...")
    fm = FeedbackManager()
    found = False
    for case in fm.db.cases:
        if case.correct_v3_id == "W.SAN.01" and "Tendido de tubería PVC" in case.v2_source_text:
            print(f"[OK] Precedente guardado con contexto rico: '{case.v2_source_text}'")
            print(f"   Comentario: '{case.user_comment}'")
            found = True
            break
            
    if not found:
        print("[ERROR] No se encontró el precedente en la BD")
        return

    # 4. Simular la llegada de un NUEVO ítem idéntico en el futuro (Pipeline)
    print("\n[4] Simulando un NUEVO pipeline procesando un ítem similar...")
    nuevo_item = {
        "id": "nuevo_v2_2",
        "chapter_desc": "Instalaciones",
        "subchapter_desc": "Red de Saneamiento",
        "text_for_embedding": "Capítulo: Instalaciones | Subcapítulo: Saneamiento | Ítem: Tendido de tubería PVC de 110mm en zanja | Unidad: m",
        "item_obj": BoQItem(item_number="2.1", description="Tendido de tubería PVC de 110mm en zanja", unit="m")
    }
    
    # Buscar casos similares usando el engine (igual que pipeline D.)
    precedents = fm.find_similar_cases(nuevo_item['text_for_embedding'], threshold=0.82)
    print(f"Precedentes encontrados para el nuevo ítem: {len(precedents)}")
    
    if len(precedents) > 0:
        print(f"Usando precedente con comentario: '{precedents[0].user_comment}'")
        
        # Simular refinamiento LLM
        candidates = [
            {"id": "W.OTH.01", "desc": "Zanja generica", "unit": "m", "score": 0.8},
            {"id": "W.SAN.01", "desc": "Tubería saneamiento polivalente", "unit": "m", "score": 0.7}
        ]
        
        print("\n[LLM] Enviando al modelo de IA con el prompt de historia RAG...")
        resultado_llm = refine_mapping_with_llm(
            v2_item_ctx=nuevo_item,
            candidates=candidates,
            precedents=precedents,
            global_rules=[]
        )
        
        print("\n=== RESULTADO LLM ===")
        print(f"Best Match V3: {resultado_llm.best_match_v3_id}")
        print(f"Chain of Thought: {resultado_llm.thought_trace}")
        print(f"Usó match histórico: {resultado_llm.historical_match_used}")
        
    print("\n--- FIN SIMULACIÓN ---")


if __name__ == "__main__":
    asyncio.run(run_simulation())
