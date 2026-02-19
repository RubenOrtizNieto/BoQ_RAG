import openpyxl
import os
from openpyxl.styles import Font, PatternFill, Alignment

# Ensure directory exists
output_dir = os.path.join("backend", "Data", "Standard")
os.makedirs(output_dir, exist_ok=True)
output_file = os.path.join(output_dir, "v3_template.xlsx")

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Presupuesto V3"

# Headers
headers = ["ID", "Capítulo", "Descripción", "Cantidad", "Precio Unitario", "Importe", "Notas"]
ws.append(headers)

# Style Headers
header_font = Font(bold=True, color="FFFFFF")
header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")

for cell in ws[1]:
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal="center")

# Dummy Items
items = [
    ("01.01", "01", "Limpieza de terreno a mano", 0, 15.50, 0, ""),
    ("01.02", "01", "Excavación en zanjas", 0, 25.00, 0, ""),
    ("02.01", "02", "Hormigón de limpieza HL-150", 0, 95.00, 0, ""),
    ("02.02", "02", "Hormigón armado HA-25 cimentación", 0, 120.00, 0, ""),
    ("03.01", "03", "Muro de ladrillo perforado", 0, 45.00, 0, "")
]

for item in items:
    ws.append(item)

# Save
wb.save(output_file)
print(f"Template created at {output_file}")
