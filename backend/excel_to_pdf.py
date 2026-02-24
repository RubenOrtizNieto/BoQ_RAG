import os
import sys
import time
import platform
import subprocess

# Para Windows
try:
    import win32com.client
    import pythoncom
except ImportError:
    win32com = None

# Para multiplataforma (Aspose)
try:
    from aspose.cells import Workbook, PdfSaveOptions, PageOrientationType
except ImportError:
    Workbook = None

def convert_excel_to_pdf(input_excel_path, output_pdf_path, enable_validation=True):
    """
    Convierte un archivo Excel a PDF de manera robusta y multiplataforma.
    - Intenta usar Aspose.Cells primero (multiplataforma, rápido)
    - Falla gracefully a win32com (Excel COM) en Windows
    - Fallback a LibreOffice en Linux (legado)
    """
    abs_input = os.path.abspath(input_excel_path)
    abs_output = os.path.abspath(output_pdf_path)

    if not os.path.exists(abs_input):
        print(f"❌ Error: No se encuentra el archivo: {abs_input}")
        return {'success': False, 'error': 'File not found'}

    success = False
    
    # 1. Intentar Aspose primero (Recomendado)
    print(f"🔄 Intentando conversión con Aspose.Cells para: {os.path.basename(abs_input)}...")
    try:
        success = _convert_aspose(abs_input, abs_output)
    except Exception as e:
        print(f"⚠️ Falló Aspose.Cells: {e}")
        success = False

    # 2. Si Aspose falla y estamos en Windows, usar Excel COM
    if not success and platform.system() == "Windows":
        print("🔄 Intentando conversión con Excel COM (Windows)...")
        try:
            success = _convert_windows_com(abs_input, abs_output)
        except Exception as e:
            print(f"❌ Falló Excel COM: {e}")
            success = False
            
    # 3. Fallback a LibreOffice (Solo Linux)
    if not success and platform.system() == "Linux":
        print("🔄 Intentando conversión con LibreOffice (Linux)...")
        try:
            success = _convert_linux(abs_input, abs_output)
        except Exception as e:
            print(f"❌ Falló Libreoffice: {e}")
            success = False

    if not success:
         return {'success': False, 'error': 'No available conversion engine succeeded.'}

    result = {'success': success, 'pdf_path': abs_output}

    # Validación post-conversión
    if success and enable_validation and os.path.exists(abs_output):
        try:
            from services.pdf_validator import validate_conversion
            print("\n🔍 Validando conversión...")
            validation = validate_conversion(abs_input, abs_output)
            result['validation'] = validation
            
            print(validation['report'])
            if not validation['is_valid']:
                print("\n⚠️ ADVERTENCIA: La validación detectó problemas.")
                print("   El PDF fue generado pero puede tener pérdida de datos.")
        except Exception as e:
            print(f"\n⚠️ No se pudo completar la validación: {e}")
            result['validation'] = {'error': str(e)}

    return result


def _convert_aspose(abs_input, abs_output):
    """Versión multiplataforma usando Aspose.Cells"""
    if Workbook is None:
        raise ImportError("Aspose.Cells no está instalado. Usa: pip install aspose-cells")
   
    workbook = Workbook(abs_input)

    for i in range(workbook.getWorksheets().getCount()):
        sheet = workbook.getWorksheets().get(i)

        # Desocultar TODAS las filas y columnas
        cells_collection = sheet.getCells()
       
        # Limpiar filas y columnas vacías para reducir la altura de la página final si hay suciedad
        cells_collection.deleteBlankRows()
        cells_collection.deleteBlankColumns()
       
        max_data_row = cells_collection.getMaxDataRow()
        max_data_col = cells_collection.getMaxDataColumn()
       
        # Desocultar filas
        for r in range(max_data_row + 1):
            row = cells_collection.getRows().get(r)
            if row is not None:
                row.setHidden(False)
       
        # Desocultar columnas
        for c in range(max_data_col + 1):
            col = cells_collection.getColumns().get(c)
            if col is not None:
                col.setHidden(False)

        # Configuración de página
        page_setup = sheet.getPageSetup()
       
        # Eliminar área de impresión
        page_setup.setPrintArea("")
       
        # Configurar ajuste de página
        page_setup.setZoom(100)
        page_setup.setFitToPagesWide(1)
        page_setup.setFitToPagesTall(1) # Estrictamente 1 página de alto
        page_setup.setCenterHorizontally(True)
        page_setup.setCenterVertically(False)
        page_setup.setOrientation(PageOrientationType.PORTRAIT)

    # Opciones de guardado PDF
    options = PdfSaveOptions()
    options.setAllColumnsInOnePagePerSheet(True)
    options.setOnePagePerSheet(False)

    workbook.save(abs_output, options)
    print(f"✅ Conversión completada (Aspose): {abs_output}")
    return True


