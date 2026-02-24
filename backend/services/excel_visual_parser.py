import os
from typing import List, Dict, Any, Optional
import openpyxl

class ExcelVisualParser:
    """
    Parses an Excel file to extract both its text content and visual metadata
    (boldness, indentations, background colors). This metadata is crucial for
    AI models to understand the hierarchical structure of aesthetic BoQ files 
    without relying on PDF conversion.
    """
    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"Excel file not found: {self.file_path}")
            
    def get_sheet_names(self) -> List[str]:
        """Returns a list of sheet names in the Excel file."""
        try:
            wb = openpyxl.load_workbook(self.file_path, read_only=True, data_only=True)
            return wb.sheetnames
        except Exception:
            try:
                import platform
                if platform.system() != "Windows":
                    return []
                import xlwings as xw
                app = xw.App(visible=False, add_book=False)
                wb = app.books.open(self.file_path)
                names = [s.name for s in wb.sheets]
                wb.close()
                app.quit()
                return names
            except Exception:
                return []

    def parse(self, sheet_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Parses the Excel file and returns a list of dictionaries, where each
        dictionary represents a physical row in the spreadsheet with its
        content and visual style hints.
        """
        try:
            return self._parse_with_openpyxl(sheet_name)
        except Exception as e:
            print(f"[WARN] openpyxl falló al leer {self.file_path}: {e}")
            print("[INFO] Intentando lectura con xlwings (Fallback para Excel legacy .xls)...")
            return self._parse_with_xlwings(sheet_name)

    def _parse_with_openpyxl(self, sheet_name: Optional[str] = None) -> List[Dict[str, Any]]:
        wb = openpyxl.load_workbook(self.file_path, data_only=True)
        
        if sheet_name and sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
        else:
            sheet = wb.active

        structured_rows = []
        empty_row_count = 0
        max_empty_rows = 30
        
        for r, row in enumerate(sheet.iter_rows(), start=1):
            row_values = []
            is_bold = False
            indent_level = 0
            bg_color = None
            has_data = False
            
            for c, cell in enumerate(row):
                val = cell.value
                if val is not None:
                    row_values.append(str(val).strip())
                    has_data = True
                    
                    if not is_bold and cell.font and cell.font.bold:
                        is_bold = True
                        
                    if indent_level == 0 and cell.alignment and getattr(cell.alignment, 'indent', 0):
                        indent_level = int(cell.alignment.indent)
                        
                    if not bg_color and cell.fill and hasattr(cell.fill.start_color, 'index'):
                        if cell.fill.start_color.index != "00000000" and cell.fill.start_color.index != 0:
                            bg_color = str(cell.fill.start_color.index)
                else:
                    row_values.append("")
                    
            if not has_data:
                empty_row_count += 1
                if empty_row_count > max_empty_rows:
                    break
                continue
                
            empty_row_count = 0
            
            structured_rows.append({
                "row_number": r,
                "text_content": row_values,
                "style_hints": {"is_bold": is_bold, "indent_level": indent_level, "background_color": bg_color}
            })
            
        return structured_rows

    def _parse_with_xlwings(self, sheet_name: Optional[str] = None) -> List[Dict[str, Any]]:
        import platform
        if platform.system() != "Windows":
            raise NotImplementedError("xlwings fallback is only supported on Windows.")
            
        import xlwings as xw
        
        # Start Excel in background
        app = xw.App(visible=False, add_book=False)
        app.display_alerts = False
        app.screen_updating = False
        
        structured_rows = []
        wb = None
        try:
            # update_links=False is crucial to avoid hidden Excel prompts hanging the process
            wb = app.books.open(self.file_path, update_links=False, read_only=True)
            
            if sheet_name:
                try:
                    sheet = wb.sheets[sheet_name]
                except Exception:
                    sheet = wb.sheets[0]
            else:
                sheet = wb.sheets[0]
                
            # Get used range bounds
            range_used = sheet.used_range
            max_row = range_used.last_cell.row
            max_col = range_used.last_cell.column
            
            # Read all values at once for speed, but styles must be read per cell (slow)
            # We'll limit columns to reasonable amount (e.g. 15) to speed up style extraction
            col_limit = min(max_col, 15)
            
            # Extract values in bulk
            val_matrix = sheet.range((1, 1), (max_row, col_limit)).value
            if type(val_matrix) is not list:
                val_matrix = [[val_matrix]] # Single cell edge case
            elif len(val_matrix) > 0 and type(val_matrix[0]) is not list:
                val_matrix = [val_matrix] # Single row edge case
                
            empty_row_count = 0
            max_empty_rows = 30
            
            for r_idx in range(len(val_matrix)):
                row_raw = val_matrix[r_idx]
                r_num = r_idx + 1
                row_values = []
                is_bold = False
                indent_level = 0
                bg_color = None
                has_data = False
                
                for c_idx, val in enumerate(row_raw):
                    if val is not None and str(val).strip() != "":
                        row_values.append(str(val).strip())
                        has_data = True
                        
                        # Only fetch formatting for the first non-empty cell to save COM calls
                        if not is_bold:
                            try:
                                cell = sheet.range((r_num, c_idx + 1))
                                if cell.api.Font.Bold:
                                    is_bold = True
                                indent_val = cell.api.IndentLevel
                                if indent_val > 0:
                                    indent_level = int(indent_val)
                                color_val = cell.api.Interior.ColorIndex
                                if color_val not in [-4142, 0]: # -4142 is xlColorIndexNone
                                    bg_color = str(color_val)
                            except Exception:
                                pass
                    else:
                        row_values.append("")
                        
                if not has_data:
                    empty_row_count += 1
                    if empty_row_count > max_empty_rows:
                        break
                    continue
                    
                empty_row_count = 0
                
                structured_rows.append({
                    "row_number": r_num,
                    "text_content": row_values,
                    "style_hints": {"is_bold": is_bold, "indent_level": indent_level, "background_color": bg_color}
                })
                
        finally:
            if wb:
                wb.close()
            app.quit()
            
        return structured_rows

if __name__ == "__main__":
    # Test script
    import sys
    if len(sys.argv) > 1:
        test_file = sys.argv[1]
        parser = ExcelVisualParser(test_file)
        rows = parser.parse()
        for row in rows[:20]: # Print first 20 rows
            print(row)
    else:
        print("Usage: python excel_visual_parser.py <path_to_excel>")
