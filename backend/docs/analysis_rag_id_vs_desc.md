# Análisis del Sistema RAG: Almacenamiento y Recuperación de Precedentes

## 1. Estado Actual de la Implementación (Diagnóstico)

Tras un análisis detenido del código fuente, he detectado que existe una discrepancia entre cómo crees que funciona el sistema y cómo está implementado realmente bajo el capó. 

Actualmente, **el sistema RAG NO utiliza el identificador del ítem para la búsqueda vectorial ni para la recuperación de precedentes**.

En el archivo `services/boq_utils.py`, la función `flatten_boq_items` construye el texto que será enviado al modelo de embeddings (`text_for_embedding`):

```python
context_text = (
    f"Capítulo: {chap.description} | "
    f"Subcapítulo: {sub.description} | "
    f"Ítem: {item.description} | "
    f"Unidad: {item.unit}"
    f"{notes_text}{chars_text}"
)
```

Como puedes observar, **el ID (`item.item_number`) se omite deliberadamente** en este string. Esto significa que la búsqueda híbrida (Dense + BM25) y la recuperación de precedentes en `feedback_service.py` se basan **única y exclusivamente en las descripciones, capítulos y unidades**. 
Es más, el modelo `FeedbackCase` en `models/boq_models.py` ni siquiera guarda el ID original del ítem V2.

## 2. Estado de Implementación del Cálculo de Scores de Similitud

El éxito del RAG se basa en su sistema de ranking, compuesto por un modelo de búsqueda híbrida junto con factores heurísticos de penalización/bonificación. Este es el detalle de cómo este modelo cuantifica la similitud y qué impacto tiene cada factor en el proceso.

### A. Componentes del Score Base (Similitud Híbrida)
Tanto la **búsqueda de equivalencias maestras (V3)** (`vector_engine.py`) como la **búsqueda de precedentes históricos** (`feedback_service.py`) basan su puntuación inicial en un *score* híbrido de peso ponderado:
*   **Dense Similitud Semántica (70%):** Utiliza los *Embeddings* vectoriales y la *Similitud Coseno*. Entiende el significado global independiente de las palabras exactas (ej. "Excavación superficial" frente a "Rebaje de terreno"). Al tener un peso de `1.0 - bm25_weight = 0.70`, este es el factor predominante en tu métrica actual.
*   **Sparse Similitud Léxica (30%):** Utiliza el algoritmo `BM25Plus`. Cuenta y premia coincidencias exactas de términos (particularmente palabras técnicas o unidades raras). Existe un mecanismo anti-"Inflación de Ruido", donde el divisor mínimo de normalización se fija artificialmente en `10.0`, de manera que las coincidencias accidentales de stopwords o palabras comunes ("de", "para") aporten prácticamente un valor nulo (`0.0`). Su peso es de `bm25_weight = 0.30`.

> **Fórmula Score Base:** `(Sim_Coseno * 0.70) + (Norm_BM25 * 0.30)`

### B. Incrementos y Bonificaciones (Bonus)
A diferencia de los precedentes históricos (los cuales basan casi la totalidad de su puntuación inicial en el *Score Base* requiriendo superar un umbral exigente de `0.82`), la **búsqueda principal de equivalencias** de V3 implementada en la función `find_top_k_candidates_hierarchical` goza de potentes multiplicadores contextuales:

1.  **Bonus de Capítulo Exacto (`+0.15`):** 
    Si la macrocategorización de un V2 está exitosamente emparejada al capítulo de un V3 (`item['chapter_desc'] == mapped_chapter`), al elemento V3 evaluado se le otorga una brutal bonificación del `15%` de score directo. **Impacto:** Fuerzas indirectas masivas a la priorización de ramas taxonómicas idénticas incluso si existe un término textualmente similar en otro capítulo. 

2.  **Contexto Espacial (`Spatial Context Boost`):**
    Evalúa la inercia semántica basándose en la asunción de que ítems listados juntos en el Excel/PDF legacy están conceptualmente enlazados.
    *   **Cálculo:** Se extraen los embeddings del vecino superior e inferior adyacentes al ítem V3 objetivo en el template V3 procesado y se los compara (con similitud Coseno) contra el `query_text` original (nuestro ítem V2 actual). El promedio de esos dos scores de similitud se multiplica entonces por el parámetro `SPATIAL_CONTEXT_WEIGHT`.
    *   **Impacto:** Permite desambiguar homónimos; prioriza un ítem genérico "Anclaje de acero" que esté rodeado constructivamente por conceptos eléctricos versus el mismo texto genérico rodeado de elementos de carpintería general.

> **Fórmula Score Final (V3 Mapping):** `Score Base Híbrido + Bonus_Capítulo + Bonus_Espacial_Vecino`

---

