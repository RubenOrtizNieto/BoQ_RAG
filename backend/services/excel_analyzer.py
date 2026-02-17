"""
Excel Analyzer - Analiza archivos Excel para contar ítems y estructura.

Proporciona métricas del contenido Excel para validación posterior contra PDF.
"""
import openpyxl
from typing import Dict, List, Optional
import re


class ExcelAnalyzer:
    """Analiza archivos Excel para extraer métricas de contenido."""
    
    def __init__(self, excel_path: str):
        """
        Args:
            excel_path: Ruta al archivo Excel
        """
        self.excel_path = excel_path
        self.workbook = None
        
    def __enter__(self):
        self.workbook = openpyxl.load_workbook(self.excel_path, data_only=True, read_only=True)
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.workbook:
            self.workbook.close()
    
    def analyze(self) -> Dict:
        """
        Analiza el Excel y retorna métricas.
        
        Returns:
            dict con:
            - total_sheets: número de hojas
            - sheets: lista de análisis por hoja
            - total_items_estimated: estimación total de ítems (filas con datos)
            - has_headers: si parece tener encabezados
        """
        sheets_analysis = []
        total_items = 0
        
        for sheet_name in self.workbook.sheetnames:
            sheet = self.workbook[sheet_name]
            
            if sheet.sheet_state == 'hidden':
                continue  # Skip hidden sheets
            
            sheet_metrics = self._analyze_sheet(sheet)
            sheets_analysis.append(sheet_metrics)
            total_items += sheet_metrics['item_count']
        
        return {
            'excel_path': self.excel_path,
            'total_sheets': len(sheets_analysis),
            'sheets': sheets_analysis,
            'total_items_estimated': total_items,
            'has_multiple_sheets': len(sheets_analysis) > 1
        }
    
    def _analyze_sheet(self, sheet) -> Dict:
        """
        Analiza una hoja individual.
        
        Returns:
            dict con métricas de la hoja
        """
        # Determinar rango usado
        max_row = sheet.max_row
        max_col = sheet.max_column
        
        # Contar filas con contenido significativo
        content_rows = 0
        first_data_row = None
        
        for row_idx in range(1, min(max_row + 1, 1000)):  # Limitar a 1000 filas para eficiencia
            row_cells = list(sheet.iter_rows(min_row=row_idx, max_row=row_idx, max_col=max_col))
            if not row_cells:
                continue
                
            # Contar celdas con contenido en esta fila
            non_empty_cells = sum(1 for cell in row_cells[0] if cell.value not in (None, '', ' '))
            
            # Considerar fila con contenido si tiene al menos 2 celdas con datos
            if non_empty_cells >= 2:
                content_rows += 1
                if first_data_row is None:
                    first_data_row = row_idx
        
        # Detectar si la primera fila parece header
        has_header = self._detect_header_row(sheet, first_data_row)
        
        # Estimación de ítems (filas de datos, excluyendo header)
        item_count = content_rows - 1 if has_header else content_rows
        
        return {
            'sheet_name': sheet.title,
            'total_rows': max_row,
            'total_cols': max_col,
            'content_rows': content_rows,
            'item_count': max(0, item_count),
            'has_header': has_header,
            'first_data_row': first_data_row
        }
    
    def _detect_header_row(self, sheet, first_row: Optional[int]) -> bool:
        """
        Detecta si la primera fila con datos es un header.
        
        Heurística: Si las celdas contienen texto descriptivo común en headers
        """
        if first_row is None:
            return False
        
        header_keywords = [
            'item', 'description', 'quantity', 'unit', 'price', 'total',
            'ítem', 'descripción', 'cantidad', 'unidad', 'precio',
            'id', 'code', 'código', 'nombre', 'name'
        ]
        
        row_cells = list(sheet.iter_rows(min_row=first_row, max_row=first_row))
        if not row_cells:
            return False
        
        # Comparar con keywords
        for cell in row_cells[0]:
            if cell.value and isinstance(cell.value, str):
                cell_lower = cell.value.lower()
                if any(kw in cell_lower for kw in header_keywords):
                    return True
        
        return False


def analyze_excel_file(excel_path: str) -> Dict:
    """
    Función de conveniencia para analizar un archivo Excel.
    
    Args:
        excel_path: Ruta al archivo Excel
        
    Returns:
        dict con métricas del análisis
    """
    with ExcelAnalyzer(excel_path) as analyzer:
        return analyzer.analyze()


if __name__ == "__main__":
    # Test con archivo de ejemplo
    import sys
    
    if len(sys.argv) > 1:
        excel_file = sys.argv[1]
    else:
        excel_file = "Data/Legacy/v2.xlsx"
    
    print(f"📊 Analizando: {excel_file}")
    print("-" * 60)
    
    analysis = analyze_excel_file(excel_file)
    
    print(f"\n✅ Análisis completo:")
    print(f"   📄 Hojas: {analysis['total_sheets']}")
    print(f"   📦 Ítems estimados: {analysis['total_items_estimated']}")
    print(f"\n   Detalle por hoja:")
    
    for sheet in analysis['sheets']:
        print(f"      • {sheet['sheet_name']}:")
        print(f"         - Filas totales: {sheet['total_rows']}")
        print(f"         - Filas con contenido: {sheet['content_rows']}")
        print(f"         - Ítems estimados: {sheet['item_count']}")
        print(f"         - Tiene header: {'Sí' if sheet['has_header'] else 'No'}")
