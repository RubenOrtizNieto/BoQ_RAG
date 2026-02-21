# BoQ Processing Pipeline Documentation (Actual Implementation)

## Overview

The BoQ pipeline is a hybrid system that combines deterministic extraction (`pdfplumber`), vector search (`diskcache` + cosine similarity), and LLM-based reasoning (`GPT-4o`) to map legacy Bill of Quantities (V2) to a master template (V3).

## Pipeline Architecture

```mermaid
graph TD
    A[API POST /upload] --> B[Excel to PDF Conversion]
    B --> C[PDF Text/Table Extraction]
    C --> D[Suffix Processing & Context Enrichment]
    D --> E[Template V3 Hierarchical Loading]
    E --> F[Vector Alignment of Chapters]
    F --> G[RAG Memory Retrieval]
    G --> H[Hierarchical Vector Search]
    H --> I[LLM Chain-of-Thought Mapping]
    I --> J[Template Filling - Dynamic Excel]
```

## Detailed Pipeline Stages

### 1. Ingestion & Conversion
**Modules:** `boq/api/main.py`, `excel_to_pdf.py`

- **Excel to PDF**: If an Excel file is uploaded, it is converted to PDF using `win32com` (Windows) or `soffice` (Linux).
- **Adaptive Pagination**: Uses an internal analyzer to decide between `fit-to-page` (small), `natural-pagination` (medium), or `multi-page` (large) strategies to ensure text remains legible for the extractor.
- **Visibility**: Automatically unhides all columns and rows before conversion.

### 2. Data Extraction
**Modules:** `boq_pipeline.py`, `services/openai_extractor.py`, `services/boq_utils.py`

- **Chunked Processing**: PDF text and tables are extracted using `pdfplumber`. Pages are processed in chunks (default 2 pages) to stay within LLM context limits.
- **LLM Parsing**: Azure OpenAI (GPT-4o) parses raw text/tables into structured Pydantic models (`BoQ`, `Chapter`, `BoQItem`).
- **Suffix Consolidation**: `boq_utils.py` processes items like `1.1_1` (variants), merging their descriptions into the base item's characteristics.
- **Rich Context Building**: Every item is enriched with its parent Chapter, Subchapter, Notes, and Characteristics into a single `text_for_embedding` string.

### 3. Hierarchical Alignment & Indexing
**Modules:** `boq_pipeline.py`, `services/vector_engine.py`

- **Chapter Alignment**: Instead of fuzzy matching, the system uses **Vector Similarity** to align V2 chapters with V3 chapters.
- **In-Memory Search**: V3 items are flattened and their embeddings are generated in batches. Search is performed in-memory using `numpy` for speed.
- **Vector Cache**: `diskcache` (SQLite) stores every unique string's embedding to avoid redundant API calls.

### 4. RAG & Mapping Logic
**Modules:** `services/feedback_service.py`, `services/openai_extractor.py`

- **Precedent Lookup**: For every V2 item, the `FeedbackManager` queries the historical memory for similar items (threshold > 0.82) that were previously validated by a human.
- **Spatial Boost**: Candidates are scored based on:
    1. Base Cosine Similarity.
    2. **Chapter Bonus**: Similarity boost if the item belongs to the aligned chapter.
    3. **Spatial Context**: Similarity boost if the neighbors (Prev/Next) in the V3 catalog match the V2 neighborhood (Oficio check).
- **LLM Refinement**: The Final Entscheidung is made by the LLM, which receives:
    - Top candidates.
    - Historical Precedents + User Comments.
    - Global Rules.
- **CoT Reasoning**: The LLM provides a `thought_trace` explaining exactly why it chose a specific V3 code.

### 5. Output Generation
**Modules:** `services/template_filler.py`

- **Dynamic Filling**: Uses a provided V3 Excel Template.
- **Preservation**: Loads the original template styling and fills the mapped data into the specific columns while preserving the structure.
- **Mapping Report**: Generates a detailed `mapping_report.json` which is the source of truth for the Frontend Review UI.

## Performance Metrics (Actual)
- **Extraction**: ~10-15s per page.
- **Mapping**: ~2-3s per item (concurrent batching).
- **Cache Hit**: < 10ms (skips Azure API).

## Next Steps for Improvement
Look into `Analysis_Improvements.md` for the roadmap on Hybrid Search and Re-ranking.