## 3. Mejoras Conceptuales Propuestas para el Cálculo de Scores

Teniendo en cuenta que buscamos robustez ante cambios de versión (donde los IDs cambian pero la semántica subyace) y que los humanos confían en la estructura tabular y los identificadores visuales, propongo reformular el sistema de puntuación hacia un **Modelo Multi-Señal Ponderado Dinámicamente**. 

En lugar de sumas heurísticas rígidas (`+0.15`), el sistema debería componer la decisión basándose en 4 pilares, cada uno compensando las debilidades del otro:

### Pilar 1: Similitud Intangible (La Base Semántica)
*   **Cómo:** Se mantiene el motor híbrido actual (70% Dense Embeddings / 30% Sparse BM25) calculando el texto enriquecido (Descripciones, Unidades, Notas).
*   **Mejora:** Aislar las utilidades/unidades (m, m2, ud). Una discrepancia grave aquí (ej. embellecer un "m3" frente a un "ml") debería ser un limitador estricto (`Cap`), no solo una pérdida del 30% del score en BM25. Si la unidad es incompatible, el score global jamás debería superar el 0.85, previniendo sugerencias ridículas.

### Pilar 2: Afinidad Topológica (Bonus Estructural de ID)
*   **Problema:** Los IDs varían, pero su **profundidad estructural y tronco** suele permanecer (ej. un ítem eléctrico `8.1.1` rara vez se volverá un `1.5.0` de cimentación, aunque pase a ser `8.2.1`).
*   **Mejora:** Implementar una métrica de "Distancia Levenshtein de Tokens Jerárquicos". 
    *   Se compara el ID del V2 origen con el ID del V3 objetivo.
    *   Si coinciden en el prefijo principal (ej. ambos empiezan en `8.x`), reciben un `+0.05`.
    *   Si comparten la misma profundidad (ej. ambos son ítems de 3 niveles `X.X.X`), reciben otro `+0.02`.
    *   Si hay match exacto, `+0.10`.
    *   **Impacto:** Ayuda a desempatar descripciones idénticas que existen en distintas sub-ramas ("Tornillería" en Mecánica vs "Tornillería" en Eléctrica).

### Pilar 3: Gravedad Metabólica (Evolución de Bonus Capítulo/Vecindad)
*   **Problema:** El `Chapter Bonus` actual de `+0.15` es un martillo; distorsiona demasiado el score si el mapeo inicial de capítulos falló. El Contexto Espacial actual solo mira a los ítems V3 contiguos, pero no compara si **los vecinos del V2 también tienen afinidad semántica con los vecinos del V3**.
*   **Mejora - Window Cross-Similarity:** En vez de solo promediar a qué se parecen los vecinos del V3 contra *todo* el macro del V2, calcular si el "vecino superior del V2" se parece al "vecino superior del V3". Esto confirma que dos ítems no solo suenan igual, sino que **ocupan el mismo lugar exacto en el flujo constructivo de la obra**. 

### Pilar 4: Influencia de Precedentes (Transferencia Asimétrica)
*   **Problema:** Ahora mismo, buscar precedentes (`feedback_service`) es un proceso desconectado (booleano: se encuentra o no) que va paralelo a la búsqueda del vector general, y luego el LLM intenta resolver el conflicto entre ambos listados (el candidato de V3 vs la memoria RAG).
*   **Mejora - Inyección Continua:** Si un ítem en la base de datos de Feedback (Precedentes) apunta a que el `query_text` (V2) fue mapeado históricamente a un identificador V3 específico (`V3_ID_X`), el score del candidato `V3_ID_X` en la función `find_top_k` debería recibir un bono artificial masivo (`+0.30`) durante el ordenamiento. 
    *   **Impacto:** El RAG directamente dicta el ordenamiento de los vectores antes que lleguen al LLM de refinamiento, reduciendo alucinaciones y facilitando que la sugerencia top sea unánimemente obvia de seleccionar en el Frontend.

### Resumen del Nuevo Score Propuesto:
```text
Score Final = 
    [Score Base Híbrido (Unit-Capped)] + 
    [Bonus Topológico ID (0.0 a 0.10)] + 
    [Bonus Cross-Sim Espacial (0.0 a 0.08)] + 
    [Bonus RAG Feedback Histórico (+0.30)]
```
*(Y el Bonus_Capítulo duro actual bajaría o sería absorbido por la Afinidad Topológica y el Cross-Sim Espacial).*

## 4. Implicaciones de Implementar el Cambio

... (Resto de implementaciones técnicas del punto anterior seguirían aplicando, como el cambio en el `FeedbackCase` de DB, la inyección del `v2_id` en las funciones, etc. y añadiría la necesidad de recolectar los embeddings "vecinos" también del documento V2 en el runtime).
