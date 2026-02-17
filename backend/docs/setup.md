# Backend Setup Guide

## Prerequisites

- **Python**: 3.9 or higher
- **pip**: Python package manager
- **Virtual environment**: Recommended for isolation

## Installation Steps

### 1. Navigate to Backend Directory

```bash
cd backend
```

### 2. Create Virtual Environment

**Linux/Mac:**
```bash
python -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

**Core Dependencies:**
- `fastapi` - Web framework
- `uvicorn` - ASGI server
- `pydantic` - Data validation
- `python-multipart` - File upload support
- `python-jose` - JWT authentication
- `passlib` - Password hashing

### 4. Configure Environment Variables

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` and configure:

```env
# Azure OpenAI
AZURE_OPENAI_API_KEY=your_api_key_here
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=your-deployment-name
AZURE_OPENAI_API_VERSION=2024-02-15-preview

# Embedding Model
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSION=1536

# Vector Database (if using)
CHROMA_PERSIST_DIRECTORY=./boq_extractor_embeddings
```

### 5. Verify Setup

Run the verification script:

```bash
python verify_setup.py
```

This will check:
- ✓ Python version
- ✓ Dependencies installed
- ✓ Environment variables set
- ✓ Azure OpenAI connection

## Running the Server

### Development Mode

```bash
python -m uvicorn boq.api.main:app --reload --host 127.0.0.1 --port 8000
```

**Options:**
- `--reload` - Auto-reload on code changes
- `--host` - Server host (default: 127.0.0.1)
- `--port` - Server port (default: 8000)

### Production Mode

```bash
python -m uvicorn boq.api.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Verify Server Running

Open http://127.0.0.1:8000/docs to see the API documentation.

## Project Structure

```
backend/
├── boq/                    # Main API package
│   └── api/
│       ├── main.py         # FastAPI app & routes
│       ├── service.py      # Job management
│       ├── wrapper.py      # Pipeline wrapper
│       └── auth.py         # Authentication
├── services/               # Business logic
│   ├── openai_extractor.py
│   ├── vector_engine.py
│   ├── feedback_service.py
│   └── ...
├── models/                 # Data models
│   └── boq_models.py
├── tests/                  # Test suite
├── config/                 # Configuration
├── requirements.txt        # Dependencies
└── .env                    # Environment vars
```

## Common Issues

### Import Errors

**Problem:** `ModuleNotFoundError: No module named 'boq'`

**Solution:** Make sure you're running commands from the `backend/` directory:
```bash
cd backend
python -m uvicorn boq.api.main:app --reload
```

### Azure OpenAI Connection Failed

**Problem:** Cannot connect to Azure OpenAI

**Solutions:**
1. Verify API key in `.env`
2. Check endpoint URL format
3. Ensure deployment name is correct
4. Verify API version compatibility

### Port Already in Use

**Problem:** `Address already in use`

**Solution:** Kill process on port 8000 or use different port:
```bash
# Use different port
python -m uvicorn boq.api.main:app --port 8001
```

## Next Steps

- Read [API Documentation](./api.md) for endpoint details
- Read [Pipeline Documentation](./pipeline.md) to understand processing flow
- Read [Models Documentation](./models.md) for data structures
