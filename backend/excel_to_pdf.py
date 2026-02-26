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
            validation_res = validate_conversion(abs_input, abs_output)
            result['validation'] = validation_res
            
            if isinstance(validation_res, dict) and 'report' in validation_res:
                print(validation_res['report'])
                if not validation_res.get('is_valid', False):
                    print("\n⚠️ ADVERTENCIA: La validación detectó problemas.")
                    print("   El PDF fue generado pero puede tener pérdida de datos.")
        except Exception as e:
            print(f"\n⚠️ No se pudo completar la validación: {e}")
            result['validation_error'] = str(e)

    return result


def _convert_aspose(abs_input, abs_output):
    """Versión multiplataforma usando Aspose.Cells con pre-procesado avanzado."""
    if Workbook is None:
        raise ImportError("Aspose.Cells no está instalado. Usa: pip install aspose-cells")
   
    workbook = Workbook(abs_input)

    for i in range(workbook.getWorksheets().getCount()):
        sheet = workbook.getWorksheets().get(i)
        cells = sheet.getCells()

        # 1. TRATAMIENTO DE CELDAS UNIFICADAS (MULTIPLICACIÓN)
        merged_cells = sheet.getCells().getMergedCells()
        if merged_cells and merged_cells.getCount() > 0:
            print(f"   [INFO] Procesando {merged_cells.getCount()} áreas combinadas en '{sheet.getName()}'...")
            
            # Copiamos la lista de áreas para evitar problemas de modificación en loop
            areas = []
            for j in range(merged_cells.getCount()):
                areas.append(merged_cells.get(j))
            
            for area in areas:
                first_row = area.getStartRow()
                first_col = area.getStartColumn()
                row_count = area.getRowCount()
                col_count = area.getColumnCount()
                
                # Obtener valor de la celda principal
                value = cells.get(first_row, first_col).getValue()
                style = cells.get(first_row, first_col).getStyle()
                
                # Desunir área
                cells.unMerge(first_row, first_col, row_count, col_count)
                
                # Multiplicación Inteligente (Solo Vertical)
                if value is not None:
                    if row_count > 1 and col_count == 1:
                        # Rango vertical puro: multiplicar en todas las filas
                        for r in range(first_row, first_row + row_count):
                            cells.get(r, first_col).setValue(value)
                            cells.get(r, first_col).setStyle(style)
                    else:
                        # Rango horizontal o matriz: Solo mantener el valor en la primera columna
                        # de cada fila, dejando las demás vacías para no ensuciar el Markdown
                        cells.get(first_row, first_col).setValue(value)
                        cells.get(first_row, first_col).setStyle(style)
                        # No llenamos el resto de las columnas horizontales

        # 2. LIMPIEZA Y VISIBILIDAD
        cells.deleteBlankRows()
        cells.deleteBlankColumns()
       
        max_data_row = cells.getMaxDataRow()
        max_data_col = cells.getMaxDataColumn()
       
        # Desocultar todo para asegurar extracción
        for r in range(max_data_row + 1):
            cells.getRows().get(r).setHidden(False)
        for c in range(max_data_col + 1):
            cells.getColumns().get(c).setHidden(False)

        # 3. CONFIGURACIÓN ESTRUCTURAL (PAGE SETUP)
        page_setup = sheet.getPageSetup()
        page_setup.setPrintArea("")
        
        # Repetir encabezados (Heurística: Filas 1-2 suelen ser headers)
        if max_data_row > 5:
             page_setup.setPrintTitleRows("$1:$2")
        
        # Orientación inteligente: Si es ancho (>8 cols), usar Landscape (Horizontal)
        if max_data_col >= 8:
            page_setup.setOrientation(PageOrientationType.LANDSCAPE)
            print(f"   [INFO] Hoja '{sheet.getName()}' detectada como ancha. Usando Landscape.")
        else:
            page_setup.setOrientation(PageOrientationType.PORTRAIT)

        page_setup.setZoom(100)
        page_setup.setFitToPagesWide(1)
        page_setup.setFitToPagesTall(0) # 0 = Ilimitado alto (evita compresión extrema)
        page_setup.setCenterHorizontally(True)

    # 4. EXPORTACIÓN
    options = PdfSaveOptions()
    options.setAllColumnsInOnePagePerSheet(True)
    
    # Asegurar que se calculen fórmulas antes de guardar
    workbook.calculateFormula()
    
    workbook.save(abs_output, options)
    print(f"✅ Conversión completada (Aspose + Pre-procesado): {abs_output}")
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
                ws.Unprotect()
                if ws.AutoFilterMode:
                    ws.AutoFilterMode = False
                ws.Outline.ShowLevels(RowLevels=8, ColumnLevels=8)
            except Exception: pass
            
            # --- 1. TRATAMIENTO DE CELDAS UNIFICADAS (MULTIPLICACIÓN) ---
            try:
                merged_ranges = []
                # Buscamos celdas combinadas en el rango usado
                used_range = ws.UsedRange
                for cell in used_range:
                    if cell.MergeCells:
                        # Para cada celda, si es parte de una unión, obtenemos el área completa
                        area = cell.MergeArea
                        if area.Address not in [r.Address for r in merged_ranges]:
                            merged_ranges.append(area)
                
                if merged_ranges:
                    print(f"   [INFO] Procesando {len(merged_ranges)} áreas combinadas en '{ws.Name}'...")
                    for area in merged_ranges:
                        val = area.Cells(1,1).Value
                        row_count = area.Rows.Count
                        col_count = area.Columns.Count

                        # Desunir primero
                        if val is not None:
                            area.UnMerge()
                            
                            # Multiplicación Inteligente (Solo Vertical)
                            if row_count > 1 and col_count == 1:
                                # Rango vertical puro
                                for r in range(1, row_count + 1):
                                    area.Cells(r, 1).Value = val
                            else:
                                # Restaurar solo la primera celda
                                area.Cells(1, 1).Value = val
            except Exception as e:
                print(f"   [WARN] Error procesando Merged Cells en COM: {e}")

            # --- 2. VISIBILIDAD ---
            try:
                ws.Cells.EntireRow.Hidden = False
                ws.Cells.EntireColumn.Hidden = False
            except Exception: pass

            # --- 3. PAGE SETUP ---
            ws.PageSetup.PrintArea = ""
            ws.PageSetup.Zoom = False
            ws.PageSetup.FitToPagesWide = 1
            ws.PageSetup.FitToPagesTall = False # Ilimitado alto
            
            # Orientación inteligente
            if ws.UsedRange.Columns.Count >= 8:
                ws.PageSetup.Orientation = 2 # 2 = Landscape
                print(f"   [INFO] Hoja '{ws.Name}' detectada como ancha. Usando Landscape.")
            else:
                ws.PageSetup.Orientation = 1 # 1 = Portrait
                
            # Repetir encabezados (Filas 1-2)
            if ws.UsedRange.Rows.Count > 5:
                ws.PageSetup.PrintTitleRows = "$1:$2"

            ws.PageSetup.CenterHorizontally = True

        if os.path.exists(abs_output):
            os.remove(abs_output)
            
        # Asegurar cálculo
        excel.Calculate()
            
        # Exportar a PDF (0 = xlTypePDF)
        wb.ExportAsFixedFormat(
            Type=0,
            Filename=abs_output,
            Quality=0,                   # xlQualityStandard
            IncludeDocProperties=True,
            IgnorePrintAreas=True,
            OpenAfterPublish=False
        )

        print(f"✅ Conversión completada (COM + Pre-procesado): {abs_output}")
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
        val = result.get('validation')
        if isinstance(val, dict):
            if val.get('is_valid'):
                print(f"✅ Validación: OK ({val.get('data_loss_percentage', 0):.1f}% pérdida)")
            else:
                print(f"⚠️ Validación: PROBLEMAS DETECTADOS")
    else:
        print("❌ Conversión falló")
