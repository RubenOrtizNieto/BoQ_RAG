# Backend API Reference

Base URL: `http://127.0.0.1:8000`

## Authentication

All endpoints (except `/token`) require Bearer token authentication.

### Get Access Token

```http
POST /token
Content-Type: application/x-www-form-urlencoded

username=demo&password=demo123
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

**Use token in requests:**
```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

### Get Current User

```http
GET /users/me
Authorization: Bearer {token}
```

**Response:**
```json
{
  "username": "demo",
  "email": "demo@example.com",
  "full_name": "Demo User"
}
```

---

## File Processing

### Upload Files

Upload V2 and V3 BoQ files for processing.

```http
POST /upload
Authorization: Bearer {token}
Content-Type: multipart/form-data

file_v2: <PDF/Excel file>
file_v3: <PDF/Excel file> (optional)
technology: PV|BESS|Wind
```

**Response:**
```json
{
  "id": "abc123-def456",
  "status": "processing",
  "technology": "PV",
  "created_at": "2024-07-15T10:30:00Z",
  "stage": "converting_pdf",
  "progress": 0,
  "message": "Starting processing..."
}
```

**Stages:**
- `converting_pdf` - Converting PDFs to images
- `extracting_text` - OCR text extraction
- `aligning_chapters` - Chapter alignment
- `vector_indexing` - Creating vector embeddings
- `mapping_items` - Mapping V2 to V3 items
- `generating_report` - Creating output report
- `done` - Processing complete

### Get Job Status

Poll for job progress updates.

```http
GET /status/{job_id}
Authorization: Bearer {token}
```

**Response:**
```json
{
  "id": "abc123-def456",
  "status": "processing",
  "stage": "mapping_items",
  "progress": 75,
  "message": "Mapping 850/1000 items..."
}
```

**Status values:**
- `pending` - Queued
- `processing` - In progress
- `completed` - Finished successfully
- `failed` - Error occurred

### Download Excel Result

Download the mapped BoQ as Excel file.

```http
GET /result/{job_id}
Authorization: Bearer {token}
```

**Response:** Excel file download

### Get JSON Result

Get the mapping report as JSON.

```http
GET /result/{job_id}/json
Authorization: Bearer {token}
```

**Response:**
```json
{
  "project_title": "Job abc123-def456",
  "mappings": [
    {
      "v2_item_id": "CIVIL.EXCAVATION.01",
      "v2_description": "Bulk excavation in soft soil",
      "best_match_v3_id": "EXC-CIV-010",
      "top_5_suggestions": [
        {
          "v3_item_id": "EXC-CIV-010",
          "v3_description": "Excavation in soft soil",
          "score": 0.95,
          "reasoning": "Exact match for excavation type and soil conditions",
          "source": "LLM",
          "v3_chapter": "Civil Works",
          "v3_subchapter": "Earthworks"
        }
      ]
    }
  ]
}
```

---

## Feedback

### Submit Feedback

Submit user corrections and feedback.

```http
POST /feedback/{job_id}
Authorization: Bearer {token}
Content-Type: application/json

{
  "job_id": "abc123-def456",
  "corrections": [
    {
      "v2_item_id": "CIVIL.EXCAVATION.01",
      "selected_v3_id": "EXC-CIV-010",
      "status": "confirmed",
      "comment": "Correct match"
    },
    {
      "v2_item_id": "CIVIL.BACKFILL.03",
      "selected_v3_id": null,
      "status": "rejected",
      "comment": "No suitable match in V3"
    }
  ]
}
```

**Response:**
```json
{
  "message": "Feedback saved successfully",
  "corrections_count": 2
}
```

**Correction status values:**
- `confirmed` - User approved the mapping
- `rejected` - User rejected all suggestions
- `pending` - Not yet reviewed

---

## Legacy Endpoints

### Process BoQ (Legacy)

Legacy endpoint for backward compatibility.

```http
POST /process-boq
Authorization: Bearer {token}
Content-Type: multipart/form-data

file_v2: <file>
file_v3: <file>
```

### Confirm Mappings (Legacy)

Legacy endpoint for mapping confirmation.

```http
POST /confirm-mappings
Authorization: Bearer {token}
Content-Type: application/json

{
  "job_id": "abc123",
  "mappings": [...]
}
```

---

## Error Responses

**401 Unauthorized:**
```json
{
  "detail": "Not authenticated"
}
```

**404 Not Found:**
```json
{
  "detail": "Job not found"
}
```

**422 Validation Error:**
```json
{
  "detail": [
    {
      "loc": ["body", "file_v2"],
      "msg": "field required",
      "type": "value_error.missing"
    }
  ]
}
```

**500 Internal Server Error:**
```json
{
  "detail": "Internal server error: {error message}"
}
```

---

## Rate Limits

Current implementation has no rate limits. For production deployment, consider implementing:
- Request rate limiting per user
- Concurrent job limits
- File size limits (currently unlimited)

---

## Interactive Documentation

Visit http://127.0.0.1:8000/docs for interactive Swagger UI documentation where you can:
- Test endpoints directly
- View request/response schemas
- See authentication requirements
- Download OpenAPI spec
