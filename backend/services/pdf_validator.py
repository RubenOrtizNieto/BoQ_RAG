"""
PDF Validator - Valida que el PDF generado contenga el contenido esperado.

Compara métricas del Excel original con el PDF generado para detectar pérdida de datos.
"""
import pdfplumber
from typing import Dict, List, Optional
import re


class PDFValidator:
    """Valida contenido de PDFs generados desde Excel."""
    
    def __init__(self, pdf_path: str):
        """
        Args:
            pdf_path: Ruta al archivo PDF
        """
        self.pdf_path = pdf_path
        
    def analyze(self) -> Dict:
        """
        Analiza el PDF y retorna métricas.
        
        Returns:
            dict con:
            - page_count: número de páginas
            - total_text_length: longitud total del texto
            - estimated_rows: estimación de filas extraídas
            - has_tables: si se detectaron tablas
            - quality_score: score de calidad (0.0-1.0)
        """
        with pdfplumber.open(self.pdf_path) as pdf:
            total_text = ""
            total_tables = []
            estimated_rows = 0
            
            for page in pdf.pages:
                # Extraer texto
                page_text = page.extract_text() or ""
                total_text += page_text
                
                # Extraer tablas
                tables = page.extract_tables()
                if tables:
                    total_tables.extend(tables)
                    for table in tables:
                        # Contar filas válidas (con al menos 2 celdas con contenido)
                        valid_rows = sum(
                            1 for row in table 
                            if row and sum(1 for cell in row if cell and cell.strip()) >= 2
                        )
                        estimated_rows += valid_rows
            
            # Si no se detectaron tablas, estimar filas por líneas de texto
            if estimated_rows == 0:
                lines = [line.strip() for line in total_text.split('\n') if line.strip()]
                # Heurística: líneas que parecen datos (contienen números y texto)
                data_lines = [
                    line for line in lines 
                    if re.search(r'\d', line) and len(line) > 10
                ]
                estimated_rows = len(data_lines)
            
            # Calcular quality score basado en longitud de texto y estructura
            quality_score = self._calculate_quality_score(
                total_text, 
                estimated_rows, 
                len(total_tables)
            )
            
            return {
                'pdf_path': self.pdf_path,
                'page_count': len(pdf.pages),
                'total_text_length': len(total_text),
                'estimated_rows': estimated_rows,
                'has_tables': len(total_tables) > 0,
                'table_count': len(total_tables),
                'quality_score': quality_score,
                'sample_text': total_text[:500]  # Primeros 500 caracteres como muestra
            }
    
    def _calculate_quality_score(self, text: str, rows: int, table_count: int) -> float:
        """
        Calcula un score de calidad del PDF.
        
        Score alto indica:
        - Texto suficiente
        - Tablas detectadas
        - Estructura clara
        """
        score = 0.0
        
        # Factor 1: Longitud de texto (peso: 0.3)
        if len(text) > 5000:
            score += 0.3
        elif len(text) > 1000:
            score += 0.15
        elif len(text) > 100:
            score += 0.05
        
        # Factor 2: Filas detectadas (peso: 0.4)
        if rows > 50:
            score += 0.4
        elif rows > 10:
            score += 0.2
        elif rows > 0:
            score += 0.1
        
        # Factor 3: Tablas detectadas (peso: 0.3)
        if table_count > 0:
            score += 0.3
        
        return min(1.0, score)


