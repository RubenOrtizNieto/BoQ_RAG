# Data Models Documentation

## Overview

The BoQ system uses Pydantic models for data validation, serialization, and type safety. All models are defined in `models/boq_models.py`.

## Core Models

### BoQItem

Represents a single item in a Bill of Quantities.

```python
class BoQItem(BaseModel):
    id: str                    # Unique item identifier (e.g., "CIVIL.EXCAVATION.01")
    description: str           # Item description
    unit: Optional[str]        # Unit of measurement (e.g., "m³", "kg")
    quantity: Optional[float]  # Quantity required
    unit_price: Optional[float] # Price per unit
    total_price: Optional[float] # Total = quantity × unit_price
    chapter: Optional[str]     # Parent chapter
    subchapter: Optional[str]  # Subchapter/section
    notes: Optional[str]       # Additional notes
```

**Example:**
```json
{
  "id": "CIVIL.EXCAVATION.01",
  "description": "Bulk excavation in soft soil",
  "unit": "m³",
  "quantity": 500.0,
  "unit_price": 12.5,
  "total_price": 6250.0,
  "chapter": "Civil Works",
  "subchapter": "Earthworks",
  "notes": "Includes disposal"
}
```

---

### Chapter

Represents a chapter or section in the BoQ hierarchy.

```python
class Chapter(BaseModel):
    id: str              # Chapter identifier
    title: str           # Chapter title
    items: List[BoQItem] # Items in this chapter
```

**Example:**
```json
{
  "id": "CIVIL",
  "title": "Civil Works",
  "items": [...]
}
```

---

### BoQ

Top-level Bill of Quantities document.

```python
class BoQ(BaseModel):
    project_title: str        # Project name
    version: Optional[str]    # BoQ version (V2/V3)
    chapters: List[Chapter]   # All chapters
    technology: Optional[str] # Project technology (PV/BESS/Wind)
    created_at: Optional[str] # Creation timestamp
```

**Example:**
```json
{
  "project_title": "Solar Farm Project",
  "version": "V3",
  "chapters": [...],
  "technology": "PV",
  "created_at": "2024-07-15T10:30:00Z"
}
```

---

## Mapping Models

### V3Suggestion

A suggested V3 item that could match a V2 item.

```python
class V3Suggestion(BaseModel):
    id: str                   # V3 item ID
    description: str          # V3 description
    unit: Optional[str]       # V3 unit
    quantity: Optional[float] # V3 quantity
    unit_price: Optional[float] # V3 price
    score: float              # Similarity score (0-1)
    reasoning: str            # Why this is a good match
    source: str               # 'LLM' or 'embedding'
    chapter: Optional[str]    # V3 chapter
    subchapter: Optional[str] # V3 subchapter
```

**Score Interpretation:**
- `0.9-1.0` - Excellent match
- `0.7-0.9` - Good match
- `0.5-0.7` - Moderate match
- `< 0.5` - Poor match

---

### MappingItem

Maps a V2 item to V3 suggestions.

```python
class MappingItem(BaseModel):
    v2_item_id: str                    # V2 item ID
    v2_description: str                # V2 description
    best_match_v3_id: Optional[str]    # Best V3 match
    top_5_suggestions: List[V3Suggestion] # Top 5 matches
    status: str = "pending"            # confirmed/rejected/pending
    comment: str = ""                  # User comment
```

**Status Values:**
- `pending` - Not reviewed
- `confirmed` - User approved
- `rejected` - User rejected all suggestions

**Example:**
```json
{
  "v2_item_id": "CIVIL.EXCAVATION.01",
  "v2_description": "Bulk excavation",
  "best_match_v3_id": "EXC-CIV-010",
  "top_5_suggestions": [
    {
      "id": "EXC-CIV-010",
      "description": "Excavation in soft soil",
      "score": 0.95,
      "reasoning": "Exact match",
      "source": "LLM"
    }
  ],
  "status": "pending",
  "comment": ""
}
```

---

### MappingReport

Complete mapping report for a job.

```python
class MappingReport(BaseModel):
    project_title: str           # Project name
    mappings: List[MappingItem]  # All mappings
    created_at: Optional[str]    # Report creation time
    statistics: Optional[dict]   # Summary stats
```

**Statistics Fields:**
```json
{
  "total_items": 1000,
  "confirmed": 750,
  "rejected": 50,
  "pending": 200,
  "avg_confidence": 0.85
}
```

---

## Job Models

### Job

Tracks processing job status.

```python
class Job(BaseModel):
    id: str                    # Job UUID
    status: JobStatus          # pending/processing/completed/failed
    technology: str            # PV/BESS/Wind
    created_at: datetime       # Creation time
    stage: ProcessingStage     # Current pipeline stage
    progress: float            # 0-100 percentage
    message: str               # Status message
    error: Optional[str]       # Error details if failed
```

