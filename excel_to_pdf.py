# excel_to_pdf.py
import os
import sys
import time
import win32com.client
import pythoncom

def convert_excel_to_pdf(input_excel_path, output_pdf_path):
    """
    Convierte un archivo Excel a PDF de manera robusta.
    Usa una instancia NUEVA de Excel (DispatchEx) para evitar conflictos.
    """
    excel = None
    workbook = None
    
    # Rutas absolutas
    abs_input = os.path.abspath(input_excel_path)
    abs_output = os.path.abspath(output_pdf_path)

    if not os.path.exists(abs_input):
        print(f"❌ Error: No se encuentra el archivo: {abs_input}")
        return

    try:
        # Inicializar contexto COM (necesario si se corre en hilos o entornos complejos)
        pythoncom.CoInitialize()
        
        print(f"🔄 Iniciando Excel (Instancia Fresca) para: {os.path.basename(input_excel_path)}...")
        # DispatchEx FUERZA una nueva instancia de Excel, ignorando las que estén colgadas
        excel = win32com.client.DispatchEx("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = False
        excel.ScreenUpdating = False # Mejora rendimiento y estabilidad

        workbook = excel.Workbooks.Open(abs_input)
        
        print("   🔓 Ajustando formato y visibilidad...")
        
        for sheet in workbook.Sheets:
            sheet.Visible = -1 # xlSheetVisible
            sheet.Activate()
            
            # Desocultar todo
            used_range = sheet.UsedRange
            used_range.Columns.Hidden = False
            used_range.Rows.Hidden = False
            
            # Ajustar a una página
            sheet.PageSetup.Zoom = False
            sheet.PageSetup.FitToPagesWide = 1
            sheet.PageSetup.FitToPagesTall = 1
            
            # Márgenes (0.25 inches)
            margin = excel.InchesToPoints(0.25)
            sheet.PageSetup.LeftMargin = margin
            sheet.PageSetup.RightMargin = margin
            sheet.PageSetup.TopMargin = excel.InchesToPoints(0.5)
            sheet.PageSetup.BottomMargin = excel.InchesToPoints(0.5)

        print("   📄 Exportando a PDF...")
        # Borrar PDF previo si existe para evitar conflictos de escritura
        if os.path.exists(abs_output):
            os.remove(abs_output)
            
        workbook.ExportAsFixedFormat(0, abs_output)
        print(f"✅ Conversión completada: {abs_output}")

    except Exception as e:
        print(f"❌ Error CRÍTICO durante la conversión: {e}")
        # Intentar imprimir traceback si es un error COM
        import traceback
        traceback.print_exc()
        
    finally:
        # Limpieza agresiva de recursos
        print("   🧹 Limpiando recursos de Excel...")
        try:
            if workbook:
                workbook.Close(SaveChanges=False)
        except: pass
        
        try:
            if excel:
                excel.Quit()
                del excel # Liberar referencia COM
        except: pass
        
        pythoncom.CoUninitialize()
        # Pequeña pausa para dejar que Windows mate el proceso
        time.sleep(1)

if __name__ == "__main__":
    # Archivos Harcoded por el usuario
    input_file_v2 = "Data/250828-CCS-BoQ WF-mapped-Castelluccio & Valleverde.xlsx"
    output_file_v2 = "Data/pdf/250828-CCS-BoQ WF-mapped-Castelluccio & Valleverde.pdf"
    
    input_file_v3 = "Data/BoQ_EPC_Wind Power Plant.xlsx" 
    output_file_v3 = "Data/pdf/BoQ_EPC_Wind Power Plant.pdf"
    
    # Crear directorio pdf si no existe
    os.makedirs(os.path.dirname(output_file_v2), exist_ok=True)

    print("--- INICIO DE CONVERSIÓN V2 ---")
    convert_excel_to_pdf(input_file_v2, output_file_v2)
    
    print("\n--- INICIO DE CONVERSIÓN V3 ---")
    convert_excel_to_pdf(input_file_v3, output_file_v3)