class ConversionValidator:
    """Valida la conversión Excel → PDF comparando métricas."""
    
    @staticmethod
    def validate(excel_metrics: Dict, pdf_metrics: Dict) -> Dict:
        """
        Compara métricas de Excel y PDF para detectar pérdida de datos.
        
        Args:
            excel_metrics: Resultado de ExcelAnalyzer.analyze()
            pdf_metrics: Resultado de PDFValidator.analyze()
            
        Returns:
            dict con:
            - is_valid: bool, si la conversión es válida
            - data_loss_percentage: porcentaje estimado de pérdida
            - warnings: lista de advertencias
            - errors: lista de errores críticos
            - report: reporte textual
        """
        warnings = []
        errors = []
        
        excel_items = excel_metrics.get('total_items_estimated', 0)
        pdf_rows = pdf_metrics.get('estimated_rows', 0)
        
        # Calcular pérdida de datos
        if excel_items > 0:
            data_loss = max(0, (excel_items - pdf_rows) / excel_items)
        else:
            data_loss = 0.0
        
        # Validaciones
        if data_loss > 0.05:  # Pérdida > 5%
            errors.append(
                f"Pérdida de datos significativa: {data_loss*100:.1f}% "
                f"(Excel: {excel_items} items → PDF: {pdf_rows} rows)"
            )
        elif data_loss > 0.02:  # Pérdida > 2%
            warnings.append(
                f"Pérdida menor de datos: {data_loss*100:.1f}%"
            )
        
        # Validar calidad del PDF
        quality = pdf_metrics.get('quality_score', 0)
        if quality < 0.5:
            errors.append(
                f"Calidad del PDF baja (score: {quality:.2f}). "
                "Posible problema en OCR o estructura."
            )
        elif quality < 0.7:
            warnings.append(
                f"Calidad del PDF moderada (score: {quality:.2f})"
            )
        
        # Validar que se generó contenido
        if pdf_metrics.get('total_text_length', 0) < 100:
            errors.append("PDF casi vacío - conversión probablemente falló")
        
        # Determinar si es válido
        is_valid = len(errors) == 0 and data_loss < 0.05
        
        # Generar reporte
        report = _generate_validation_report(
            excel_metrics, pdf_metrics, data_loss, is_valid, warnings, errors
        )
        
        return {
            'is_valid': is_valid,
            'data_loss_percentage': data_loss * 100,
            'quality_score': quality,
            'warnings': warnings,
            'errors': errors,
            'report': report,
            'excel_items': excel_items,
            'pdf_rows': pdf_rows
        }


def _generate_validation_report(
    excel_metrics: Dict,
    pdf_metrics: Dict,
    data_loss: float,
    is_valid: bool,
    warnings: List[str],
    errors: List[str]
) -> str:
    """Genera un reporte textual de la validación."""
    
    lines = []
    lines.append("=" * 70)
    lines.append("REPORTE DE VALIDACIÓN: Excel → PDF")
    lines.append("=" * 70)
    
    lines.append(f"\n📄 ARCHIVO EXCEL: {excel_metrics.get('excel_path', 'N/A')}")
    lines.append(f"   • Hojas: {excel_metrics.get('total_sheets', 0)}")
    lines.append(f"   • Ítems estimados: {excel_metrics.get('total_items_estimated', 0)}")
    
    lines.append(f"\n📄 ARCHIVO PDF: {pdf_metrics.get('pdf_path', 'N/A')}")
    lines.append(f"   • Páginas: {pdf_metrics.get('page_count', 0)}")
    lines.append(f"   • Filas detectadas: {pdf_metrics.get('estimated_rows', 0)}")
    lines.append(f"   • Calidad: {pdf_metrics.get('quality_score', 0):.2f}")
    
    lines.append(f"\n📊 ANÁLISIS:")
    lines.append(f"   • Pérdida de datos: {data_loss * 100:.2f}%")
    
    if warnings:
        lines.append(f"\n⚠️  ADVERTENCIAS ({len(warnings)}):")
        for w in warnings:
            lines.append(f"   - {w}")
    
    if errors:
        lines.append(f"\n❌ ERRORES CRÍTICOS ({len(errors)}):")
        for e in errors:
            lines.append(f"   - {e}")
    
    lines.append(f"\n{'✅ VALIDACIÓN EXITOSA' if is_valid else '❌ VALIDACIÓN FALLIDA'}")
    lines.append("=" * 70)
    
    return "\n".join(lines)


def validate_conversion(excel_path: str, pdf_path: str) -> Dict:
    """
    Función de conveniencia para validar una conversión completa.
    
    Args:
        excel_path: Ruta al Excel original
        pdf_path: Ruta al PDF generado
        
    Returns:
        dict con resultado de validación
    """
    from .excel_analyzer import analyze_excel_file
    
    # Analizar Excel
    excel_metrics = analyze_excel_file(excel_path)
    
    # Analizar PDF
    pdf_validator = PDFValidator(pdf_path)
    pdf_metrics = pdf_validator.analyze()
    
    # Validar
    validation_result = ConversionValidator.validate(excel_metrics, pdf_metrics)
    
    return validation_result


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 2:
        excel_file = sys.argv[1]
        pdf_file = sys.argv[2]
    else:
        excel_file = "Data/Legacy/v2.xlsx"
        pdf_file = "Data/Legacy/v2.pdf"
    
    print(f"🔍 Validando conversión:")
    print(f"   Excel: {excel_file}")
    print(f"   PDF: {pdf_file}")
    print()
    
    result = validate_conversion(excel_file, pdf_file)
    
    print(result['report'])
    
    if not result['is_valid']:
        sys.exit(1)
