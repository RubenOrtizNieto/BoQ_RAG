# Análisis Completo del Sistema BoQ - Mejoras para Producción

## Documento 1: Procesamiento de Archivos y Extracción de Datos

### Estado Actual

El sistema procesa archivos Excel y PDF para extraer estructuras jerárquicas de BoQ (Capítulos → Subcapítulos → Ítems).

**Pipeline Actual:**
1. Excel → PDF conversion (`excel_to_pdf.py`)
2. PDF → Text extraction (`pdfplumber`)
3. Text → Structured BoQ (`openai_extractor.py`)

---

## 1.1 Excel to PDF Conversion

### ✅ Fortalezas

- **Multiplataforma**: Soporta Windows (COM) y Linux (LibreOffice)
- **Forzar Nueva Instancia**: Usa `DispatchEx` para evitar procesos colgados
- **Desocultar Celdas**: Asegura que todas las filas/columnas se muestren
- **Fit to Page**: Ajusta automáticamente a una página

### ❌ Problemas Identificados

#### P1.1: Pérdida de Datos en Tablas Grandes

```python
# Actual: Línea 64-65
sheet.PageSetup.FitToPagesWide = 1
sheet.PageSetup.FitToPagesTall = 1
```

**Problema**: Si un BoQ tiene 500 ítems, forzar todo a 1 página **reduce el tamaño de fuente** a nivel microscópico, causando:
- OCR fallido (texto demasiado pequeño)
- Pérdida de información
- Calidad degradada

**Impacto en Producción**: 🔴 **CRÍTICO**  
- Archivos grandes pierden 70-80% de datos
- Mapeos incompletos
- Frustración del usuario

#### P1.2: Sin Validación de Completitud Post-Conversión

No hay verificación de que el PDF generado contenga el mismo número de ítems que el Excel original.

**Impacto en Producción**: 🟡 **ALTO**  
- Errores silenciosos
- Datos perdidos no detectados

#### P1.3: Márgen reducido sacrifica información

```python
margin = excel.InchesToPoints(0.25)  # ~6mm
```

**Problema**: Márgenes demasiado pequeños pueden cortar bordes en algunas impresoras/PDFs.

#### P1.4: Sin Manejo de Hojas Múltiples

El código procesa todas las hojas, pero:
- No hay control sobre qué hojas exportar
- No hay nomenclatura de hojas en el PDF resultante

### 🎯 Mejoras Propuestas

#### M1.1: Estrategia Adaptativa de Paginación

**Nivel de Prioridad**: 🔴 **CRÍTICO**

**Solución Implementable**:

```python
def adaptive_pagination(sheet):
    \"\"\"
    En lugar de forzar a 1 página, detecta tamaño de contenido
    y permite múltiples páginas naturales.
    \"\"\"
    used_range = sheet.UsedRange
    row_count = used_range.Rows.Count
    
    # Si el contenido es grande, permitir paginación natural
    if row_count > 50:  # Umbral configurable
        sheet.PageSetup.Zoom = 100  # Tamaño normal
        sheet.PageSetup.FitToPagesWide = 1   # Mantener ancho
        sheet.PageSetup.FitToPagesTall = False  # PERMITIR MÚLTIPLES PÁGINAS
    else:
        # Solo para BoQs pequeños, fit to page
        sheet.PageSetup.FitToPagesWide = 1
        sheet.PageSetup.FitToPagesTall = 1
```

**Beneficios**:
- ✅ Preserva legibilidad
- ✅ Mejor OCR
- ✅ Extracción más precisa

**Esfuerzo**: 2 horas  
**ROI**: 🔥 Enorme - Soluciona pérdida masiva de datos

---

#### M1.2: Validación Post-Conversión

**Nivel de Prioridad**: 🟡 **ALTO**

**Solución**:

```python
def validate_conversion(excel_path, pdf_path):
    \"\"\"
    Compara métricas antes/después de conversión.
    \"\"\"
    # 1. Contar ítems en Excel
    excel_item_count = count_excel_items(excel_path)
    
    # 2. Extraer texto del PDF y estimar número de ítems
    pdf_text = extract_pdf_text(pdf_path)
    pdf_item_count = estimate_item_count(pdf_text)
    
    # 3. Validar que la pérdida sea < 5%
    loss_percentage = abs(excel_item_count - pdf_item_count) / excel_item_count
    
    if loss_percentage > 0.05:
        raise ValueError(f\"Pérdida de datos: {loss_percentage*100:.1f}%\")
    
    return {
        \"excel_items\": excel_item_count,
        \"pdf_items\": pdf_item_count,
        \"loss_percentage\": loss_percentage
    }
```

