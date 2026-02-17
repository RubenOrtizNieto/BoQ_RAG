# BoQ Digitalization System

> AI-powered Bill of Quantities mapping and digitalization platform

## Overview

The BoQ Digitalization System automates the process of mapping legacy Bill of Quantities (V2) to modernized templates (V3) using AI-powered similarity matching and reasoning. The system combines vector embeddings, large language models, and user feedback to provide accurate, intelligent mappings with detailed explanations.

**Key Features:**
- 📄 **PDF/Excel Processing** - Extract and structure BoQ data from documents
- 🤖 **AI-Powered Matching** - Use embeddings + LLM for intelligent suggestions
- ✅ **Interactive Review** - User-friendly interface for reviewing and correcting mappings
- 💾 **Feedback Learning** - System improves over time with user corrections
- 🎯 **Demo Mode** - Test and demonstrate without backend dependency

---

## Quick Start

### Prerequisites

- **Backend:** Python 3.9+, pip
- **Frontend:** Node.js 18+, npm
- **API Keys:** Azure OpenAI API access

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your Azure OpenAI credentials

# Run server
python -m uvicorn boq.api.main:app --reload
```

Backend will run on http://127.0.0.1:8000

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

Frontend will run on http://localhost:3000

---

## Project Structure

```
boq/
├── backend/              # Python FastAPI backend
│   ├── boq/             # API package
│   ├── services/        # Business logic
│   ├── models/          # Data models
│   ├── tests/           # Test suite
│   ├── docs/            # Backend documentation
│   └── requirements.txt
│
├── frontend/            # Next.js React frontend
│   ├── src/
│   │   ├── app/        # Next.js routes
│   │   ├── components/ # React components
│   │   ├── lib/        # Utilities
│   │   └── types/      # TypeScript types
│   ├── docs/           # Frontend documentation
│   └── package.json
│
└── README.md           # This file
```

---

## Architecture

### Backend (FastAPI + Python)

**Technology Stack:**
- FastAPI for REST API
- Pydantic for data validation
- Azure OpenAI for AI capabilities
- ChromaDB for vector storage
- uvicorn as ASGI server

**Core Components:**
1. **File Processing** - Extract BoQ data from PDFs/Excel
2. **Vector Engine** - Generate and query embeddings
3. **LLM Refinement** - GPT-4 reasoning for mappings
4. **Feedback System** - Learn from user corrections
5. **Job Management** - Track processing status

### Frontend (Next.js + React)

**Technology Stack:**
- Next.js 15 with App Router
- React 18 with TypeScript
- Tailwind CSS for styling
- shadcn/ui component library
- Axios for API communication

**Key Features:**
1. **Dashboard** - Overview and recent activity
2. **Process Upload** - File upload with progress tracking
3. **Review Interface** - Interactive mapping Review
4. **Demo Mode** - Mock data for testing/demos
5. **Authentication** - Secure access control

---

## Documentation

### Backend Documentation

Located in `backend/docs/`:

- **[Setup Guide](./backend/docs/setup.md)** - Installation and configuration
- **[API Reference](./backend/docs/api.md)** - Endpoint documentation
- **[Pipeline Documentation](./backend/docs/pipeline.md)** - Processing flow
- **[Models Documentation](./backend/docs/models.md)** - Data structures

### Frontend Documentation

Located in `frontend/docs/`:

- **[Setup Guide](./frontend/docs/setup.md)** - Installation and development
- **[Component Library](./frontend/docs/components.md)** - UI components
- **[API Integration](./frontend/docs/api-integration.md)** - Backend communication

---

## Usage Flow

### 1. Upload Files

Navigate to **Nuevo Proceso** and upload:
- V2 BoQ (PDF or Excel) - Required
- V3 BoQ (PDF or Excel) - Optional
- Select technology (PV, BESS, Wind)

### 2. Processing

System automatically:
1. Extracts text from PDFs
2. Parses BoQ structure
3. Aligns chapters
4. Generates vector embeddings
5. Finds similar items
6. Refines with LLM reasoning

### 3. Review Mappings

In **Revisar BoQs**:
- View V2 item details
- See top 5 V3 suggestions with scores
- Read AI reasoning for each match
- Select best match or reject
- Add comments

### 4. Submit Feedback

System learns from your corrections to improve future mappings.

---

## Demo Mode

The application includes a **Demo Mode** that works without a backend connection:

**Toggle Location:** Header (top-right)

**Features:**
- ✅ Full UI functionality
- ✅ Mock data for all pages
- ✅ Simulated processing progress
- ✅ Sample mappings with AI reasoning
- ✅ LocalStorage persistence

**Use Cases:**
- Development without backend
- Testing UI changes
- Client demonstrations
- Training new users

---

## Development

### Running Tests

**Backend:**
```bash
cd backend
python -m pytest tests/ -v
```

**Frontend:**
```bash
cd frontend
npm run lint
npm run type-check
```

### Code Quality

**Backend:**
```bash
# Format code
black .

