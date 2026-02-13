# Sistema de Análisis y Comparación de BoQ con Feedback RAG

Sistema inteligente para analizar archivos de Bill of Quantities (BoQ), extraer información estructurada usando modelos Pydantic, y generar comparativas entre versiones mapeando elementos mediante un sistema de memoria RAG (Retrieval-Augmented Generation) con aprendizaje continuo.

## 🎯 Características Principales

- **Extracción Automática**: Procesa archivos PDF de BoQ y extrae datos estructurados usando Azure OpenAI
- **Mapeo Inteligente**: Compara versiones Legacy (V2) con Template actual (V3) usando embeddings semánticos
- **Memoria RAG**: Sistema de feedback que aprende de correcciones humanas y mejora con el tiempo
- **Análisis Jerárquico**: Considera la estructura de capítulos y subcapítulos para mejores matches
- **Contexto Enriquecido**: Incluye notas y características en el análisis semántico

## 📁 Estructura del Proyecto

```
boq/
├── models/
│   └── boq_models.py          # Modelos Pydantic (BoQ, Feedback, Mapping)
├── services/
│   ├── boq_utils.py           # Utilidades (merge, flatten)
│   ├── vector_engine.py       # Motor de embeddings y búsqueda vectorial
│   ├── feedback_service.py    # Gestión de memoria de correcciones
│   └── openai_extractor.py    # Extracción y refinamiento con IA
├── config/
│   └── settings.py            # Configuración de Azure OpenAI
├── boq_pipeline.py            # Pipeline principal
├── train_model.py             # Script de entrenamiento interactivo
├── requirements.txt           # Dependencias
├── .env.example              # Template de variables de entorno
└── README.md                 # Este archivo
```

## 🚀 Instalación

### 1. Clonar el repositorio (si aplica) o navegar al directorio

```bash
cd c:\Users\rorti\Desktop\DeveloperRub\Antigravity\boq
```

### 2. Crear entorno virtual (recomendado)

```bash
python -m venv venv
.\venv\Scripts\activate  # En Windows
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar Azure OpenAI

Copia el archivo `.env.example` a `.env` y completa con tus credenciales:

```bash
copy .env.example .env
```

Edita `.env` con tus datos:

```env
AZURE_OPENAI_ENDPOINT=https://tu-recurso.openai.azure.com/
AZURE_OPENAI_KEY=tu_api_key_aqui
AZURE_OPENAI_DEPLOYMENT=gpt-4
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-ada-002
```

## 📥 Preparación de Datos

Crea la estructura de directorios y coloca tus archivos PDF:

```
Data/
├── Legacy/
│   └── v2.pdf      # Tu archivo BoQ legacy
└── Standard/
    └── v3.pdf      # Tu archivo BoQ template actual
