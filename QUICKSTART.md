# 🚀 Guía de Inicio Rápido - Sistema BoQ

## Instalación (5 minutos)

### 1. Instalar dependencias
```bash
cd c:\Users\rorti\Desktop\DeveloperRub\Antigravity\boq
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configurar credenciales
```bash
copy .env.example .env
# Edita .env con tus credenciales de Azure OpenAI
```

### 3. Verificar configuración
```bash
python verify_setup.py
```

## Uso Básico

### Primera Ejecución
```bash
# 1. Coloca tus PDFs
# Data/Legacy/v2.pdf (versión legacy)
# Data/Standard/v3.pdf (versión template)

# 2. Ejecuta el pipeline
python boq_pipeline.py

# 3. Revisa el reporte generado
# boq_extractor_embeddings/outputs/extractions/final_mapping_report.json
```

### Entrenamiento (Opcional)
```bash
# Revisa y corrige mapeos
python train_model.py

# Re-ejecuta para ver mejoras
python boq_pipeline.py
```

## Scripts Disponibles

| Script | Descripción |
|--------|-------------|
| `boq_pipeline.py` | Pipeline principal de extracción y mapeo |
| `train_model.py` | Entrenamiento interactivo con feedback humano |
| `verify_setup.py` | Verificación de configuración |
| `examples.py` | Ejemplos de uso programático |

## Estructura de Salida

```
boq_extractor_embeddings/outputs/
├── extractions/
│   ├── v2.json                      # BoQ V2 extraído
│   ├── v3.json                      # BoQ V3 extraído
│   └── final_mapping_report.json   # Reporte de mapeo
└── feedback_memory.json             # Base de datos de correcciones
```

## Resolución de Problemas

### Error: "Variables de Azure OpenAI no configuradas"
✅ Verifica que `.env` existe y tiene las credenciales correctas

### Error: "No se encuentra el archivo PDF"
✅ Coloca los PDFs en `Data/Legacy/v2.pdf` y `Data/Standard/v3.pdf`

### Los embeddings tardan mucho
✅ Normal en primera ejecución (se generan todos los embeddings)

## Próximos Pasos

1. ✅ Ejecuta `verify_setup.py` para confirmar configuración
2. ✅ Prueba con tus PDFs reales
3. ✅ Revisa el reporte generado
4. ✅ Entrena el sistema con correcciones
5. ✅ Re-ejecuta para ver mejoras

## Soporte

Consulta el [README.md](README.md) completo para documentación detallada.
