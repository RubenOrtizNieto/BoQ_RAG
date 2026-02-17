"""
Script de verificación de configuración del sistema BoQ.
Ejecuta este script para verificar que todo está correctamente configurado.
"""

import os
import sys
from pathlib import Path

def check_environment():
    """Verifica que las variables de entorno estén configuradas."""
    print("\n" + "="*80)
    print("VERIFICACION DE CONFIGURACION")
    print("="*80 + "\n")
    
    print("1. Verificando variables de entorno...")
    
    # Intentar cargar .env
    env_file = Path(".env")
    if not env_file.exists():
        print("   [X] Archivo .env no encontrado")
        print("      Copia .env.example a .env y configura tus credenciales")
        return False
    
    print("   [OK] Archivo .env encontrado")
    
    # Cargar variables
    try:
        from dotenv import load_dotenv
        load_dotenv()
        
        from config.settings import (
            AZURE_OPENAI_ENDPOINT,
            AZURE_OPENAI_KEY,
            AZURE_OPENAI_DEPLOYMENT,
            AZURE_OPENAI_ENDPOINT_EMBEDDING,
            AZURE_OPENAI_KEY_EMBEDDING,
            AZURE_OPENAI_DEPLOYMENT_EMBEDDING
        )
        
        # Chat
        if not AZURE_OPENAI_ENDPOINT or not AZURE_OPENAI_KEY:
            print("   [X] Variables Chat (AZURE_OPENAI_ENDPOINT/KEY) no configuradas")
            return False
        print(f"   [OK] Chat Endpoint: {AZURE_OPENAI_ENDPOINT[:30]}...")
        print(f"   [OK] Chat Model: {AZURE_OPENAI_DEPLOYMENT}")

        # Embeddings
        if not AZURE_OPENAI_ENDPOINT_EMBEDDING or not AZURE_OPENAI_KEY_EMBEDDING:
            print("   [X] Variables Embeddings (AZURE_OPENAI_ENDPOINT_EMBEDDING/KEY) no configuradas")
            return False
        print(f"   [OK] Embedding Endpoint: {AZURE_OPENAI_ENDPOINT_EMBEDDING[:30]}...")
        print(f"   [OK] Embedding Model: {AZURE_OPENAI_DEPLOYMENT_EMBEDDING}")
        
    except Exception as e:
        print(f"   [X] Error al cargar manipulacion: {e}")
        return False
    
    return True

def check_directories():
    """Verifica que los directorios necesarios existan."""
    print("\n2. Verificando estructura de directorios...")
    
    required_dirs = [
        "Data/Legacy",
        "Data/Standard",
        "models",
        "services",
        "config"
    ]
    
    all_exist = True
    for dir_path in required_dirs:
        if os.path.exists(dir_path):
            print(f"   [OK] {dir_path}")
        else:
            print(f"   [X] {dir_path} no existe")
            all_exist = False
    
    return all_exist

def check_data_files():
    """Verifica que existan archivos PDF de prueba."""
    print("\n3. Verificando archivos de datos...")
    
    v2_pdf = Path("Data/Legacy/v2.pdf")
    v3_pdf = Path("Data/Standard/v3.pdf")
    
    has_files = True
    
    if v2_pdf.exists():
        size_mb = v2_pdf.stat().st_size / (1024 * 1024)
        print(f"   [OK] V2 Legacy: {v2_pdf} ({size_mb:.2f} MB)")
    else:
        print(f"   [!]  V2 Legacy: No encontrado en {v2_pdf}")
        print(f"      Coloca tu archivo PDF legacy aqui para ejecutar el pipeline")
        has_files = False
    
    if v3_pdf.exists():
        size_mb = v3_pdf.stat().st_size / (1024 * 1024)
        print(f"   [OK] V3 Template: {v3_pdf} ({size_mb:.2f} MB)")
    else:
        print(f"   [!]  V3 Template: No encontrado en {v3_pdf}")
        print(f"      Coloca tu archivo PDF template aqui para ejecutar el pipeline")
        has_files = False
    
    return has_files

