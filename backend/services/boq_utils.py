from typing import List, Dict
from models.boq_models import BoQ, BoQChapter, BoQSubchapter, BoQItem

def match_entity(e1, e2):
    """
    Match two entities (chapter or subchapter) based on both number and description.
    Fallback to description match if number is missing.
    """
    n1 = getattr(e1, 'chapter_number', getattr(e1, 'subchapter_number', '')).strip()
    n2 = getattr(e2, 'chapter_number', getattr(e2, 'subchapter_number', '')).strip()
    desc1 = getattr(e1, 'description', '').strip().lower()
    desc2 = getattr(e2, 'description', '').strip().lower()
    
    # 1. Si ambos tienen el mismo número no numérico o válido
    if n1 and n2 and n1 == n2:
        # Si además tienen descripciones y no se parecen en nada, NO es la misma entidad
        # (Para evitar que un Cap 8 mal numerado como "1" se mezcle con el Cap "1" real)
        if desc1 and desc2 and desc1 != desc2:
            if desc1 not in desc2 and desc2 not in desc1:
                return False
        return True
    
    # 2. Si las descripciones son idénticas, asume que es el mismo aunque falte un número
    if desc1 and desc2 and desc1 == desc2:
        return True
        
    return False


def merge_boq_structures(master_boq: BoQ, partial_boq: BoQ) -> BoQ:
    """
    Fusiona un BoQ parcial en el BoQ maestro.
    """
    if not master_boq.project_name and partial_boq.project_name:
        master_boq.project_name = partial_boq.project_name

    # Si por alguna razón de paginación el partial_boq viene sin capítulos 
    # pero el LLM devolvió items sueltos u otra estructura anómala, 
    # (aunque Pydantic lo filtrará, esto es un fallback defensivo).
    if not partial_boq.chapters:
        return master_boq

    for p_chap in partial_boq.chapters:
        m_chap = next((c for c in master_boq.chapters if match_entity(c, p_chap)), None)
        
        if not m_chap:
            # Si el backend detectó un "Continuación" que coincida en nombre o en número, lo anexamos nuevo
            master_boq.chapters.append(p_chap)
        else:
            for p_sub in p_chap.subchapters:
                m_sub = next((s for s in m_chap.subchapters if match_entity(s, p_sub)), None)
                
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

def process_suffix_variants(boq: BoQ) -> BoQ:
    """
    Procesa ítems con sufijos (ej: 1.1_1) y consolida sus características en el ítem base (1.1).
    Regla:
    - Base: 1.1
    - Variante: 1.1_1
    - Acción: Mover (descripción variante + características variante) -> Base.characteristics
    """
    for chap in boq.chapters:
        for sub in chap.subchapters:
            # Identificar bases y variantes en este subcapítulo
            base_items = {item.item_number: item for item in sub.items if "_" not in item.item_number}
            variant_items = [item for item in sub.items if "_" in item.item_number]
            
            for var in variant_items:
                # Extraer base code (ej: 1.1_1 -> 1.1)
                base_code = var.item_number.split("_")[0]
                
                if base_code in base_items:
                    base_item = base_items[base_code]
                    
                    # Construir texto de característica desde la variante
                    # Usamos la descripción de la variante como característica distintiva
                    distinctive_feature = var.description
                    if var.characteristics:
                         distinctive_feature += f" ({', '.join(var.characteristics)})"
                    
                    # Añadir al base
                    base_item.characteristics.append(f"[Variante {var.item_number}] {distinctive_feature}")
            
            # (Opcional) ¿Eliminamos las variantes del BoQ final o las dejamos?
            # Por ahora las mantenemos para no perder trazabilidad, pero el base ya está enriquecido.
            
    return boq
