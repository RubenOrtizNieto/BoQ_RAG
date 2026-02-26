# =============================================================================
# FEW-SHOT EXAMPLES FOR BOQ EXTRACTION AND MAPPING
# =============================================================================
# This file contains the few-shot examples injected into the LLM prompts.
# Used by: services/openai_extractor.py
# =============================================================================

EXTRACTION_FEW_SHOT_EXAMPLES = """
EJEMPLO 1 (Instalación Fotovoltaica):
TEXTO:
"Capítulo 3: Instalación DC.
3.1 Modulo solar fotovoltaico monocristalino de 550Wp, marca Tier 1. Incluye conectores MC4. (Ud: 2400)
3.2 Estructura soporte de aluminio anodizado para cubierta inclinada, disposición coplanar. (kWp: 1320)
Nota: La estructura debe resistir vientos de hasta 150 km/h."

JSON SALIDA:
{
  "project_name": "Extracción Parcial",
  "chapters": [
    {
      "description": "Instalación DC",
      "items": [
        {
          "id": "3.1",
          "description": "Modulo solar fotovoltaico monocristalino de 550Wp, marca Tier 1. Incluye conectores MC4.",
          "unit": "Ud",
          "quantity": 2400.0,
          "characteristics": ["monocristalino", "550Wp", "Tier 1", "conectores MC4"]
        },
        {
          "id": "3.2",
          "description": "Estructura soporte de aluminio anodizado para cubierta inclinada, disposición coplanar.",
          "unit": "kWp",
          "quantity": 1320.0,
          "notes": "La estructura debe resistir vientos de hasta 150 km/h.",
          "characteristics": ["aluminio anodizado", "cubierta inclinada", "coplanar"]
        }
      ]
    }
  ]
}

EJEMPLO 2 (Obra Civil):
TEXTO:
"1. MOVIMIENTO DE TIERRAS
1.1 Excavación en zanjas para cimentación, en terreno de consistencia dura, incluso carga y transporte a vertedero. m3
1.2 Relleno y compactación de zanjas con material seleccionado de la propia excavación. m3"

JSON SALIDA:
{
  "project_name": "Extracción Parcial",
  "chapters": [
    {
      "description": "MOVIMIENTO DE TIERRAS",
      "items": [
        {
          "id": "1.1",
          "description": "Excavación en zanjas para cimentación, en terreno de consistencia dura, incluso carga y transporte a vertedero.",
          "unit": "m3",
          "quantity": null,
          "characteristics": ["terreno duro", "carga y transporte"]
        },
        {
          "id": "1.2",
          "description": "Relleno y compactación de zanjas con material seleccionado de la propia excavación.",
          "unit": "m3",
          "quantity": null,
          "characteristics": ["material seleccionado", "propia excavación"]
        }
      ]
    }
  ]
}

EJEMPLO 3 (Markdown ruidoso con tablas):
TEXTO:
"| Item | Description | Unit | Qty |
| :--- | :--- | :--- | :--- |
| 5.1 | Suministro de conductor de cobre unipolar de 1x6 mm2 tipo H1Z2Z2-K, tensión 1,5kV DC, color rojo. | m | 500 |
| | Nota: El cable debe disponer de certificación CPR. | | |
| 5.2 | Estructura de aluminio AL6005-T5 para 10 paneles en 2 filas. Tornillería inox A2. | ud | 2 |"

JSON SALIDA:
{
  "project_name": "Extracción Parcial",
  "chapters": [
    {
      "description": "CAPÍTULO DETECTADO",
      "items": [
        {
          "id": "5.1",
          "description": "Suministro de conductor de cobre unipolar de 1x6 mm2 tipo H1Z2Z2-K, tensión 1,5kV DC, color rojo.",
          "unit": "m",
          "quantity": 500.0,
          "notes": "El cable debe disponer de certificación CPR.",
          "characteristics": ["1x6 mm2", "H1Z2Z2-K", "1,5kV DC", "color rojo", "certificación CPR"]
        },
        {
          "id": "5.2",
          "description": "Estructura de aluminio AL6005-T5 para 10 paneles en 2 filas. Tornillería inox A2.",
          "unit": "Each",
          "quantity": 2.0,
          "characteristics": ["aluminio AL6005-T5", "2 filas", "Tornillería inox A2"]
        }
      ]
    }
  ]
}
"""

