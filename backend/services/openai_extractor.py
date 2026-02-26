import json
from typing import List, Optional
from openai import AzureOpenAI
from models.boq_models import BoQ, ItemMapping, MatchSuggestion, FeedbackCase, NeighborContext, FeedbackAnalysis, MatchResolution
from config.settings import (
    AZURE_OPENAI_ENDPOINT,
    AZURE_OPENAI_KEY,
    AZURE_OPENAI_DEPLOYMENT,
    AZURE_OPENAI_API_VERSION,
    ENABLE_FEW_SHOT_PROMPTS
)
from services.model_router import get_model_deployment
from services.few_shot_examples import EXTRACTION_FEW_SHOT_EXAMPLES, MAPPING_FEW_SHOT_EXAMPLES

client = AzureOpenAI(
    api_key=AZURE_OPENAI_KEY,
    api_version=AZURE_OPENAI_API_VERSION,
    azure_endpoint=AZURE_OPENAI_ENDPOINT
)

def extract_partial_boq(text_chunk: str, previous_chapter: Optional[str] = None, previous_subchapter: Optional[str] = None) -> BoQ:
    """
    Extrae información de BoQ de un fragmento de texto usando Azure OpenAI.
    Mantiene el contexto si se proveen el capítulo y subcapítulo del chunk anterior.
    """
    prompt_examples = ""
    if ENABLE_FEW_SHOT_PROMPTS:
        prompt_examples = f"\nEJEMPLOS DE EXTRACCIÓN:\n{EXTRACTION_FEW_SHOT_EXAMPLES}\n"

    context_injection = ""
    if previous_chapter or previous_subchapter:
        context_injection = f"""
CONTEXTO PREVIO (Último capítulo procesado en el bloque anterior):
- Capítulo Anterior: {previous_chapter or "Ninguno"}
- Subcapítulo Anterior: {previous_subchapter or "Ninguno"}
"""

    prompt = f"""
Eres un experto Quantity Surveyor. Extrae los datos de este fragmento de presupuesto (BoQ) a JSON estructurado.

{context_injection}
{prompt_examples}

REGLAS IMPORTANTES (ALINEACIÓN V2 -> V3):
- Respeta la jerarquía dimensional: Capítulos -> Subcapítulos -> Ítems. Todos los ítems deben tener un padre.
- **Mantenimiento de Contexto / Páginas Cortadas:** Si el fragmento de texto comienza directamente con ítems sin un título de Capítulo explícito o evidente, ESTOS ÍTEMS DEBEN ASIGNARSE EXACTAMENTE al Capítulo y Subcapítulo reportados en el CONTEXTO PREVIO. JAMÁS inventes "Continuación" ni omitas ítems. Si no hay contexto previo, agrúpalos como puedas.
- **Ignorar Páginas Descriptivas**: Es muy común que las primeras páginas del PDF contengan carátulas, textos legales, introducciones o resúmenes globales sin ítems accionables. Si detectas que el texto actual NO contiene partidas presupuestarias reales, devuelve un JSON con la lista de `chapters` vacía ([]). NO inventes ítems basándote en la introducción.
- **Normalización de Unidades**: ESTRICTAMENTE convierte las unidades a los estándares del catálogo V3:
  * "ud", "und", "unidad", "pieza", "pza" -> Convertir a "Each"
  * "ml", "metro lineal", "m." -> Convertir a "m"
  * "pa" -> Convertir a "Sum"
  * Dimensiones puras: "m2", "m3", "kg", "t", "h" (Mantener idénticas)
ESQUEMA JSON ESPERADO:
{
  "extraction_logic": "Breve explicación de qué sección del BoQ estás procesando y qué criterios usas para separar características.",
  ... (resto del esquema BoQ)
}

REGLA DE CARACTERÍSTICAS (EXTRICTA):
Separa la descripción principal del ítem de sus especificaciones técnicas detalladas. 
Extrae a la lista 'characteristics' elementos como: 
- Dimensiones (ej: 40x40cm, 1x6mm2)
- Datos Eléctricos (Tensiones: 230V, Medida: 1.5kV, Potencia: 550Wp)
- Materiales (ej: PVC, Acero Inox, Aluminio AL6005-T5, Cobre)
- Certificaciones/Normas (ej: IP65, CPR, Tier 1)
- Colores o Marcas específicas.
NO dejes estos datos técnicos enterrados en la 'description' si puedes separarlos. La 'description' debe quedar como la acción o el objeto base, y 'characteristics' como sus adjetivos técnicos.

{json.dumps(BoQ.model_json_schema(), indent=2)}

TEXTO A PROCESAR (Formato Markdown):
{text_chunk}

Devuelve ÚNICAMENTE el JSON estructurado, empezando por el campo 'extraction_logic'.
"""
    
    try:
        response = client.chat.completions.create(
            model=get_model_deployment("extraction"),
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

def decompose_composite_query(text: str) -> List[str]:
    """
    Descompone un ítem complejo V2 en múltiples sub-queries atómicas (sólo materiales base/tareas).
    Ejemplo: 'Suministro de Ladrillo caravista y Mortero especial' -> ['Ladrillo caravista', 'Mortero especial']
    Si el LLM determina que es atómico o muy corto, devuelve una lista de un solo elemento [texto_original].
    """
    prompt = f"""
Eres un motor de inyección de RAG. Tu trabajo es descomponer, si es necesario, una partida de presupuesto compuesta en sub-elementos atómicos (físicos).
No inventes nada; solo separa los sujetos lógicos. Si la frase describe una sola cosa, de un solo material, devuélvela tal cual en la lista.

TEXTO V2 ORIGINAL:
"{text}"

Devuelve EXCLUSIVAMENTE un JSON en este formato:
{{
    "sub_queries": ["material 1", "material 2"]
}}
"""
    try:
        response = client.chat.completions.create(
            model=get_model_deployment("analysis"),
            messages=[
                {"role": "system", "content": "Devuelves únicamente JSON estructurado."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )
        data = json.loads(response.choices[0].message.content)
        queries = data.get("sub_queries", [])
        if not queries:
            return [text.strip()]
        return queries
    except Exception as e:
        print(f"Error al descomponer query: {e}")
        return [text.strip()]

def compress_candidate_info(c: dict) -> str:
    """Helper to compress candidate string representation."""
    desc = c['desc']
    if len(desc) > 80:
        desc = desc[:40] + "..." + desc[-35:]
    
    sem_score = c.get('components', {}).get('dense_sim', c['score'])
    lex_score = c.get('components', {}).get('norm_bm25', 0.0)
    score_str = f"{{Total:{c['score']:.2f}|Sem:{sem_score:.2f}|Lex:{lex_score:.2f}}}"
    prev_str = f" <Prev:{c['prev_item']['id']}>" if c.get('prev_item') else ""
    next_str = f" <Next:{c['next_item']['id']}>" if c.get('next_item') else ""
    
    # Extra context only if short
    extra = ""
    if c.get('item_obj'):
        notes = c['item_obj'].notes or ""
        chars = ",".join(c['item_obj'].characteristics or [])
        if notes or chars:
            extra_content = f"{notes} {chars}".strip()
            if len(extra_content) > 30:
                extra_content = extra_content[:27] + "..."
            extra = f" [{extra_content}]"

    return f"[{c['id']}] {desc} ({c['unit']}) {score_str}{extra}{prev_str}{next_str}"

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
            # We enforce that the LLM pays close attention to the user_comment
            prec_strs.append(
                f"- [Ítem Origen Validado]: '{p.v2_source_text[:120]}...'\n"
                f"  -> [Mapeo Correcto Confirmado]: ID {p.correct_v3_id} ({p.correct_v3_description}).\n"
                f"  -> [Comentario / Regla del Usuario]: {p.user_comment}"
            )
        history_block = "\n".join(prec_strs)
        history_context = f"""
*** MEMORIA RAG: PRECEDENTES HISTÓRICOS CONFIRMADOS ***
El usuario ha corregido manualmente ítems idénticos o estructuralmente muy similares en el pasado.
Aquí está el historial de correcciones:

{history_block}

**INSTRUCCIÓN CRÍTICA:** Debes analizar los precedentes anteriores. Si el ítem actual V2 es conceptualmente igual al origen validado, DEBES APLICAR EL MISMO MAPEO AL ID V3 SUGERIDO POR EL USUARIO y seguir estrictamente su "Comentario / Regla". Si hay un precedente directo, asígnale un "score" de más de 0.95 y descarta las inferencias automáticas iniciales.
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
        candidates_desc_list.append(compress_candidate_info(c))

    candidates_str = "\n".join(candidates_desc_list)

    mapping_examples = ""
    if ENABLE_FEW_SHOT_PROMPTS:
        mapping_examples = f"\nEJEMPLOS DE MAPEO Y RAZONAMIENTO:\n{MAPPING_FEW_SHOT_EXAMPLES}\n"

    prompt = f"""
Eres un auditor técnico senior especializado en Bills of Quantities. Tu tarea es mapear un ítem de una versión Legacy (V2) a la versión maestra actual (V3).

ESTRATEGIA DE RAZONAMIENTO (Chain-of-Thought):
1. **ANALIZA V2**: Entiende qué es el ítem, su unidad y sus características.
2. **ANALIZA EL CONTEXTO ESPACIAL**: Mira los ítems "Prev" y "Next". ¿Son del mismo oficio (ej. eléctrico) o diferente (ej. fontanería)? Esto es CRÍTICO para desambiguar descripciones genéricas como "Zanja" o "Tubería".
3. **PUNTAJE LÉXICO VS SEMÁNTICO**: Revisa el desglose de "Lex: X" vs "Sem: Y" en los candidatos. Si el puntaje "Lex" es sorprendentemente alto en comparación con otros, significa que hay coincidencia exacta de números y palabras técnicas (ej. "1x4mm" vs "1x6mm"). Utiliza esto para desambiguar unidades numéricas donde la semántica pura suele equivocarse.
4. **REVISA REGLAS Y PRECEDENTES**: Si hay una Regla Global o un Precedente Histórico que aplique, TIENEN PRIORIDAD TOTAL.
5. **DECIDE**: Elige el candidato que mejor encaje técnica y contextualmente.

{mapping_examples}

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
1. **PRECEDENTE HISTÓRICO / REGLA**: Si existe un precedente en la MEMORIA RAG aplicable, este DEBE SER EL SELECCIONADO y el score debe ser > 0.95. Explica en el 'reasoning' que estás aplicando la regla del usuario.
2. **Coincidencia Semántica y Técnica**: Descripción y Unidad coinciden.
3. **Contexto Espacial**: Si los vecinos confirman el oficio -> Aumenta confianza (+0.1-0.2). Si contradicen -> Reduce confianza o descarta.

**REGLA CRÍTICA DE RESULTADOS**: ES COMPLETAMENTE OBLIGATORIO que devuelvas EXACTAMENTE TODOS LOS CANDIDATOS PROVISTOS en el array `top_5_suggestions`. Aunque tengas un grado de certeza del 100% sobre el ganador, NO RECORTES LA LISTA. Evalúa brevemente por qué rechazas a los perdedores.

Responde ÚNICAMENTE con JSON en este formato exacto:
{{
    "thought_trace": "Tu razonamiento paso a paso aquí (Obligatorio)...",
    "best_match_destinations": [
        {{"v3_id": "ID ganador 1", "assigned_absolute_quantity": null}},
        {{"v3_id": "ID ganador N", "assigned_absolute_quantity": null}}
    ],
    "global_rule_applied": true/false (solo si seguiste una de las *** REGLAS GLOBALES DE FEEDBACK ***),
    "top_5_suggestions": [
        {{
            "v3_item_id": "id",
            "v3_description": "La descripción original LIMPIA del candidato, sin el ID, sin la Unidad, sin scores ni etiquetas <Prev/Next>",
            "reasoning": "explicación detallada justificando la elección de este rango o explicando por qué se descarta frente al ganador."
        }}
    ]
}}
"""

    try:
        response = client.chat.completions.create(
            model=get_model_deployment("mapping"),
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
        included_ids = set()
        
        for s in result.get("top_5_suggestions", []):
            item_id = s.get('v3_item_id')
            if not item_id:
                continue
                
            original_cand = candidates_lookup.get(item_id)
            
            # Crear MatchSuggestion, priorizando la descripción original completa sobre la truncada que devuelve el LLM
            v3_desc_full = original_cand['desc'] if original_cand and 'desc' in original_cand else s.get('v3_description', '')
            
            ms = MatchSuggestion(
                v3_item_id=item_id,
                v3_description=v3_desc_full,
                v3_full_item=original_cand.get('item_obj') if original_cand else None, # Inyectar objeto completo
                v3_chapter=original_cand.get('chapter', "") if original_cand else "",
                v3_subchapter=original_cand.get('subchapter', "") if original_cand else "",
                score=original_cand.get('score', 0.0) if original_cand else 0.0,
                score_components=original_cand.get('components') if original_cand else None,
                reasoning=s.get('reasoning', ''),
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
            included_ids.add(item_id)
            
        # NUEVO: FALLBACK DE SEGURIDAD
        # Garantizar que se muestren absolutamente todos los candidatos provistos originalmente
        # Por si el LLM decide desobedecer la directiva estricta de "NO RECORTES LA LISTA"
        for cand in candidates:
            if cand['id'] not in included_ids:
                ms = MatchSuggestion(
                    v3_item_id=cand['id'],
                    v3_description=cand['desc'],
                    v3_full_item=cand.get('item_obj'),
                    v3_chapter=cand.get('chapter', ""),
                    v3_subchapter=cand.get('subchapter', ""),
                    score=cand.get('score', 0.0),
                    score_components=cand.get('components'),
                    reasoning="[Fallback Vectorial] El modelo de IA omitió analizar este candidato debido a su baja relevancia comparativa. Se restaura para revisión manual.",
                    source="Vector"
                )
                
                # Restaurar vecinos
                if cand.get('prev_item'):
                    prev_data = cand['prev_item']
                    ms.prev_item = NeighborContext(
                        id=prev_data['id'], description=prev_data['description'],
                        unit=prev_data['unit'], chapter=prev_data.get('chapter', ""),
                        subchapter=prev_data.get('subchapter', "")
                    )
                if cand.get('next_item'):
                    next_data = cand['next_item']
                    ms.next_item = NeighborContext(
                        id=next_data['id'], description=next_data['description'],
                        unit=next_data['unit'], chapter=next_data.get('chapter', ""),
                        subchapter=next_data.get('subchapter', "")
                    )
                suggestions.append(ms)
        
        return ItemMapping(
            v2_item_id=v2_item_ctx['id'],
            v2_description=v2_item_ctx['item_obj'].description,
            v2_full_item=v2_item_ctx.get('item_obj'), # Inyectar objeto completo V2
            v2_chapter=v2_item_ctx.get('chapter_desc', ""),
            v2_subchapter=v2_item_ctx.get('subchapter_desc', ""),
            best_match_destinations=result.get("best_match_destinations", []),
            historical_match_used=(len(precedents) > 0),
            global_rule_used=result.get("global_rule_applied", False),
            top_5_suggestions=suggestions,
            thought_trace=result.get("thought_trace") # Capturar el razonamiento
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
   - `correct`: Si el humano proporciona IDs diferentes o corrige el mapeo (ej: "Deberían ser W.22.1 y X.11.2", "Es el código 1.2.3").
   - `ignore`: Si el humano dice que no sabe, pide ignorar el ítem o el comentario es irrelevante para el mapeo.
2. **IDs V3**: Lista de IDs de los ítems que el humano menciona o valida.
3. **Razonamiento**: Breve explicación de por qué el humano tomó esa decisión.
4. **Regla Global**: ¿El comentario implica una norma que debe aplicarse siempre? (ej: "Siempre que diga conducto, usar X").

CONTEXTO DE SUGERENCIAS PREVIAS (Para ayudar a identificar a qué se refiere):
{suggestions_context}

TEXTO DEL HUMANO:
"{user_text}"

Responde ÚNICAMENTE con JSON en este formato:
{{
    "intent": "validate" | "correct" | "ignore",
    "suggested_v3_ids": ["ID1", "ID2"],
    "reasoning": "justificación extraída",
    "is_global_rule": true/false,
    "global_rule_description": "descripción de la regla si aplica"
}}
"""

    try:
        response = client.chat.completions.create(
            model=get_model_deployment("analysis"),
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
            data['intent'] = MatchResolution.CORRECT if data.get('suggested_v3_ids') else MatchResolution.IGNORE

        return FeedbackAnalysis.model_validate(data)
    
    except Exception as e:
        print(f"Error al analizar feedback con IA: {e}")
        return FeedbackAnalysis(
            intent=MatchResolution.IGNORE,
            reasoning=f"Error en análisis IA: {str(e)}"
        )