def _convert_windows_com(abs_input, abs_output):
    """Versión Windows usando win32com (Excel COM)"""
    if win32com is None:
        raise ImportError("pywin32 no está instalado. Usa: pip install pywin32")

    # Inicializar contexto COM para entornos multi-hilo
    pythoncom.CoInitialize()
    
    excel = win32com.client.DispatchEx("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False
    excel.ScreenUpdating = False

    wb = None
    try:
        wb = excel.Workbooks.Open(abs_input)

        for ws in wb.Sheets:
            # --- ESCUDOS DEFENSIVOS PARA COM ---
            try:
                ws.Unprotect() # Desproteger hoja si no tiene contraseña fuerte
            except Exception: pass
            
            try:
                if ws.AutoFilterMode:
                    ws.AutoFilterMode = False # Quitar filtros
            except Exception: pass
            
            try:
                ws.Outline.ShowLevels(RowLevels=8, ColumnLevels=8) # Desplegar agrupaciones
            except Exception: pass
            
            # --- FIN ESCUDOS ---

            # Desocultar TODAS las filas y columnas (De forma segura)
            try:
                ws.Cells.EntireRow.Hidden = False
                ws.Cells.EntireColumn.Hidden = False
            except Exception as e:
                print(f"   [WARN] No se pudo desocultar completamente la hoja '{ws.Name}' (Protegida/Compleja). Continuará con visibilidad actual.")

            # Eliminar área de impresión
            ws.PageSetup.PrintArea = ""

            # IMPORTANTE: Primero resetear Zoom para poder usar FitToPages
            ws.PageSetup.Zoom = False
            
            # Ahora configurar FitToPages
            ws.PageSetup.FitToPagesWide = 1
            ws.PageSetup.FitToPagesTall = 1 # Estrictamente 1 página de alto
            
            # Otras configuraciones
            ws.PageSetup.CenterHorizontally = True
            ws.PageSetup.CenterVertically = False
            ws.PageSetup.Orientation = 1  # 1 = Portrait

        if os.path.exists(abs_output):
            os.remove(abs_output)
            
        # Exportar a PDF (0 = xlTypePDF)
        wb.ExportAsFixedFormat(
            Type=0,
            Filename=abs_output,
            Quality=0,                   # xlQualityStandard
            IncludeDocProperties=True,
            IgnorePrintAreas=True,       # Ignorar áreas de impresión definidas
            OpenAfterPublish=False
        )

        print(f"✅ Conversión completada (COM): {abs_output}")
        return True

    except Exception as e:
        print(f"❌ Error CRÍTICO durante la conversión COM: {e}")
        import traceback
        traceback.print_exc()
        raise

    finally:
        if wb is not None:
            wb.Close(SaveChanges=False)
        excel.Quit()
        
        # Eliminar referencias explícitamente y uninitialize
        del excel
        pythoncom.CoUninitialize()
        time.sleep(1)


def _convert_linux(abs_input, abs_output):
    """Versión Linux usando LibreOffice (Fallback legacy)"""
    print(f"🔄 [Linux] Iniciando LibreOffice para: {os.path.basename(abs_input)}...")
    output_dir = os.path.dirname(abs_output)
    cmd = [
        "libreoffice", "--headless", "--convert-to", "pdf",
        "--outdir", output_dir, abs_input
    ]
    try:
        if os.path.exists(abs_output): os.remove(abs_output)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        print("   📄 Salida LibreOffice:", result.stdout.decode())
        
        base_name = os.path.splitext(os.path.basename(abs_input))[0] + ".pdf"
        created_pdf = os.path.join(output_dir, base_name)
        if created_pdf != abs_output and os.path.exists(created_pdf):
             os.rename(created_pdf, abs_output)
        
        if os.path.exists(abs_output): 
             print(f"✅ Conversión completada (LibreOffice): {abs_output}")
             return True
        else:
             print(f"❌ Error: No se generó el PDF en la ruta esperada: {abs_output}")
             return False

    except subprocess.CalledProcessError as e:
         print(f"❌ Error ejecutando LibreOffice: {e.stderr.decode()}")
         return False
    except FileNotFoundError:
         print("❌ Error: 'libreoffice' no encontrado en el PATH.")
         return False

if __name__ == "__main__":
    # Test genérico
    input_file = "Data/Legacy/v2.xlsx"
    output_file = "Data/Legacy/v2.pdf"
    
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    print("--- INICIO DE CONVERSIÓN ---")
    result = convert_excel_to_pdf(input_file, output_file, enable_validation=True)
    
    print("\n--- RESULTADO ---")
    if result.get('success'):
        print("✅ Conversión exitosa")
        if 'validation' in result and result['validation'].get('is_valid'):
            print(f"✅ Validación: OK ({result['validation'].get('data_loss_percentage', 0):.1f}% pérdida)")
        elif 'validation' in result:
            print(f"⚠️ Validación: PROBLEMAS DETECTADOS")
    else:
        print("❌ Conversión falló")