def check_dependencies():
    """Verifica que las dependencias esten instaladas."""
    print("\n4. Verificando dependencias de Python...")
    
    required_packages = {
        'pydantic': 'pydantic',
        'dotenv': 'python-dotenv',
        'pdfplumber': 'pdfplumber',
        'openai': 'openai',
        'numpy': 'numpy',
        'pandas': 'pandas',
        'openpyxl': 'openpyxl'
    }
    
    all_installed = True
    
    for import_name, package_name in required_packages.items():
        try:
            if import_name == 'dotenv':
                __import__('dotenv')
            else:
                __import__(import_name)
            print(f"   [OK] {package_name}")
        except ImportError:
            print(f"   [X] {package_name} no instalado")
            all_installed = False
    
    if not all_installed:
        print("\n   Ejecuta: pip install -r requirements.txt")
    
    return all_installed

def test_openai_connection():
    """Prueba la conexion con Azure OpenAI."""
    print("\n5. Probando conexion con Azure OpenAI (Embeddings)...")
    
    try:
        from openai import AzureOpenAI
        from config.settings import (
            AZURE_OPENAI_ENDPOINT_EMBEDDING,
            AZURE_OPENAI_KEY_EMBEDDING,
            AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
            AZURE_OPENAI_API_VERSION_EMBEDDING
        )
        
        client = AzureOpenAI(
            api_key=AZURE_OPENAI_KEY_EMBEDDING,
            api_version=AZURE_OPENAI_API_VERSION_EMBEDDING,
            azure_endpoint=AZURE_OPENAI_ENDPOINT_EMBEDDING
        )
        
        # Probar embedding simple
        response = client.embeddings.create(
            model=AZURE_OPENAI_DEPLOYMENT_EMBEDDING,
            input="test"
        )
        
        print(f"   [OK] Conexion exitosa")
        print(f"   [OK] Embedding generado: dimension {len(response.data[0].embedding)}")
        return True
        
    except Exception as e:
        print(f"   [X] Error de conexion: {e}")
        return False

def main():
    """Ejecuta todas las verificaciones."""
    
    results = {
        "Configuración": check_environment(),
        "Directorios": check_directories(),
        "Archivos de Datos": check_data_files(),
        "Dependencias": check_dependencies()
    }
    
    # Solo probar conexión si la configuración es correcta
    if results["Configuración"] and results["Dependencias"]:
        results["Conexión Azure"] = test_openai_connection()
    else:
        results["Conexión Azure"] = False
        print("\n5. Probando conexion con Azure OpenAI...")
        print("   [>>]  Saltado (primero configura el entorno y las dependencias)")
    
    # Resumen
    print("\n" + "="*80)
    print("[i] RESUMEN DE VERIFICACION")
    print("="*80 + "\n")
    
    for check, passed in results.items():
        status = "[OK]" if passed else "[X] "
        print(f"   {status} {check}")
    
    all_passed = all(results.values())
    
    if all_passed:
        print("\n" + "="*74)
        print("TODO CONFIGURADO CORRECTAMENTE - LISTO PARA EJECUTAR EL PIPELINE")
        print("="*74 + "\n")
        print("Proximos pasos:")
        print("   1. Coloca tus PDFs en Data/Legacy/v2.pdf y Data/Standard/v3.pdf")
        print("   2. Ejecuta: python boq_pipeline.py")
        print("   3. Revisa y entrena: python train_model.py")
    else:
        print("\n" + "="*74)
        print("CONFIGURACION INCOMPLETA - REVISA LOS ERRORES ANTERIORES")
        print("="*74 + "\n")
        print("Consulta el README.md para instrucciones detalladas.")
    
    print()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[!] Verificación cancelada.")
        sys.exit(0)
    except Exception as e:
        print(f"\n[X] Error inesperado: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
