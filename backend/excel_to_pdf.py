# excel_to_pdf.py
import os
import sys
import time
import platform
import subprocess

def convert_excel_to_pdf(input_excel_path, output_pdf_path, enable_validation=True):
    """
    Convierte un archivo Excel a PDF de manera robusta y multiplataforma.
    - Windows: Usa COM (Excel.Application)
    - Linux: Usa LibreOffice (soffice)
    
    Args:
        input_excel_path: Ruta al archivo Excel de entrada
        output_pdf_path: Ruta donde guardar el PDF
        enable_validation: Si True, valida la conversión y reporta métricas
        
    Returns:
        dict con:
        - success: bool
        - pdf_path: ruta al PDF generado
        - validation: resultado de validación (si está habilitada)
    """
    # Rutas absolutas
    abs_input = os.path.abspath(input_excel_path)
    abs_output = os.path.abspath(output_pdf_path)

    if not os.path.exists(abs_input):
        print(f"❌ Error: No se encuentra el archivo: {abs_input}")
        return {'success': False, 'error': 'File not found'}

    current_os = platform.system()
    
    success = False
    if current_os == "Windows":
        success = _convert_windows(abs_input, abs_output)
    elif current_os == "Linux":
        success = _convert_linux(abs_input, abs_output)
    else:
        print(f"❌ SO no soportado para conversión directa: {current_os}")
        return {'success': False, 'error': f'Unsupported OS: {current_os}'}
    
    result = {'success': success, 'pdf_path': abs_output if success else None}
    
    # Validación post-conversión (solo si la conversión fue exitosa)
    if success and enable_validation and os.path.exists(abs_output):
        try:
            from services.pdf_validator import validate_conversion
            print("\n🔍 Validando conversión...")
            validation = validate_conversion(abs_input, abs_output)
            result['validation'] = validation
            
            # Mostrar reporte
            print(validation['report'])
            
            if not validation['is_valid']:
                print("\n⚠️ ADVERTENCIA: La validación detectó problemas.")
                print("   El PDF fue generado pero puede tener pérdida de datos.")
        except Exception as e:
            print(f"\n⚠️ No se pudo completar la validación: {e}")
            result['validation'] = {'error': str(e)}
    
    return result

