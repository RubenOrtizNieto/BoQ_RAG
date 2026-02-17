import sys
import os
from services.excel_feedback_processor import ExcelFeedbackProcessor
from services.feedback_service import FeedbackManager

def import_feedback():
    """
    Importa feedback desde un archivo Excel revisado.
    """
    if len(sys.argv) > 1:
        excel_path = sys.argv[1]
    else:
        excel_path = "Data/report_for_review.xlsx"

    print("\n" + "="*80)
    print("📥 IMPORTANDO FEEDBACK DESDE EXCEL")
    print("="*80)
    
    if not os.path.exists(excel_path):
        print(f"❌ No se encontró el archivo: {excel_path}")
        print("   Uso: python import_feedback_from_excel.py [ruta_al_excel]")
        return
    
    manager = FeedbackManager()
    processor = ExcelFeedbackProcessor(manager)
    
    try:
        stats = processor.process_excel(excel_path)
        
        print("\n📊 RESUMEN DE IMPORTACIÓN")
        print(f"   Filas procesadas: {stats['processed']}")
        print(f"   Correcciones agregadas: {stats['corrections_added']}")
        print(f"   Reglas Globales aprendidas: {stats['global_rules_added']}")
        print(f"   Filas saltadas (sin corrección): {stats['skipped']}")
        print(f"   Errores: {stats['errors']}")
        
        if stats['corrections_added'] > 0:
            print("\n✅ La base de conocimientos ha sido actualizada.")
            print("   Ejecuta nuevamente el pipeline para ver las mejoras.")
            
    except Exception as e:
        print(f"\n❌ Error fatal durante la importación: {e}")

    print("="*80 + "\n")

if __name__ == "__main__":
    import_feedback()