# Sort imports
isort .
```

**Frontend:**
```bash
# Lint
npm run lint

# Format (if using Prettier)
npm run format
```

---

## API Endpoints

### Authentication
- `POST /token` - Get access token
- `GET /users/me` - Get current user

### File Processing
- `POST /upload` - Upload files for processing
- `GET /status/{job_id}` - Check job status
- `GET /result/{job_id}` - Download Excel result
- `GET /result/{job_id}/json` - Get JSON result

### Feedback
- `POST /feedback/{job_id}` - Submit corrections

**Full API documentation:** http://127.0.0.1:8000/docs

---

## Technology Choices

### Why FastAPI?
- Fast performance (based on Starlette/Pydantic)
- Automatic OpenAPI documentation
- Native async support
- Type safety with Python type hints

### Why Next.js?
- Server-side rendering for better SEO
- File-based routing
- Built-in API routes
- Excellent developer experience

### Why ChromaDB?
- Easy vector storage
- Fast similarity search
- Lightweight and embeddable
- Good Python integration

### Why Azure OpenAI?
- Enterprise-grade reliability
- GDPR compliance
- Advanced models (GPT-4 Vision, embeddings)
- Better rate limits than public API

---

## Deployment

### Backend Deployment

**Option 1: Docker**
```dockerfile
FROM python:3.9
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "boq.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Option 2: Traditional Server**
```bash
gunicorn boq.api.main:app -w 4 -k uvicorn.workers.UvicornWorker
```

### Frontend Deployment

**Vercel (Recommended):**
```bash
vercel deploy
```

**Docker:**
```dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production
COPY . .
RUN npm run build
CMD ["npm", "start"]
```

---

## Environment Variables

### Backend (.env)

```env
AZURE_OPENAI_API_KEY=your_key
AZURE_OPENAI_ENDPOINT=https://your-endpoint.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=your_deployment
AZURE_OPENAI_API_VERSION=2024-02-15-preview
EMBEDDING_MODEL=text-embedding-3-small
```

### Frontend (.env.local)

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

---

## Contributing

### Pull Request Process

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

### Code Standards

- **Backend:** Follow PEP 8, use type hints
- **Frontend:** ESLint rules, TypeScript strict mode
- **Documentation:** Update docs for new features
- **Tests:** Add tests for new functionality

---

## Troubleshooting

### Backend Won't Start

**Problem:** Import errors

**Solution:** Ensure you're in `backend/` directory:
```bash
cd backend
python -m uvicorn boq.api.main:app --reload
```

### Frontend Port Conflict

**Problem:** Port 3000 already in use

**Solution:**
```bash
PORT=3001 npm run dev
```

### API Connection Failed

**Problem:** Frontend can't reach backend

**Solution:** Check `NEXT_PUBLIC_API_URL` in `.env.local` matches backend URL

---

## Performance

### Typical Processing Times

| Items | Extraction | Mapping | Total |
|-------|-----------|---------|-------|
| 100   | 30s       | 1min    | 2min  |
| 500   | 2min      | 5min    | 8min  |
| 1000  | 5min      | 10min   | 18min |

### Optimization Tips

1. Use batch processing for large files
2. Cache frequently used V3 catalogs  
3. Enable parallel LLM requests
4. Optimize vector database queries

---

## License

MIT License - See LICENSE file for details

---

## Support

- **Documentation:** See `/backend/docs` and `/frontend/docs`
- **Issues:** GitHub Issues
- **API Docs:** http://127.0.0.1:8000/docs

---

## Acknowledgments

- Azure OpenAI for AI capabilities
- shadcn/ui for beautiful components
- FastAPI framework
- Next.js team
