# Análisis Completo del Sistema BoQ - Mejoras para Producción

## Documento 4: Refinamiento LLM y Generación de Sugerencias

### Estado Actual

El LLM (GPT-4) recibe:
- Ítem V2 con contexto completo
- Top-5 candidatos V3 (embeddings + precedentes históricos)
- Precedentes similares
- Reglas globales

Y debe generar:
- Best match ID
- Top-5 suggestions con scores y reasoning

---

## 4.1 Prompt Engineering

### ✅ Fortalezas

- **Structured Output**: Force JSON schema
- **Temperature 0**: Determinismo
- **Rich Context**: Incluye precedentes y reglas

### ❌ Problemas Identificados

#### P1.1: Prompt Muy Largo y Denso

El prompt actual puede llegar a >3000 tokens con:
- Schema JSON completo
- 5 candidatos con detalles
- 3 precedentes
- 10+ reglas globales
- Instrucciones extensas

**Problema**:
- Caro (~$0.03 USD por 1K input tokens en GPT-4)
- El LLM puede "perderse" en prompts largos
- Lento (más tokens = más latencia)

**Impacto**: 🟡 **ALTO**  
- Costos elevados en producción
- Tiempos lentos

#### P1.2: Sin Chain-of-Thought (CoT)

El prompt pide directamente el resultado sin pedir al LLM que "piense en voz alta".

**Evidencia**: CoT mejora precisión en 20-30% en tareas complejas (Wei et al., 2022).

**Actual**:
```
Responde ÚNICAMENTE con JSON en este formato exacto:
{ "best_match_v3_id": "...", ...}
```

**Debería**:
```
Antes de generar el JSON, analiza paso a paso:
1. ¿Cuál es la naturaleza del ítem V2?
2. ¿Qué candidatos coinciden técnicamente?
3. ¿Los precedentes son aplicables?
Luego genera el JSON.
```

#### P1.3: Score Explanation No se Valida

El LLM genera `score` pero no hay validación de que:
- Sume razonablemente a 1.0 entre todos
- Refleje el reasoning provisto
- Sea consistente con el similarity original

**Problema**: LLM puede dar score=0.95 sin justificación sólida.

#### P1.4: Sin Uso de Few-Shot Examples

El prompt no incluye ejemplos de mapeos buenos vs malos.

**Impacto**: El LLM "adivina" el nivel de detalle esperado en `reasoning`.

### 🎯 Mejoras Propuestas

#### M1.1: Compresión de Prompt

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def build_compressed_prompt(v2_item, candidates, precedents, global_rules):
    \"\"\"
    Versión simplificada del prompt que mantiene lo esencial.
    \"\"\"
    # Simplificar esquema JSON (solo mostrar ejemplo, no schema completo)
    json_example = {
        \"best_match_v3_id\": \"E.CAB.001\",
        \"top_5_suggestions\": [
            {\"v3_item_id\": \"E.CAB.001\", \"score\": 0.92, \"reasoning\": \"Cable specifications match exactly...\"}
        ]
    }
    
    # Limitar candidatos a esenciales
    candidates_brief = \"\\n\".join([
        f\"ID: {c['id']} | {c['desc'][:80]} | Score: {c['score']:.2f}\"
        for c in candidates[:5]
    ])
    
    # Resumir precedentes
    precedents_brief = \"\"
    if precedents:
        precedents_brief = f\"CASOS SIMILARES PASADOS: {len(precedents)} casos encontrados. \"
        precedents_brief += \" | \".join([
            f\"{p.correct_v3_id} (usado en ítem similar)\"
            for p in precedents[:2]  # Solo top 2
        ])
    
    # Top 5 reglas más relevantes (ya filtradas)
    rules_brief = \"\\n\".join([f\"- {r}\" for r in global_rules[:5]])
    
    prompt = f\"\"\"
Mapea el ítem V2 al mejor candidato V3.