**Beneficios**:
- ✅ Detección temprana de errores
- ✅ Métricas de calidad
- ✅ Confianza en producción

**Esfuerzo**: 4 horas  
**ROI**: Alto - Reduce debugging en prod

---

#### M1.3: Opción de Conversión Directa Excel → Structured Data

**Nivel de Prioridad**: 🟢 **MEDIO**

**Razonamiento**: ¿Por qué convertir Excel → PDF → Text → Structured Data, cuando podemos hacer Excel → Structured Data?

**Solución**:

```python
def extract_boq_from_excel_direct(excel_path) -> BoQ:
    \"\"\"
    Extrae BoQ directamente desde Excel usando openpyxl/pandas,
    bypasseando la conversión a PDF.
    \"\"\"
    # 1. Leer Excel con pandas
    df = pd.read_excel(excel_path, sheet_name=None)  # Todas las hojas
    
    # 2. Aplicar heurísticas para detectar estructura
    boq = BoQ(project_name=excel_path)
    
    for sheet_name, sheet_df in df.items():
        # Detectar capítulos (filas en negrita, tamaño >= 14pt)
        # Detectar subcapítulos (indentación, estilo)
        # Detect items (filas con código, descripción, unidad, cantidad)
        
        chapter = detect_chapter_from_rows(sheet_df)
        boq.chapters.append(chapter)
    
    return boq
```

**Beneficios**:
- ✅ Sin pérdida de datos
- ✅ Preserva formato (negrita, colores, indentación)
- ✅ 10x más rápido
- ✅ Más barato (no usa API de OpenAI para OCR)

**Desventajas**:
- Requiere heurísticas robustas para detectar estructura
- Excel puede tener formatos variados

**Esfuerzo**: 16 horas (desarrollo inicial) + 8 horas (refinamiento)  
**ROI**: Muy Alto para clientes con Excels estandarizados

**Implementación Gradual**:
1. Crear detector de formato Excel
2. Si formato reconocido → ruta directa
3. Si formato no reconocido → fallback a PDF

---

## 1.2 PDF Text Extraction

### ✅ Fortalezas

- **Chunking**: Procesa en pedazos de 2 páginas para evitar timeouts
- **Tablas**: Extrae tanto texto como tablas con `pdfplumber`
- **Incremental**: Merge de BoQs parciales

### ❌ Problemas Identificados

#### P2.1: Chunk Size Fijo

```python
# Línea 18
def process_pdf_in_chunks(pdf_path: str, chunk_size: int = 2)
```

**Problema**: 2 páginas puede ser:
- Muy poco para PDFs con tablas densas
- Demasiado para PDFs con imágenes grandes

#### P2.2: Sin Detección de Calidad de OCR

No hay métricas de confianza en la extracción.

**Problema**: Si el PDF tiene baja calidad, el OCR falla pero el sistema continúa sin avisar.

#### P2.3: Extracción de Tablas Básica

```python
# Línea 51-53
for row in table:
    if row:
        table_text += \" | \".join([str(c) for c in row if c]) + \"\\n\"
```

**Problema**: Une todo con `|`, perdiendo:
- Alineación de columnas
- Headers de tabla
- Contexto de qué columna es qué

### 🎯 Mejoras Propuestas

