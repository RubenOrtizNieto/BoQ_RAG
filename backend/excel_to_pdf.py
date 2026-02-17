# excel_to_pdf.py
import os
import sys
import time
import platform
import subprocess

def convert_excel_to_pdf(input_excel_path, output_pdf_path):
    """
    Convierte un archivo Excel a PDF de manera robusta y multiplataforma.
    - Windows: Usa COM (Excel.Application)
    - Linux: Usa LibreOffice (soffice)
    """
    # Rutas absolutas
    abs_input = os.path.abspath(input_excel_path)
    abs_output = os.path.abspath(output_pdf_path)

    if not os.path.exists(abs_input):
        print(f"❌ Error: No se encuentra el archivo: {abs_input}")
        return

    current_os = platform.system()
    
    if current_os == "Windows":
        _convert_windows(abs_input, abs_output)
    elif current_os == "Linux":
        _convert_linux(abs_input, abs_output)
    else:
        print(f"❌ SO no soportado para conversión directa: {current_os}")

def _convert_windows(abs_input, abs_output):
    import win32com.client
    import pythoncom

    excel = None
    workbook = None
    
    try:
        # Inicializar contexto COM (necesario si se corre en hilos o entornos complejos)
        pythoncom.CoInitialize()
        
        print(f"🔄 [Windows] Iniciando Excel (Instancia Fresca) para: {os.path.basename(abs_input)}...")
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
        print(f"❌ Error CRÍTICO durante la conversión Windows: {e}")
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

def _convert_linux(abs_input, abs_output):
    print(f"🔄 [Linux] Iniciando LibreOffice para: {os.path.basename(abs_input)}...")
    
    # Directorio de salida (LibreOffice escribe en el dir especificado)
    output_dir = os.path.dirname(abs_output)
    
    # Comando soffice (headless)
    # --convert-to pdf --outdir <dir> <input_file>
    cmd = [
        "libreoffice", "--headless", "--convert-to", "pdf",
        "--outdir", output_dir,
        abs_input
    ]
    
    try:
        # Borrar PDF previo si existe
        if os.path.exists(abs_output):
            os.remove(abs_output)

        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        print("   📄 Salida LibreOffice:", result.stdout.decode())
        
        # LibreOffice guarda con el mismo nombre base.
        # Si el usuario pidió otro nombre, hay que renombrar
        base_name = os.path.splitext(os.path.basename(abs_input))[0] + ".pdf"
        created_pdf = os.path.join(output_dir, base_name)
        
        if created_pdf != abs_output and os.path.exists(created_pdf):
             os.rename(created_pdf, abs_output)
             
        if os.path.exists(abs_output):
            print(f"✅ Conversión completada: {abs_output}")
        else:
            print(f"❌ Error: No se generó el PDF en la ruta esperada: {abs_output}")

    except subprocess.CalledProcessError as e:
         print(f"❌ Error ejecutando LibreOffice: {e.stderr.decode()}")
    except FileNotFoundError:
         print("❌ Error: 'libreoffice' no encontrado en el PATH.")

if __name__ == "__main__":
    # Archivos Harcoded por el usuario
    input_file_v2 = "Data/Legacy/v2.xlsx" # Ejemplo genérico para testing
    output_file_v2 = "Data/Legacy/v2.pdf"
    
    # Crear directorio pdf si no existe
    os.makedirs(os.path.dirname(output_file_v2), exist_ok=True)

    print("--- INICIO DE CONVERSIÓN ---")
    convert_excel_to_pdf(input_file_v2, output_file_v2)