MAPPING_FEW_SHOT_EXAMPLES = """
EJEMPLO 1 (Match Correcto de Alta Confianza con CoT):
ÍTEM V2: "Cable solar 6mm2 H1Z2Z2-K, rojo/negro" (Ud: m)
CANDIDATO V3: "Cable DC 6mm2 unifilar doble aislamiento 1,5kV" (Ud: m) [Score: 0.92] [Prev: V3.12.4] [Next: V3.12.6]
DECISIÓN JSON:
{
    "thought_trace": "1. ANALISIS V2: 'Cable solar 6mm2 H1Z2Z2-K' es un cable específico para fotovoltaica, doble aislamiento, libre de halógenos.\n2. ANALISIS V3: El candidato 'Cable DC 6mm2 unifilar doble aislamiento 1,5kV' describe exactamente lo mismo técnicamente (H1Z2Z2-K cumple 1,5kV DC).\n3. CONTEXTO: Las unidades coinciden (m). Los vecinos (V3.12.4 y V3.12.6) son componentes del mismo sistema DC, lo que refuerza la ubicación.\n4. REGLAS: No hay reglas globales que fuercen otro cambio.\n5. CONCLUSIÓN: Match perfecto técnico y contextual.",
    "best_match_v3_id": "V3.12.5",
    "global_rule_applied": false,
    "top_5_suggestions": [
        {
            "v3_item_id": "V3.12.5",
            "v3_description": "Cable DC 6mm2 unifilar doble aislamiento 1,5kV",
            "score": 0.98,
            "reasoning": "La especificación H1Z2Z2-K corresponde al estándar de cable solar DC de doble aislamiento (1,5kV). Coincidencia técnica exacta + contexto espacial correcto."
        }
    ]
}

EJEMPLO 2 (Resolución de Ambigüedad usando Contexto Espacial):
ÍTEM V2: "Zanja 40x80" (Ud: m)
CONTEXTO VECINOS V2: Prev="Cable MT 12/20kV", Next="Cinta de señalización"
CANDIDATO A (V3.05.2): "Excavación en zanja para tubería de agua" (Ud: m3) [Score: 0.85] [Prev: Tubería PVC]
CANDIDATO B (V3.09.1): "Zanja para canalización eléctrica Media Tensión" (Ud: m) [Score: 0.82] [Prev: Cable MT Al]
DECISIÓN JSON:
{
    "thought_trace": "1. ANALISIS V2: 'Zanja 40x80' es genérico. La unidad es 'm'.\n2. CONTEXTO VECINOS: El ítem anterior es 'Cable MT' y el siguiente 'Cinta señalización'. Esto indica claramente una obra eléctrica, NO hidráulica.\n3. EVALUACIÓN CANDIDATOS: El Candidato A es para 'tubería de agua' y unidad 'm3' (DISCREPANCIA). El Candidato B es para 'Media Tensión' y unidad 'm' (COINCIDENCIA).\n4. DECISIÓN: Aunque el score vectorial inicial de A era mayor, el contexto espacial (vecinos) confirma que B es el correcto.\n5. CONCLUSIÓN: Seleccionar B por contexto espacial.",
    "best_match_v3_id": "V3.09.1",
    "global_rule_applied": false,
    "top_5_suggestions": [
        {
            "v3_item_id": "V3.09.1",
            "v3_description": "Zanja para canalización eléctrica Media Tensión",
            "score": 0.95,
            "reasoning": "El contexto de los ítems vecinos (Cable MT) confirma que esta zanja es eléctrica, no hidráulica. Coincide unidad (m)."
        },
        {
            "v3_item_id": "V3.05.2",
            "v3_description": "Excavación en zanja para tubería de agua",
            "score": 0.20,
            "reasoning": "Descartado por contexto espacial: los vecinos indican instalación eléctrica, no fontanería."
        }
    ]
}

EJEMPLO 3 (Aplicación de Regla Global):
ÍTEM V2: "Tubo corrugado 32mm" (Ud: m)
CANDIDATO V3: "Tubo PVC serie ligera 32mm" (Ud: m)
REGLA GLOBAL: "Para tubo corrugado en exteriores, usar siempre serie PESADA"
DECISIÓN JSON:
{
    "thought_trace": "1. ANALISIS: El ítem es 'Tubo corrugado 32mm'.\n2. MATCH: El candidato V3 sugiere 'serie ligera'.\n3. REGLA: Existe una regla global activa: 'Para tubo corrugado en exteriores, usar siempre serie PESADA'.\n4. APLICACIÓN: Debo buscar/sugerir la serie pesada o, si no está entre los candidatos, anotar la corrección basada en la regla.\n5. CONCLUSIÓN: Aplicar regla global.",
    "best_match_v3_id": null,
    "global_rule_applied": true,
    "top_5_suggestions": [
        {
            "v3_item_id": "V3.XX.X", 
            "v3_description": "Tubo corrugado serie PESADA (Sugerido por Regla)",
            "score": 1.0,
            "reasoning": "Regla Global aplicada: Se fuerza el uso de serie PESADA para exteriores segun normativa del proyecto."
        }
    ]
}
"""
