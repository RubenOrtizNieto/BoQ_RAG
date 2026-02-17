from typing import List, Dict
from models.boq_models import BoQ, BoQChapter, BoQSubchapter, BoQItem

def merge_boq_structures(master_boq: BoQ, partial_boq: BoQ) -> BoQ:
    """
    Fusiona un BoQ parcial en el BoQ maestro.
    """
    if not master_boq.project_name and partial_boq.project_name:
        master_boq.project_name = partial_boq.project_name

    for p_chap in partial_boq.chapters:
        m_chap = next((c for c in master_boq.chapters if c.chapter_number == p_chap.chapter_number), None)
        
        if not m_chap:
            master_boq.chapters.append(p_chap)
        else:
            for p_sub in p_chap.subchapters:
                m_sub = next((s for s in m_chap.subchapters if s.subchapter_number == p_sub.subchapter_number), None)
                
                if not m_sub:
                    m_chap.subchapters.append(p_sub)
                else:
                    m_sub.items.extend(p_sub.items)
    return master_boq

def flatten_boq_items(boq: BoQ) -> List[Dict]:
    """
    Convierte la jerarquía en una lista plana inyectando contexto rico (Notas + Características).
    """
    flat_items = []
    for chap in boq.chapters:
        for sub in chap.subchapters:
            for item in sub.items:
                # INTEGRACIÓN DE NOTAS Y CARACTERÍSTICAS EN EL TEXTO SEMÁNTICO
                notes_text = f" | Notas: {item.notes}" if item.notes else ""
                chars_text = f" | Caracteristicas: {', '.join(item.characteristics)}" if item.characteristics else ""
                
                # Este texto "enriquecido" es el que se vectorizará
                context_text = (
                    f"Capítulo: {chap.description} | "
                    f"Subcapítulo: {sub.description} | "
                    f"Ítem: {item.description} | "
                    f"Unidad: {item.unit}"
                    f"{notes_text}{chars_text}"
                )
                
                flat_items.append({
                    "id": item.item_number,
                    "text_for_embedding": context_text,
                    "item_obj": item,
                    "chapter_desc": chap.description,
                    "subchapter_desc": sub.description
                })
    return flat_items
