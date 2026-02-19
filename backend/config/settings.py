import os
from dotenv import load_dotenv

# Load .env from the backend directory (where this settings.py lives)
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_BACKEND_DIR, ".env"))

# =============================================================================
# Azure OpenAI - CHAT (GPT-4)
# Used by: services/openai_extractor.py
# =============================================================================
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY", "")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")

# Hybrid Model Strategy
# FAST: For simple extractions, summaries, and high-volume tasks (Speed/Cost)
AZURE_OPENAI_DEPLOYMENT_FAST = os.getenv("AZURE_OPENAI_DEPLOYMENT_FAST", AZURE_OPENAI_DEPLOYMENT)
# REASONING: For complex mapping, CoT, and final decisions (Precision)
AZURE_OPENAI_DEPLOYMENT_REASONING = os.getenv("AZURE_OPENAI_DEPLOYMENT_REASONING", AZURE_OPENAI_DEPLOYMENT)

# =============================================================================
# Azure OpenAI - EMBEDDINGS (text-embedding-ada-002)
# Used by: services/vector_engine.py
# These are REQUIRED and must be set explicitly — no fallback to chat vars.
# =============================================================================
AZURE_OPENAI_ENDPOINT_EMBEDDING = os.getenv("AZURE_OPENAI_ENDPOINT_EMBEDDING", "")
AZURE_OPENAI_KEY_EMBEDDING = os.getenv("AZURE_OPENAI_KEY_EMBEDDING", "")
AZURE_OPENAI_DEPLOYMENT_EMBEDDING = os.getenv("AZURE_OPENAI_DEPLOYMENT_EMBEDDING", "text-embedding-ada-002")
AZURE_OPENAI_API_VERSION_EMBEDDING = os.getenv("AZURE_OPENAI_API_VERSION_EMBEDDING", "2024-02-15-preview")

# =============================================================================
# Authentication & Security
# Used by: boq/api/auth.py
# =============================================================================
SECRET_KEY = os.getenv("SECRET_KEY", "super_secret_key_change_me_in_prod")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# =============================================================================
# CORS
# Used by: boq/api/main.py
# =============================================================================
ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",")

# =============================================================================
# Performance & Cache
# Used by: services/vector_engine.py
# =============================================================================
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "16"))
CACHE_DIRECTORY = os.getenv(
    "CACHE_DIRECTORY",
    os.path.join(_BACKEND_DIR, ".cache", "embeddings")
)
# Weight applied to the spatial neighbor similarity boost (0.0 to disable)
SPATIAL_CONTEXT_WEIGHT = float(os.getenv("SPATIAL_CONTEXT_WEIGHT", "0.08"))

# =============================================================================
# Feature Flags
# =============================================================================
ENABLE_VALIDATION = os.getenv("ENABLE_VALIDATION", "true").lower() == "false"
ENABLE_SPATIAL_CONTEXT = os.getenv("ENABLE_SPATIAL_CONTEXT", "true").lower() == "false"
ENABLE_FEW_SHOT_PROMPTS = os.getenv("ENABLE_FEW_SHOT_PROMPTS", "true").lower() == "false"

# =============================================================================
# Environment
# =============================================================================
ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

# =============================================================================
# Startup Validation
# =============================================================================
if not AZURE_OPENAI_ENDPOINT or not AZURE_OPENAI_KEY:
    print("[WARN] AZURE_OPENAI_ENDPOINT or AZURE_OPENAI_KEY not set — chat/extraction will fail.")

if not AZURE_OPENAI_ENDPOINT_EMBEDDING or not AZURE_OPENAI_KEY_EMBEDDING:
    print("[WARN] AZURE_OPENAI_ENDPOINT_EMBEDDING or AZURE_OPENAI_KEY_EMBEDDING not set — embeddings will fail.")