def _assess_sheet_content(sheet):
    """
    Analiza el contenido de una hoja para determinar la estrategia de paginación óptima.
    
    Returns:
        dict con:
        - row_count: número de filas con contenido
        - col_count: número de columnas con contenido
        - strategy: 'single_page', 'natural_pagination', o 'multi_page'
        - reason: explicación de la estrategia elegida
    """
    try:
        used_range = sheet.UsedRange
        row_count = used_range.Rows.Count
        col_count = used_range.Columns.Count
        
        # Estrategia basada en tamaño
        if row_count <= 50 and col_count <= 15:
            # BoQ pequeño: fit to page es seguro
            strategy = 'single_page'
            reason = f'Contenido pequeño ({row_count} filas, {col_count} cols) - fitting to single page'
        elif row_count <= 200:
            # BoQ mediano: permitir paginación natural con ancho fijo
            strategy = 'natural_pagination'
            reason = f'Contenido mediano ({row_count} filas) - natural pagination with fixed width'
        else:
            # BoQ grande: múltiples páginas con zoom 100%
            strategy = 'multi_page'
            reason = f'Contenido grande ({row_count} filas) - multi-page with readable font'
        
        return {
            'row_count': row_count,
            'col_count': col_count,
            'strategy': strategy,
            'reason': reason
        }
    except Exception as e:
        print(f"   ⚠️ Error al analizar contenido: {e}")
        # Fallback seguro: natural pagination
        return {
            'row_count': 0,
            'col_count': 0,
            'strategy': 'natural_pagination',
            'reason': 'Error en análisis - usando estrategia segura'
        }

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
            
            # MEJORA: Analizar contenido para estrategia adaptativa
            content_info = _assess_sheet_content(sheet)
            print(f"   📊 Hoja '{sheet.Name}': {content_info['reason']}")
            
            # Aplicar estrategia de paginación adaptativa
            if content_info['strategy'] == 'single_page':
                # Estrategia 1: Fit to single page (solo para BoQs pequeños)
                sheet.PageSetup.Zoom = False
                sheet.PageSetup.FitToPagesWide = 1
                sheet.PageSetup.FitToPagesTall = 1
                print(f"      ✓ Aplicando: Fit to single page")
                
            elif content_info['strategy'] == 'natural_pagination':
                # Estrategia 2: Paginación natural con ancho fijo (BoQs medianos)
                sheet.PageSetup.Zoom = 85  # Zoom reducido pero legible
                sheet.PageSetup.FitToPagesWide = 1  # Ancho fijo en 1 página
                sheet.PageSetup.FitToPagesTall = False  # ALTURA LIBRE - permite múltiples páginas
                print(f"      ✓ Aplicando: Natural pagination (85% zoom, width=1 page, height=auto)")
                
            else:  # multi_page
                # Estrategia 3: Múltiples páginas con zoom 100% (BoQs grandes)
                sheet.PageSetup.Zoom = 100  # Zoom normal - fuente legible
                sheet.PageSetup.FitToPagesWide = False  # Sin forzar ancho
                sheet.PageSetup.FitToPagesTall = False  # Sin forzar altura
                print(f"      ✓ Aplicando: Multi-page natural (100% zoom, no fitting)")
            
            # Márgenes optimizados para mejor aprovechamiento
            margin = excel.InchesToPoints(0.3)  # Aumentado ligeramente para seguridad
            sheet.PageSetup.LeftMargin = margin
            sheet.PageSetup.RightMargin = margin
            sheet.PageSetup.TopMargin = excel.InchesToPoints(0.4)
            sheet.PageSetup.BottomMargin = excel.InchesToPoints(0.4)

        print("   📄 Exportando a PDF...")
        # Borrar PDF previo si existe para evitar conflictos de escritura
        if os.path.exists(abs_output):
            os.remove(abs_output)
            
        workbook.ExportAsFixedFormat(0, abs_output)
        print(f"✅ Conversión completada: {abs_output}")
        return True  # Éxito

    except Exception as e:
        print(f"❌ Error CRÍTICO durante la conversión Windows: {e}")
        # Intentar imprimir traceback si es un error COM
        import traceback
        traceback.print_exc()
        return False  # Fallo
        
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
            return True  # Éxito
        else:
            print(f"❌ Error: No se generó el PDF en la ruta esperada: {abs_output}")
            return False  # Fallo

    except subprocess.CalledProcessError as e:
         print(f"❌ Error ejecutando LibreOffice: {e.stderr.decode()}")
         return False
    except FileNotFoundError:
         print("❌ Error: 'libreoffice' no encontrado en el PATH.")
         return False

if __name__ == "__main__":
    # Archivos Harcoded por el usuario
    input_file_v2 = "Data/Legacy/v2.xlsx" # Ejemplo genérico para testing
    output_file_v2 = "Data/Legacy/v2.pdf"
    
    # Crear directorio pdf si no existe
    os.makedirs(os.path.dirname(output_file_v2), exist_ok=True)

    print("--- INICIO DE CONVERSIÓN ---")
    result = convert_excel_to_pdf(input_file_v2, output_file_v2, enable_validation=True)
    
    print("\n--- RESULTADO ---")
    if result['success']:
        print("✅ Conversión exitosa")
        if 'validation' in result and result['validation'].get('is_valid'):
            print(f"✅ Validación: OK ({result['validation']['data_loss_percentage']:.1f}% pérdida)")
        elif 'validation' in result:
            print(f"⚠️ Validación: PROBLEMAS DETECTADOS")
    else:
        print("❌ Conversión falló")