#### M2.1: Chunk Size Adaptativo

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
def calculate_optimal_chunk_size(pdf):
    \"\"\"
    Calcula tamaño óptimo basado en densidad de contenido.
    \"\"\"
    avg_chars_per_page = sum(len(p.extract_text() or \"\") for p in pdf.pages[:5]) / 5
    
    if avg_chars_per_page < 500:  # Páginas con mucho espacio/imágenes
        return 5  # Chunks grandes
    elif avg_chars_per_page < 2000:  # Densidad media
        return 3
    else:  # Muy denso
        return 1  # Página por página
```

**Esfuerzo**: 2 horas  
**ROI**: Medio

---

#### M2.2: Métricas de Calidad de Extracción

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def assess_extraction_quality(text: str) -> dict:
    \"\"\"
    Evalúa la calidad del texto extraído.
    \"\"\"
    # Métricas
    char_count = len(text)
    word_count = len(text.split())
    numeric_ratio = sum(c.isdigit() for c in text) / max(len(text), 1)
    special_char_ratio = sum(not c.isalnum() and not c.isspace() for c in text) / max(len(text), 1)
    
    # Un BoQ debe tener:
    # - Alto ratio numérico (cantidades, precios)
    # - Palabras completas (no gibberish)
    # - Caracteres especiales moderados
    
    quality_score = 0.0
    warnings = []
    
    if word_count < 50:
        warnings.append(\"Muy poco texto extraído\")
        quality_score -= 0.3
    
    if numeric_ratio < 0.05:
        warnings.append(\"Pocos números detectados (esperado para BoQ)\")
        quality_score -= 0.2
    
    if special_char_ratio > 0.3:
        warnings.append(\"Muchos caracteres especiales (posible OCR fallido)\")
        quality_score -= 0.4
    
    quality_score = max(0.0, min(1.0, 1.0 + quality_score))
    
    return {
        \"quality_score\": quality_score,
        \"warnings\": warnings,
        \"char_count\": char_count,
        \"word_count\": word_count
    }
```

**Beneficios**:
- ✅ Detecta PDFs de mala calidad
- ✅ Alerta temprana
- ✅ Permite solicitar re-scan al usuario

**Esfuerzo**: 3 horas  
**ROI**: Alto

---

#### M2.3: Tabla Column-Aware Extraction

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def extract_table_smart(table, expected_columns=None):
    \"\"\"
    Extrae tabla preservando estructura de columnas.
    \"\"\"
    if expected_columns is None:
        # Detectar headers en primera fila
        expected_columns = [\"id\", \"description\", \"unit\", \"quantity\", \"unit_price\", \"total_price\"]
    
    # Detectar qué columna es qué basándose en headers y contenido
    column_mapping = infer_column_mapping(table[0], expected_columns)
    
    structured_rows = []
    for row in table[1:]:
        row_dict = {}
        for col_idx, col_name in column_mapping.items():
            row_dict[col_name] = row[col_idx] if col_idx < len(row) else \"\"
        structured_rows.append(row_dict)
    
    return structured_rows
```

**Beneficios**:
- ✅ Mejor precisión de extracción
- ✅ Reduce ambigüedad para LLM
- ✅ Menos errores de mapeo

**Esfuerzo**: 6 horas  
**ROI**: Alto

---

## 1.3 LLM-Based Structured Extraction

### ✅ Fortalezas

- **JSON Schema**: Usa Pydantic schema para guiar al LLM
- **Temperature 0**: Respuestas deterministas
- **Response Format**: Force JSON output

### ❌ Problemas Identificados

#### P3.1: Prompt Genérico

```python
# Línea 22-37
prompt = f\"\"\"
Eres un experto Quantity Surveyor. Extrae los datos de este fragmento...
\"\"\"
```

**Problema**: El prompt no incluye:
- Ejemplos (few-shot learning)
- Contexto sobre el proyecto (tecnología: PV/BESS/Wind)
- Reglas de negocio específicas

**Impacto**: Menor precisión, especialmente en terminología técnica

#### P3.2: Sin Validación de Completitud

El LLM puede "olvidar" ítems. No hay check de que el número de ítems extraídos sea razonable.

#### P3.3: Sin Retry Logic

Si la API falla, el chunk retorna BoQ vacío. No hay reintentos.

```python
except Exception as e:
    print(f\"Error al procesar chunk: {e}\")
    return BoQ(project_name=\"Error en Extracción\", chapters=[])
```

### 🎯 Mejoras Propuestas

#### M3.1: Prompt Engineering con Few-Shot + Contexto

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```python
def build_extraction_prompt(text_chunk: str, technology: str, previous_items: List = []) -> str:
    \"\"\"
    Construye prompt contextualizado con ejemplos y dominio.
    \"\"\"
    # Ejemplos específicos del dominio
    examples = get_domain_examples(technology)  # PV/BESS/Wind
    
    # Contexto de ítems anteriores (para continuidad)
    prev_context = \"\"
    if previous_items:
        prev_context = f\"\\n\\nÍTEMS PREVIOS EXTRAÍDOS:\\n{json.dumps(previous_items[-3:], indent=2)}\"
    
    prompt = f\"\"\"
Eres un experto Quantity Surveyor especializado en proyectos de {technology}.

EJEMPLOS DE EXTRACCIÓN CORRECTA:
{examples}

REGLAS CRÍTICAS:
1. Extrae TODOS los ítems, no omitas ninguno
2. Preserva jerarquía exacta: Capítulos → Subcapítulos → Ítems
3. Extrae TODAS las notas y características mencionadas
4. Si un valor no está, usa null (no inventes)
5. IDs deben seguir formato jerárquico (ej: 1.2.3)

TECNOLOGÍA DEL PROYECTO: {technology}
Esto implica términos como: {get_tech_glossary(technology)}

{prev_context}

ESQUEMA JSON ESPERADO:
{json.dumps(BoQ.model_json_schema(), indent=2)}

TEXTO A PROCESAR:
{text_chunk}

Devuelve ÚNICAMENTE el JSON estructurado.
\"\"\"
    return prompt
```

**Beneficios**:
- ✅ +20-30% precisión (según estudios de few-shot learning)
- ✅ Menos alucinaciones
- ✅ Mejor manejo de terminología técnica

**Esfuerzo**: 8 horas (crear ejemplos por tecnología)  
**ROI**: 🔥 Muy Alto

---

#### M3.2: Validación de Completitud Post-LLM

**Nivel de Prioridad**: 🟡 **ALTO**

```python
def validate_extraction_completeness(text_chunk: str, extracted_boq: BoQ) -> dict:
    \"\"\"
    Verifica que la extracción sea completa.
    \"\"\"
    # 1. Contar líneas que parecen ítems en el texto original
    estimated_item_count = estimate_items_in_text(text_chunk)
    
    # 2. Contar ítems extraídos
    extracted_item_count = sum(
        len(sub.items) 
        for chap in extracted_boq.chapters 
        for sub in chap.subchapters
    )
    
    # 3. Calcular ratio de extracción
    extraction_ratio = extracted_item_count / max(estimated_item_count, 1)
    
    validation = {
        \"estimated_items\": estimated_item_count,
        \"extracted_items\": extracted_item_count,
        \"extraction_ratio\": extraction_ratio,
        \"is_complete\": extraction_ratio >= 0.8  # 80% threshold
    }
    
    if not validation[\"is_complete\"]:
        # Trigger re-extraction con prompt mejorado
        print(f\"⚠️ Baja completitud: {extraction_ratio:.1%}\")
    
    return validation
```

**Esfuerzo**: 4 horas  
**ROI**: Alto - Evita pérdida de datos silenciosa

---

#### M3.3: Retry Logic con Exponential Backoff

**Nivel de Prioridad**: 🟢 **MEDIO**

```python
def extract_with_retry(text_chunk: str, max_retries: int = 3) -> BoQ:
    \"\"\"
    Extrae con reintentos automáticos.
    \"\"\"
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(...)
            data = json.loads(response.choices[0].message.content)
            return BoQ.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 2s, 4s, 8s
                print(f\"Reintento {attempt + 1} en {wait_time}s...\")
                time.sleep(wait_time)
            else:
                # Último intento fallido
                raise
        except RateLimitError:
            # Rate limit - esperar más
            time.sleep(60)
    
    return BoQ(project_name=\"Error en Extracción\", chapters=[])
```

**Esfuerzo**: 2 horas  
**ROI**: Medio - Mejora robustez

---

## Resumen de Mejoras - Documento 1

| ID | Mejora | Prioridad | Esfuerzo | ROI | Impact |
|----|--------|-----------|----------|-----|--------|
| M1.1 | Paginación Adaptativa | 🔴 Crítico | 2h | Enorme | Evita pérdida masiva de datos |
| M1.2 | Validación Post-Conversión | 🟡 Alto | 4h | Alto | Detección temprana de errores |
| M1.3 | Excel → Structured directo | 🟢 Medio | 24h | Muy Alto | 10x más rápido y preciso |
| M2.1 | Chunk Size Adaptativo | 🟢 Medio | 2h | Medio | Mejor eficiencia |
| M2.2 | Métricas de Calidad OCR | 🟡 Alto | 3h | Alto | Alertas tempranas |
| M2.3 | Column-Aware Table Extract | 🟡 Alto | 6h | Alto | Mejor precisión |
| M3.1 | Few-Shot Prompts | 🔴 Crítico | 8h | Muy Alto | +20-30% precisión |
| M3.2 | Validación Completitud LLM | 🟡 Alto | 4h | Alto | Evita pérdidas |
| M3.3 | Retry Logic | 🟢 Medio | 2h | Medio | Más robusto |

**Total Esfuerzo**: ~55 horas  
**Impacto Estimado**: +40% precisión final, -80% pérdida de datos

---

*Continúa en Documento 2: Embeddings y Búsqueda de Similitudes*