ÍTEM V2:
{v2_item['id']}: {v2_item['item_obj'].description}
Unit: {v2_item['item_obj'].unit} | Notes: {v2_item['item_obj'].notes[:100] if v2_item['item_obj'].notes else \"\"}

CANDIDATOS V3:
{candidates_brief}

{precedents_brief}

REGLAS APLICABLES:
{rules_brief}

FORMATO DE RESPUESTA (JSON):
{json.dumps(json_example, indent=2)}

IMPORTANTE:
- Score = Confianza del mapeo (0-1)
- Reasoning = Justificación técnica breve (1-2 líneas)
- Si hay precedente con alta similitud, priorízalo.
\"\"\"
    
    return prompt  # ~700-1000 tokens vs 3000+ original
```

**Beneficios**:
- ✅ -70% tokens = -70% costo
- ✅ -50% latencia
- ✅ LLM más enfocado

**Esfuerzo**: 4 horas  
**ROI**: 🔥 **Muy Alto**

---

#### M1.2: Chain-of-Thought Prompting

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```python
prompt = f\"\"\"
Mapea ítem V2 a V3. PIENSA PASO A PASO:

PASO 1 - CLASIFICACIÓN:
¿Qué tipo de ítem es el V2? (material/equipo/servicio/mano de obra)

PASO 2 - ANÁLISIS DE CANDIDATOS:
De los 5 candidatos, identifica:
- Coincidencias técnicas exactas
- Coincidencias parciales
- Rechazos claros

PASO 3 - VALIDACIÓN DE PRECEDENTES:
¿Los casos históricos son realmente similares? ¿Por qué sí o no?

PASO 4 - APLICACIÓN DE REGLAS:
¿Alguna regla global aplica? ¿Cuál y por qué?

PASO 5 - DECISIÓN FINAL:
Basándote en los pasos anteriores, elige el mejor match y asigna scores.

---

AHORA, realiza el proceso:

[Inserte contexto V2, candidatos, etc.]

RESPUESTA:
Paso 1: [Tu análisis]
Paso 2: [Tu análisis]
Paso 3: [Tu análisis]
Paso 4: [Tu análisis]
Paso 5: [Tu análisis]

JSON FINAL:
{json_example}
\"\"\"
```

**Beneficios**:
- ✅ +20-30% precisión
- ✅ Reasoning más justificado
- ✅ Debugging más fácil (vemos el thinking)

**Desventaja**: +300-500 tokens de output (costo marginal)

**Esfuerzo**: 3 horas  
**ROI**: 🔥 **Enorme**

---

#### M1.3: Score Validation & Calibración

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
def validate_and_calibrate_scores(suggestions: List[MatchSuggestion]) -> List[MatchSuggestion]:
    \"\"\"
    Valida y ajusta scores generados por el LLM.
    \"\"\"
    # 1. Verificar que scores están en rango válido
    for s in suggestions:
        if s.score < 0.0 or s.score > 1.0:
            print(f\"⚠️ Score fuera de rango: {s.score}. Clip ping.\")
            s.score = max(0.0, min(1.0, s.score))
    
    # 2. Verificar que el best match tiene el score más alto
    if suggestions:
        max_score = max(s.score for s in suggestions)
        best_suggestion = suggestions[0]
        
        if best_suggestion.score < max_score:
            print(f\"⚠️ Best match no tiene score máximo. Reordenando.\")
            suggestions.sort(key=lambda x: x.score, reverse=True)
    
    # 3. Normalizar si suman más de 1.0 (opcional)
    total_score = sum(s.score for s in suggestions)
    if total_score > 1.2:  # threshold
        print(f\"⚠️ Scores suman {total_score:.2f}. Normalizando.\")
        factor = 1.0 / total_score
        for s in suggestions:
            s.score *= factor
    
    # 4. Penalizar scores inflados sin reasoning sólido
    for s in suggestions:
        if s.score > 0.9 and len(s.reasoning) < 50:
            print(f\"⚠️ Score alto con reasoning débil. Penalizando.\")
            s.score -= 0.1
    
    return suggestions
```

**Esfuerzo**: 3 horas  
**ROI**: Medio

---

#### M1.4: Few-Shot Examples

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def get_few_shot_examples(technology: str) -> str:
    \"\"\"
    Retorna 2-3 ejemplos de mapeos para guiar al LLM.
    \"\"\"
    examples_pv = \"\"\"
EJEMPLO 1 (MATCH EXACTO):
V2: "Cable de cobre 4x16mm²" | Unit: ml
Candidatos:
1. E.CAB.016 "Cable cobre 4x16mm²" | 0.88
2. E.CAB.025 "Cable aluminio 4x16mm²" | 0.75
3. E.CAB.010 "Cable cobre 4x10mm²" | 0.72
Respuesta:
{
  \"best_match_v3_id\": \"E.CAB.016\",
  \"top_5_suggestions\": [
    {\"v3_item_id\": \"E.CAB.016\", \"score\": 0.95, \"reasoning\": \"Especificaciones idénticas: cobre, 4 hilos, 16mm²\"}
  ]
}

EJEMPLO 2 (MATCH CON REASONING):
V2: "Excavación en terreno compacto" | Unit: m3
Candidatos:
1. C.EXC.010 "Excavación mecánica terreno tipo II" | 0.85
2. C.EXC.005 "Excavación manual" | 0.70
3. C.REM.001 "Remoción escombros" | 0.45
Respuesta:
{
  \"best_match_v3_id\": \"C.EXC.010\",
  \"top_5_suggestions\": [
    {\"v3_item_id\": \"C.EXC.010\", \"score\": 0.90, \"reasoning\": \"Terreno compacto equivale a tipo II. Método mecánico es estándar.\"},
    {\"v3_item_id\": \"C.EXC.005\", \"score\": 0.60, \"reasoning\": \"Posible pero manual es menos común para volúmenes grandes\"}
  ]
}
\"\"\"
    
    if technology == \"PV\":
        return examples_pv
    # ... otros ejemplos para BESS, Wind
    
    return \"\"
```

**Uso en prompt**:

```python
prompt = f\"\"\"
{get_few_shot_examples(technology)}

AHORA, realiza el mapeo para:
V2: {v2_item['description']}
...
\"\"\"
```

**Beneficios**:
- ✅ LLM entiende nivel de detalle esperado
- ✅ Calibra scores adecuadamente
- ✅ Formato consistente

**Esfuerzo**: 6 horas (crear ejemplos para cada tecnología)  
**ROI**: Alto

---

## 4.2 Manejo de Errores y Edge Cases

### ❌ Problemas Identificados

#### P2.1: Sin Fallback para JSON Inválido

Si el LLM retorna JSON malformado, el sistema falla silenciosamente.

```python
except Exception as e:
    print(f\"Error al refinar mapeo: {e}\")
    return ItemMapping(...)  # Vacío
```

#### P2.2: Sin Detección de Respuestas Ambiguas

El LLM puede retornar:
- Scores muy similares (0.89, 0.88, 0.87, 0.86, 0.85)
- Reasoning vago ("Es similar", "Podría servir", "Tal vez")

**Problema**: Alta incertidumbre debería alertar al usuario.

### 🎯 Mejoras Propuestas

#### M2.1: Retry con Self-Healing

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def refine_mapping_with_retry(v2_item, candidates, precedents, max_retries=2):
    \"\"\"LLM call con retry inteligente.\"\"\"
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(...)
            raw_content = response.choices[0].message.content
            
            # Intentar parsear JSON
            data = json.loads(raw_content)
            
            # Validar estructura
            if not data.get(\"best_match_v3_id\") or not data.get(\"top_5_suggestions\"):
                raise ValueError(\"Estructura JSON incompleta\")
            
            # Reconstruir MatchSuggestions
            suggestions = [MatchSuggestion.model_validate(s) for s in data[\"top_5_suggestions\"]]
            
            # Validar scores
            suggestions = validate_and_calibrate_scores(suggestions)
            
            return ItemMapping(
                v2_item_id=v2_item['id'],
                ...
                top_5_suggestions=suggestions
            )
        
        except json.JSONDecodeError as e:
            if attempt < max_retries - 1:
                print(f\"JSON inválido, reintentando... ({attempt + 1}/{max_retries})\")
                
                # Self-healing: pedirle al LLM que corrija
                healing_prompt = f\"\"\"
El siguiente JSON tiene errores de sintaxis:
```
{raw_content}
```

Corrige el JSON y retorna SOLO el JSON válido:
\"\"\"
                response = client.chat.completions.create(
                    model=AZURE_OPENAI_DEPLOYMENT,
                    messages=[{\"role\": \"user\", \"content\": healing_prompt}],
                    temperature=0.0
                )
                raw_content = response.choices[0].message.content
                # Reintentar parseo...
            else:
                raise
    
    # Fallback
    return ItemMapping(v2_item_id=v2_item['id'], top_5_suggestions=[])
```

**Esfuerzo**: 4 horas  
**ROI**: Alto - Robustez crítica

---

#### M2.2: Confidence & Ambiguity Detection

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
def detect_ambiguity(suggestions: List[MatchSuggestion]) -> dict:
    \"\"\"
    Detecta si la respuesta del LLM es ambigua.
    \"\"\"
    if not suggestions:
        return {\"is_ambiguous\": True, \"reason\": \"No suggestions\"}
    
    scores = [s.score for s in suggestions]
    
    # Ambigüedad si scores muy cercanos
    if len(scores) >= 2:
        diff = scores[0] - scores[1]
        if diff < 0.05:  # Top 2 muy similares
            return {
                \"is_ambiguous\": True,
                \"reason\": f\"Top 2 scores muy cercanos: {scores[0]:.3f} vs {scores[1]:.3f}\",
                \"confidence\": \"LOW\",
                \"action\": \"HUMAN_REVIEW\"
            }
    
    # Ambigüedad si reasoning vago
    top_reasoning = suggestions[0].reasoning.lower()
    vague_keywords = [\"similar\", \"podría\", \"tal vez\", \"posiblemente\", \"quizás\"]
    if any(kw in top_reasoning for kw in vague_keywords):
        return {
            \"is_ambiguous\": True,
            \"reason\": \"Reasoning vago\",
            \"confidence\": \"MEDIUM\",
            \"action\": \"REVIEW_RECOMMENDED\"
        }
    
    # Alta confianza
    if scores[0] > 0.90:
        return {
            \"is_ambiguous\": False,
            \"confidence\": \"HIGH\",
            \"action\": \"AUTO_ACCEPT\"
        }
    
    return {
        \"is_ambiguous\": False,
        \"confidence\": \"MEDIUM\",
        \"action\": \"REVIEW_RECOMMENDED\"
    }

# Uso
mapping = refine_mapping_with_llm(...)
ambiguity_check = detect_ambiguity(mapping.top_5_suggestions)

if ambiguity_check[\"is_ambiguous\"]:
    # Marcar para human review prioritario
    mapping.requires_review = True
    mapping.priority = \"HIGH\"
    print(f\"⚠️ Mapeo ambiguo: {ambiguity_check['reason']}\")
```

**Beneficios**:
- ✅ Triaje automático
- ✅ Usuario prioriza reviews críticas
- ✅ Auto-accept de mapeos obvios

**Esfuerzo**: 4 horas  
**ROI**: Alto

---

## 4.3 Optimización de Costos

### Estado Actual

**Costos Estimados** (GPT-4, Enero 2024):
- Input: $0.03 USD / 1K tokens
- Output: $0.06 USD / 1K tokens

**Por ítem V2**:
- Prompt: ~2500 tokens = $0.075
- Response: ~500 tokens = $0.03
- **Total por ítem: ~$0.105**

**Para 1000 ítems V2: ~$105 USD**

### 🎯 Mejoras Propuestas

#### M3.1: Modelo Híbrido (GPT-4 Turbo + GPT-3.5)

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def refine_mapping_smart(v2_item, candidates, precedents, global_rules):
    \"\"\"
    Usa GPT-3.5 para casos simples, GPT-4 para casos complejos.
    \"\"\"
    # Detectar complejidad
    complexity_score = calculate_complexity(v2_item, candidates)
    
    if complexity_score < 0.5:  # Caso simple
        # Usa GPT-3.5 Turbo (10x más barato)
        model = \"gpt-3.5-turbo\"
        print(f\"   Usando GPT-3.5 para caso simple\")
    else:
        # Usa GPT-4 Turbo
        model = \"gpt-4-turbo-preview\"
        print(f\"   Usando GPT-4 para caso complejo\")
    
    response = client.chat.completions.create(model=model, ...)
    ...

def calculate_complexity(v2_item, candidates) -> float:
    \"\"\"
    Estima complejidad del mapeo (0.0-1.0).
    \"\"\"
    complexity = 0.0
    
    # Factor 1: Dispersión de scores de candidatos
    scores = [c['score'] for c in candidates]
    if scores:
        score_std = np.std(scores)
        complexity += score_std  # Alta dispersión = complejo
    
    # Factor 2: Longitud de notas/características
    notes_len = len(v2_item['item_obj'].notes or \"\")
    chars_len = len(\", \".join(v2_item['item_obj'].characteristics or []))
    
    if notes_len > 200 or chars_len > 200:
        complexity += 0.2  # Mucha info = complejo
    
    # Factor 3: Presencia de precedentes
    if not precedents:
        complexity += 0.1  # Sin precedentes = más complejo
    
    return min(1.0, complexity)
```

**Beneficios**:
- ✅ 50-70% de casos pueden usar GPT-3.5
- ✅ Costo total: ~$35-45 USD para 1000 ítems (vs $105)
- ✅ Velocidad similar o mejor

**Esfuerzo**: 5 horas  
**ROI**: 🔥 **Muy Alto**

---

## Resumen de Mejoras - Documento 4

| ID | Mejora | Prioridad | Esfuerzo | ROI | Impact |
|----|--------|-----------|----------|-----|--------|
| M1.1 | Compresión de Prompt | 🟡 Alto | 4h | Muy Alto | -70% costo |
| M1.2 | Chain-of-Thought | 🔴 Crítico | 3h | Enorme | +20-30% precisión |
| M1.3 | Score Validation | 🟢 Medio | 3h | Medio | Scores honestos |
| M1.4 | Few-Shot Examples | 🟡 Alto | 6h | Alto | Mejor calibración |
| M2.1 | Retry + Self-Healing | 🟡 Alto | 4h | Alto | Robustez |
| M2.2 | Ambiguity Detection | 🟢 Medio | 4h | Alto | Triaje inteligente |
| M3.1 | Modelo Híbrido (GPT-4/3.5) | 🟡 Alto | 5h | Muy Alto | -60% costo |

**Total Esfuerzo**: ~29 horas  
**Impacto Estimado**: -65% costo, +25% precisión, +90% robustez

---

*Continúa en Documento 5: Frontend UX y Revisión Humana*
