import os
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

# Configuración de Azure OpenAI - CHAT
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_KEY", "")
AZURE_OPENAI_DEPLOYMENT = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")

# Configuración de Azure OpenAI - EMBEDDINGS
AZURE_OPENAI_ENDPOINT_EMBEDDING = os.getenv("AZURE_OPENAI_ENDPOINT_EMBEDDING", "")
AZURE_OPENAI_KEY_EMBEDDING = os.getenv("AZURE_OPENAI_KEY_EMBEDDING", "")
AZURE_OPENAI_DEPLOYMENT_EMBEDDING = os.getenv("AZURE_OPENAI_DEPLOYMENT_EMBEDDING", "text-embedding-ada-002")
AZURE_OPENAI_API_VERSION_EMBEDDING = os.getenv("AZURE_OPENAI_API_VERSION_EMBEDDING", "2024-02-15-preview")

# Validación de configuración básica
if not AZURE_OPENAI_ENDPOINT or not AZURE_OPENAI_KEY:
    print("[WARN] Variables de Azure OpenAI (CHAT) no configuradas completamente.")

if not AZURE_OPENAI_ENDPOINT_EMBEDDING or not AZURE_OPENAI_KEY_EMBEDDING:
    print("[WARN] Variables de Azure OpenAI (EMBEDDINGS) no configuradas completamente.")
