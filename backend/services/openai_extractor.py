import json
from typing import List, Optional
from openai import AzureOpenAI
from models.boq_models import BoQ, ItemMapping, MatchSuggestion, FeedbackCase, NeighborContext, FeedbackAnalysis, MatchResolution
from config.settings import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_KEY,
    AZURE_OPENAI_DEPLOYMENT,
    AZURE_OPENAI_API_VERSION
)

client = AzureOpenAI(
    api_key=AZURE_OPENAI_KEY,
    api_version=AZURE_OPENAI_API_VERSION,
    azure_endpoint=AZURE_OPENAI_ENDPOINT
)

def extract_partial_boq(text_chunk: str) -> BoQ:
    """
    Extrae información de BoQ de un fragmento de texto usando Azure OpenAI.
    """
    prompt = f"""
Eres un experto Quantity Surveyor. Extrae los datos de este fragmento de presupuesto (BoQ) a JSON estructurado.

REGLAS IMPORTANTES:
- Respeta la estructura jerárquica: Capítulos -> Subcapítulos -> Ítems
- NO inventes datos que no estén en el texto
- Extrae TODAS las notas y características mencionadas
- Si un campo no está disponible, usa valores por defecto razonables

ESQUEMA JSON ESPERADO:
{json.dumps(BoQ.model_json_schema(), indent=2)}

TEXTO A PROCESAR:
{text_chunk}

Devuelve ÚNICAMENTE el JSON estructurado, sin explicaciones adicionales.
"""
    
    try:
        response = client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=[
                {"role": "system", "content": "Eres un asistente que devuelve únicamente JSON válido."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )
        
        data = json.loads(response.choices[0].message.content)
        return BoQ.model_validate(data)
    
    except Exception as e:
        print(f"Error al procesar chunk: {e}")
        return BoQ(project_name="Error en Extracción", chapters=[])

def refine_mapping_with_llm(
    v2_item_ctx: dict,
    candidates: List[dict],
    precedents: List[FeedbackCase] = [],
    global_rules: List[str] = []
) -> ItemMapping:
    """
    Usa Azure OpenAI para refinar el mapeo entre un ítem V2 y los candidatos V3.
    Prioriza precedentes históricos si existen e incorpora reglas globales.
    """
    
    # Construir contexto de memoria histórica (Múltiples casos)
    history_context = "NO HAY PRECEDENTES HISTÓRICOS."
    if precedents:
        prec_strs = []
        for p in precedents:
            prec_strs.append(
                f"- Caso Similar: '{p.v2_source_text[:100]}...' -> Se eligió ID {p.correct_v3_id} ({p.correct_v3_description}). Razón: {p.user_comment}"
            )
        history_block = "\n".join(prec_strs)
        history_context = f"""
*** MEMORIA HISTÓRICA (CASOS SIMILARES) ***
Hemos encontrado correcciones humanas pasadas en ítems parecidos:
{history_block}
INSTRUCCIÓN: Analiza estos precedentes. Si el ítem actual V2 comparte la misma naturaleza del problema, APLICA LA MISMA LÓGICA DE CORRECCIÓN.
"""

    # Construir contexto de reglas globales
    rules_context = ""
    # Filtrar reglas irrelevantes basadas en keywords del contexto si es posible
    # Por ahora pasamos todas, pero el prompt pedirá solo aplicar las relevantes
    if global_rules:
        rules_str = "\n".join([f"- {r}" for r in global_rules])
        rules_context = f"""
*** REGLAS GLOBALES DE FEEDBACK ***
Aplica las siguientes reglas SI Y SOLO SI el contexto lo justifica (palabras clave coincidentes):
{rules_str}
"""

    # Formatear candidatos con contexto espacial
    candidates_desc_list = []
    candidates_lookup = {c['id']: c for c in candidates}
    
    for c in candidates:
        prev_str = f" [Prev: {c['prev_item']['id']}]" if c.get('prev_item') else ""
        next_str = f" [Next: {c['next_item']['id']}]" if c.get('next_item') else ""
        spatial_ctx = f"{prev_str}{next_str}"
        
        # Extraer notas y características si existen en el objeto
        notes = c.get('item_obj').notes if c.get('item_obj') else ""
        chars = ", ".join(c.get('item_obj').characteristics) if c.get('item_obj') and c.get('item_obj').characteristics else ""
        extra_ctx = f" | Notas: {notes} | Caract: {chars}" if notes or chars else ""

        candidates_desc_list.append(
            f"ID: {c['id']} | Desc: {c['desc']} | Unit: {c['unit']}{extra_ctx} | Score: {c['score']:.4f} | Origen: {c.get('source', 'Vector')}{spatial_ctx}"
        )

    candidates_str = "\n".join(candidates_desc_list)

    prompt = f"""
Eres un auditor técnico senior especializado en Bills of Quantities. Tu tarea es mapear un ítem de una versión Legacy (V2) a la versión maestra actual (V3).

{history_context}
{rules_context}

ÍTEM ORIGEN (V2):
- ID: {v2_item_ctx['id']}
- Contexto Completo: {v2_item_ctx['text_for_embedding']}
  (Este contexto incluye Capítulo, Subcapítulo, Descripción, Unidad, Notas y Características)

CANDIDATOS V3 DISPONIBLES (Con contexto de vecindad [Prev/Next] para ubicarlos espacialmente):
{candidates_str}

CRITERIOS DE CÁLCULO DE CONFIANZA (Score):
Para calcular el score (0.0 a 1.0), DEBES evaluar holísticamente:
1. **PRECEDENTE HISTÓRICO**: Si existe un caso similar y aplica al contexto actual, úsalo como guía principal. El score debe ser alto (>0.9).
2. **Coincidencia Semántica y Técnica**: Descripción, Notas y Características.
3. **Contexto Espacial**: Si los vecinos coinciden, aumenta la confianza.
4. **Reglas Globales**: Si una regla aplica por palabras clave, síguela estrictamente.

Responde ÚNICAMENTE con JSON en este formato exacto:
{{
    "best_match_v3_id": "id del mejor match",
    "global_rule_applied": true/false (solo si seguiste una de las *** REGLAS GLOBALES DE FEEDBACK ***),
    "top_5_suggestions": [
        {{
            "v3_item_id": "id",
            "v3_description": "descripción debe coincidir exactamente con el candidato",
            "score": 0.95,
            "reasoning": "explicación detallada justificando el score. Si usas un precedente, explica POR QUÉ aplica a este caso."
        }}
    ]
}}
"""

    try:
        response = client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=[
                {"role": "system", "content": "Devuelves únicamente JSON válido, sin explicaciones adicionales."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        
        # Reconstruir MatchSuggestions preservando el contexto espacial original y agregando el objeto completo
        suggestions = []
        for s in result.get("top_5_suggestions", []):
            original_cand = candidates_lookup.get(s['v3_item_id'])
            
            # Crear MatchSuggestion
            ms = MatchSuggestion(
                v3_item_id=s['v3_item_id'],
                v3_description=s['v3_description'],
                v3_full_item=original_cand.get('item_obj') if original_cand else None, # Inyectar objeto completo
                v3_chapter=original_cand.get('chapter', "") if original_cand else "",
                v3_subchapter=original_cand.get('subchapter', "") if original_cand else "",
                score=s['score'],
                reasoning=s['reasoning'],
                source="LLM"
            )
            
            # Reintegrar contexto espacial perdido en el roundtrip del JSON
            if original_cand:
                if original_cand.get('prev_item'):
                    # Convertir dict a NeighborContext incluyendo ubicación si existe (el dict original puede no tenerlo explícito, se asume mismo cap/sub si no se dice lo contrario o se deja vacío)
                    prev_data = original_cand['prev_item']
                    # Intentar inferir ubicación del vecino si es posible (por ahora dejamos vacío o pasamos lo que haya)
                    ms.prev_item = NeighborContext(
                        id=prev_data['id'],
                        description=prev_data['description'],
                        unit=prev_data['unit'],
                        chapter=prev_data.get('chapter', ""), # Si existiera en el futuro
                        subchapter=prev_data.get('subchapter', "")
                    )
                if original_cand.get('next_item'):
                    next_data = original_cand['next_item']
                    ms.next_item = NeighborContext(
                        id=next_data['id'],
                        description=next_data['description'],
                        unit=next_data['unit'],
                        chapter=next_data.get('chapter', ""),
                        subchapter=next_data.get('subchapter', "")
                    )
            
            suggestions.append(ms)
        
        return ItemMapping(
            v2_item_id=v2_item_ctx['id'],
            v2_description=v2_item_ctx['item_obj'].description,
            v2_full_item=v2_item_ctx.get('item_obj'), # Inyectar objeto completo V2
            v2_chapter=v2_item_ctx.get('chapter_desc', ""),
            v2_subchapter=v2_item_ctx.get('subchapter_desc', ""),
            best_match_v3_id=result.get("best_match_v3_id"),
            historical_match_used=(len(precedents) > 0),
            global_rule_used=result.get("global_rule_applied", False),
            top_5_suggestions=suggestions
        )
    
    except Exception as e:
        print(f"Error al refinar mapeo: {e}")
        return ItemMapping(
            v2_item_id=v2_item_ctx['id'],
            v2_description="Error en procesamiento",
            v2_full_item=v2_item_ctx.get('item_obj'), # Mantener objeto original incluso en error
            top_5_suggestions=[]
        )
def analyze_feedback_with_ai(user_text: str, suggestions_context: str = "") -> FeedbackAnalysis:
    """
    Usa Azure OpenAI para analizar un comentario de feedback en lenguaje natural.
    Extrae la intención (CORRECT/VALIDATE/IGNORE), el ID de destino y si es una regla global.
    """
    prompt = f"""
Eres un experto en auditoría de presupuestos. Tu tarea es analizar el feedback de un humano sobre un mapeo de ítems.
El humano responde en lenguaje natural y no estructurado.

IDENTIFICA:
1. **Intención**:
   - `validate`: Si el humano acepta una de las sugerencias (ej: "Ok la 1", "Sugerencia 3 es correcta", "Vale la de pintura").
   - `correct`: Si el humano proporciona un ID diferente o corrige el mapeo (ej: "Debería ser W.22.1", "Es el código 1.2.3").
   - `ignore`: Si el humano dice que no sabe, pide ignorar el ítem o el comentario es irrelevante para el mapeo.
2. **ID V3**: El ID del ítem que el humano menciona o valida.
3. **Razonamiento**: Breve explicación de por qué el humano tomó esa decisión.
4. **Regla Global**: ¿El comentario implica una norma que debe aplicarse siempre? (ej: "Siempre que diga conducto, usar X").

CONTEXTO DE SUGERENCIAS PREVIAS (Para ayudar a identificar a qué se refiere):
{suggestions_context}

TEXTO DEL HUMANO:
"{user_text}"

Responde ÚNICAMENTE con JSON en este formato:
{{
    "intent": "validate" | "correct" | "ignore",
    "suggested_v3_id": "ID exacto si lo hay",
    "reasoning": "justificación extraída",
    "is_global_rule": true/false,
    "global_rule_description": "descripción de la regla si aplica"
}}
"""

    try:
        response = client.chat.completions.create(
            model=AZURE_OPENAI_DEPLOYMENT,
            messages=[
                {"role": "system", "content": "Devuelves únicamente JSON estructurado."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )
        
        data = json.loads(response.choices[0].message.content)
        # Asegurar que el intent sea un valor válido del enum
        try:
            data['intent'] = MatchResolution(data['intent'].lower())
        except:
            data['intent'] = MatchResolution.CORRECT if data.get('suggested_v3_id') else MatchResolution.IGNORE

        return FeedbackAnalysis.model_validate(data)
    
    except Exception as e:
        print(f"Error al analizar feedback con IA: {e}")
        return FeedbackAnalysis(
            intent=MatchResolution.IGNORE,
            reasoning=f"Error en análisis IA: {str(e)}"
        )
