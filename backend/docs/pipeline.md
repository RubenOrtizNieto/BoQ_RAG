# BoQ Processing Pipeline Documentation

## Overview

The BoQ pipeline transforms V2 (old) and V3 (new) Bill of Quantities documents into a structured mapping report, suggesting how each V2 item corresponds to V3 items using AI and vector similarity.

## Pipeline Architecture

```mermaid
graph TD
    A[Upload Files] --> B[PDF to Image Conversion]
    B --> C[OCR Text Extraction]
    C --> D[Parse BoQ Structure]
    D --> E[Chapter Alignment]
    E --> F[Vector Indexing]
    F --> G[Similarity Matching]
    G --> H[LLM Refinement]
    H --> I[Generate Report]
    I --> J[Save to Excel/JSON]
```

## Pipeline Stages

### 1. File Upload (`/upload`)

**Input:**
- `file_v2`: V2 BoQ (PDF or Excel)
- `file_v3`: V3 BoQ (PDF or Excel, optional)
- `technology`: Project technology (PV, BESS, Wind)

**Processing:**
- Validate file formats
- Create unique job ID
- Save files to temporary storage
- Initialize job status tracker

**Output:** Job ID and initial status

---

### 2. PDF Conversion

**Module:** `services/openai_extractor.py`

**Process:**
- Convert PDF pages to images using `pdf2image`
- For Excel files, convert to PDF first using `excel_to_pdf.py`
- Handle multi-page documents

**Technologies:**
- `pdf2image` - PDF to image conversion
- `openpyxl` - Excel parsing
- `reportlab` - PDF generation from Excel

---

### 3. Text Extraction

**Module:** `services/openai_extractor.py` - `extract_partial_boq()`

**Process:**
1. Send images to Azure OpenAI Vision API
2. Extract structured data using GPT-4 Vision
3. Parse tables, item IDs, descriptions, units, quantities
4. Build Pydantic models (`BoQ`, `Chapter`, `BoQItem`)

**Prompt Engineering:**
```
Extract the Bill of Quantities from this image.
Return structured JSON with:
- chapters: {id, title}
- items: {id, description, unit, quantity, unit_price, subchapter}
```

**Output:** `BoQ` object with hierarchical structure

---

### 4. Chapter Alignment

**Module:** `services/boq_utils.py` - `align_chapters()`

**Process:**
1. Compare V2 and V3 chapter structures
2. Match by title similarity (fuzzy matching)
3. Create alignment mapping

**Algorithm:**
- Use `difflib` for fuzzy string matching
- Threshold: 0.7 similarity score
- Manual overrides via config

**Output:** Chapter alignment dictionary
```python
{
  "Chapter 1": "Chapter A",
  "Chapter 2": "Chapter B"
}
```

---

### 5. Vector Indexing

**Module:** `services/vector_engine.py`

**Process:**
1. Generate embeddings for all V3 items
2. Store in ChromaDB vector database
3. Index by chapter for faster retrieval

**Embedding Model:**
- `text-embedding-3-small` (1536 dimensions)
- Input: Item description + context (chapter, subchapter)

**Storage:**
```python
collection.add(
    documents=[item.description],
    metadatas=[{"chapter": ..., "id": ...}],
    ids=[item.id]
)
```

---

### 6. Similarity Matching

**Module:** `boq_pipeline.py` - `map_v2_items_to_v3()`

**Process:**
For each V2 item:
1. Filter V3 items by aligned chapter
2. Query vector database with V2 description
3. Get top 5 most similar items (cosine similarity)
4. Include context: previous/next items in BoQ

**Scoring:**
- Vector similarity: 0-1 score
- Boosted if same chapter
- Penalty if different technology

**Output:** Top 5 V3 suggestions per V2 item

---

### 7. LLM Refinement

**Module:** `services/openai_extractor.py` - `refine_mapping_with_llm()`