**JobStatus Enum:**
```python
class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
```

**ProcessingStage Enum:**
```python
class ProcessingStage(str, Enum):
    CONVERTING_PDF = "converting_pdf"
    EXTRACTING_TEXT = "extracting_text"
    ALIGNING_CHAPTERS = "aligning_chapters"
    VECTOR_INDEXING = "vector_indexing"
    MAPPING_ITEMS = "mapping_items"
    GENERATING_REPORT = "generating_report"
    DONE = "done"
```

---

## Feedback Models

### MappingCorrection

User correction for a single mapping.

```python
class MappingCorrection(BaseModel):
    v2_item_id: str              # V2 item being corrected
    selected_v3_id: Optional[str] # User's chosen V3 match
    status: str                  # confirmed/rejected/pending
    comment: Optional[str]       # User's comment
```

---

### FeedbackSubmission

Complete feedback submission.

```python
class FeedbackSubmission(BaseModel):
    job_id: str                           # Related job
    corrections: List[MappingCorrection]  # All corrections
```

**Example:**
```json
{
  "job_id": "abc123-def456",
  "corrections": [
    {
      "v2_item_id": "CIVIL.EXCAVATION.01",
      "selected_v3_id": "EXC-CIV-010",
      "status": "confirmed",
      "comment": "Correct match"
    }
  ]
}
```

---

## Validation Rules

### Item ID Format

Item IDs must follow pattern: `{CATEGORY}.{SUBCATEGORY}.{NUMBER}`

**Valid:**
- `CIVIL.EXCAVATION.01`
- `ELEC.CABLE.MV.001`
- `PV.MODULE.INV.05`

**Invalid:**
- `excavation-01` (no category)
- `CIVIL.001` (missing subcategory)

### Price Validation

```python
@validator('unit_price')
def validate_price(cls, v):
    if v is not None and v < 0:
        raise ValueError('Price cannot be negative')
    return v
```

### Quantity Validation

```python
@validator('quantity')
def validate_quantity(cls, v):
    if v is not None and v <= 0:
        raise ValueError('Quantity must be positive')
    return v
```

---

## Serialization

### To JSON

```python
boq = BoQ(...)
json_str = boq.model_dump_json(indent=2)
```

### From JSON

```python
boq = BoQ.model_validate_json(json_str)
```

### To Dict

```python
boq_dict = boq.model_dump()
```

---

## Database Schema (Future)

Current implementation uses in-memory storage. Proposed database schema:

```sql
CREATE TABLE jobs (
    id UUID PRIMARY KEY,
    status VARCHAR(20),
    technology VARCHAR(10),
    created_at TIMESTAMP,
    stage VARCHAR(30),
    progress FLOAT,
    message TEXT,
    error TEXT
);

CREATE TABLE mappings (
    id UUID PRIMARY KEY,
    job_id UUID REFERENCES jobs(id),
    v2_item_id VARCHAR(100),
    v2_description TEXT,
    best_match_v3_id VARCHAR(100),
    status VARCHAR(20),
    comment TEXT
);

CREATE TABLE suggestions (
    id UUID PRIMARY KEY,
    mapping_id UUID REFERENCES mappings(id),
    v3_item_id VARCHAR(100),
    score FLOAT,
    reasoning TEXT,
    source VARCHAR(20)
);
```

---

## Usage Examples

### Creating a BoQ

```python
from models.boq_models import BoQ, Chapter, BoQItem

item = BoQItem(
    id="CIVIL.EXCAVATION.01",
    description="Bulk excavation",
    unit="m³",
    quantity=500.0
)

chapter = Chapter(
    id="CIVIL",
    title="Civil Works",
    items=[item]
)

boq = BoQ(
    project_title="My Project",
    version="V2",
    chapters=[chapter]
)
```

### Creating a Mapping Report

```python
from models.boq_models import MappingReport, MappingItem, V3Suggestion

suggestion = V3Suggestion(
    id="EXC-CIV-010",
    description="Excavation",
    score=0.95,
    reasoning="Exact match",
    source="LLM"
)

mapping = MappingItem(
    v2_item_id="CIVIL.EXCAVATION.01",
    v2_description="Bulk excavation",
    best_match_v3_id="EXC-CIV-010",
    top_5_suggestions=[suggestion]
)

report = MappingReport(
    project_title="My Project",
    mappings=[mapping]
)
```

---

## Type Safety Benefits

Pydantic provides:
- ✅ **Automatic validation** on model creation
- ✅ **Type hints** for IDE autocomplete
- ✅ **Serialization/deserialization** to/from JSON
- ✅ **Clear error messages** on validation failures
- ✅ **Documentation** via model schema

**Example Error:**
```python
BoQItem(id="CIVIL.001", quantity=-10)
# ValidationError: quantity must be positive
```