```

## 🔧 Uso

### Paso 1: Ejecutar el Pipeline de Análisis

```bash
python boq_pipeline.py
```

Este comando:
1. Extrae datos de ambos PDFs (V2 y V3)
2. Alinea la jerarquía de capítulos
3. Genera embeddings vectoriales
4. Busca matches usando precedentes históricos y similitud semántica
5. Refina los matches con IA
6. Genera un reporte JSON completo

**Salida**: `boq_extractor_embeddings/outputs/extractions/final_mapping_report.json`

### Paso 2: Entrenar el Modelo (Opcional pero Recomendado)

```bash
python train_model.py
```

Este script interactivo te permite:
- Revisar cada mapeo sugerido por la IA
- Corregir matches incorrectos
- Agregar comentarios explicativos
- Guardar correcciones en la base de datos de feedback

**Salida**: `boq_extractor_embeddings/outputs/feedback_memory.json`

### Paso 3: Re-ejecutar el Pipeline

Vuelve a ejecutar el pipeline para aprovechar el feedback:

```bash
python boq_pipeline.py
```

El sistema ahora usará las correcciones previas como precedentes históricos.

## 📊 Formato del Reporte

El archivo `final_mapping_report.json` contiene:

```json
{
  "project_title": "Mapping: [nombre del proyecto]",
  "mappings": [
    {
      "v2_item_id": "1.1.2",
      "v2_description": "Descripción del ítem legacy",
      "best_match_v3_id": "2.3.1",
      "historical_match_used": false,
      "top_5_suggestions": [
        {
          "v3_item_id": "2.3.1",
          "v3_description": "Descripción del ítem V3",
          "score": 0.95,
          "reasoning": "Razón detallada del match",
          "source": "Vector"
        }
      ]
    }
  ]
}
```

## 🧠 Cómo Funciona el Sistema de Memoria RAG

1. **Primera Ejecución**: Usa solo similitud vectorial y jerarquía
2. **Revisión y Corrección**:
   - **Opción A (Recomendada)**: Exportar a Excel, revisar en lote e importar
   - **Opción B**: Usar `train_model.py` para revisión interactiva uno a uno
3. **Ejecuciones Posteriores**: 
   - Busca precedentes históricos antes de hacer búsqueda vectorial
   - Si encuentra un caso similar corregido, lo prioriza
   - Inyecta el candidato histórico en la lista para la IA

### 📊 Flujo de Feedback con Excel

El método más eficiente para revisión masiva:

1. **Exportar Reporte a Excel**:
   ```bash
   python export_to_excel.py
   ```
   Genera `Data/report_for_review.xlsx`.

2. **Revisión Humana**:
   - Abre el Excel
   - Filtra por `confidence_score` bajo si deseas
   - Si una sugerencia es incorrecta, llena `correct_v3_id` y `correct_v3_description`
   - Agrega comentarios en `reviewer_notes`
   - Guarda el archivo

3. **Importar Correcciones**:
   ```bash
   python import_feedback_from_excel.py [ruta/al/excel]
   ```
   Esto actualiza la memoria del sistema con tus correcciones.

4. **Re-ejecutar Pipeline**:
   ```bash
   python boq_pipeline.py
   ```
   El sistema aplicará lo aprendido.

## 🎓 Mejores Prácticas

1. **Primera Ejecución**: Ejecuta el pipeline completo con tus datos
2. **Revisión Crítica**: Usa `train_model.py` para corregir los casos más importantes
3. **Enfoque Incremental**: No es necesario corregir todo; enfócate en casos ambiguos
4. **Comentarios Descriptivos**: Explica por qué una corrección es correcta
5. **Re-entrenamiento**: Ejecuta el pipeline nuevamente para validar mejoras

## 🔍 Criterios de Mapeo

El sistema considera (en orden de prioridad):

1. **Precedentes Históricos**: Correcciones humanas previas
2. **Notas y Características**: Contexto adicional para desambiguar
3. **Jerarquía**: Coincidencia de capítulos y subcapítulos
4. **Unidad de Medida**: Coherencia (m², kg, ud, etc.)
5. **Similitud Semántica**: Similitud de embeddings de descripciones

## 🛠️ Troubleshooting

### Error: "Variables de Azure OpenAI no configuradas"
- Verifica que el archivo `.env` existe y tiene las credenciales correctas
- Asegúrate de que el endpoint y la API key son válidos

### Error: "No se encuentra el archivo PDF"
- Verifica que los archivos estén en `Data/Legacy/v2.pdf` y `Data/Standard/v3.pdf`
- Revisa que las rutas en `boq_pipeline.py` coincidan con tu estructura

### Los embeddings tardan mucho
- Es normal en la primera ejecución (se generan embeddings para todos los ítems)
- Considera procesar archivos más pequeños o aumentar el `chunk_size`

## 📝 Próximas Mejoras

- [ ] Exportar reporte a Excel/CSV
- [ ] Interfaz web para revisión de matches
- [ ] Visualización de estadísticas de mapeo
- [ ] Soporte para múltiples versiones simultáneas
- [ ] Cache de embeddings para acelerar re-ejecuciones

## 📄 Licencia

Este proyecto está diseñado para uso interno. Consulta con tu organización sobre términos de uso.

## 🤝 Contribuciones

Para contribuir o reportar issues, contacta al equipo de desarrollo.

---

**Desarrollado con ❤️ usando Azure OpenAI y Pydantic**