**Process:**
1. Take top vector match for each V2 item
2. Send to GPT-4 with context:
   - V2 item full details
   - Top 3 V3 suggestions
   - Neighbor items (prev/next)
3. Get reasoning and confidence score

**Prompt:**
```
V2 Item: {description}
V3 Options:
1. {option1}
2. {option2}
3. {option3}

Which is the best match? Provide:
- Selected ID
- Reasoning
- Confidence (0-1)
```

**Output:** Refined suggestions with reasoning

---

### 8. Report Generation

**Module:** `export_to_excel.py`

**Process:**
1. Compile all mappings
2. Generate Excel workbook:
   - **Summary** sheet - Statistics
   - **Mappings** sheet - All V2→V3 mappings
   - **Suggestions** sheet - Alternative matches
3. Save JSON version

**Excel Format:**
| V2 ID | V2 Description | Best Match | V3 ID | Score | Reasoning |
|-------|----------------|------------|-------|-------|-----------|

---

## Configuration

### Pipeline Parameters

**File:** `config/pipeline_config.py` (if exists)

```python
PIPELINE_CONFIG = {
    "vector_top_k": 5,              # Top K similar items
    "similarity_threshold": 0.7,    # Minimum similarity
    "use_llm_refinement": True,     # Enable LLM step
    "batch_size": 50,               # Items per batch
    "chapter_alignment_threshold": 0.7
}
```

### Technology-Specific Rules

Different technologies may have custom rules:
- **PV**: Focus on electrical components
- **BESS**: Battery-specific terminology
- **Wind**: Mechanical components priority

---

## Performance

### Typical Processing Times

| Stage | Time (100 items) | Time (1000 items) |
|-------|------------------|-------------------|
| PDF Conversion | 10s | 30s |
| Text Extraction | 30s | 5min |
| Vector Indexing | 5s | 30s |
| Similarity Matching | 10s | 2min |
| LLM Refinement | 1min | 10min |
| **Total** | **~2min** | **~18min** |

### Optimization Tips

1. **Batch Processing:** Process items in batches of 50
2. **Caching:** Cache embeddings for frequently used V3 catalogs
3. **Parallel Processing:** Use `ThreadPoolExecutor` for LLM calls
4. **Incremental Updates:** Only reprocess changed items

---

## Error Handling

### Common Failures

**1. PDF Extraction Failed**
- Retry with higher DPI
- Manual text extraction fallback

**2. No Matches Found**
- Lower similarity threshold
- Check chapter alignment
- Verify V3 catalog loaded

**3. LLM Timeout**
- Reduce batch size
- Implement exponential backoff
- Skip refinement if needed

### Recovery Strategies

Pipeline supports checkpoints:
```python
if os.path.exists(f"checkpoint_{job_id}.json"):
    # Resume from last successful stage
    pipeline_state = load_checkpoint(job_id)
```

---

## Testing

### Unit Tests

```bash
cd backend
python -m pytest tests/test_pipeline.py
```

### Integration Tests

```bash
python -m pytest tests/test_integration.py -v
```

### Manual Testing

```bash
# Test with sample files
python boq_pipeline.py --v2 Data/sample_v2.pdf --v3 Data/sample_v3.pdf
```

---

## Monitoring

### Job Status Tracking

Monitor via `/status/{job_id}`:
```json
{
  "stage": "mapping_items",
  "progress": 75,
  "items_processed": 750,
  "items_total": 1000,
  "estimated_time_remaining": "2min"
}
```

### Logging

Logs stored in `backend/logs/`:
- `pipeline.log` - Processing logs
- `errors.log` - Error details
- `performance.log` - Timing metrics

---

## Future Enhancements

- [ ] Parallel processing for multiple jobs
- [ ] Real-time progress streaming via WebSocket
- [ ] Custom ML model fine-tuned on BoQ data
- [ ] Interactive feedback loop during processing
- [ ] Support for more file formats (Word, CSV)
