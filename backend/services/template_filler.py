import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from typing import List, Dict, Optional
import os
import io
import msoffcrypto
import msoffcrypto
from collections import defaultdict
from dataclasses import dataclass, field
from models.boq_models import ItemMapping

@dataclass
class AggregationData:
    qty: float = 0.0
    price: float = 0.0
    price_count: int = 0
    sources: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    characteristics: List[str] = field(default_factory=list)

# Monkey-patch openpyxl Color validation to bypass VelvetSweatshop corrupt colors
try:
    from openpyxl.styles.colors import Color
    original_init = Color.__init__
    def patched_init(self, *args, **kwargs):
        try:
            original_init(self, *args, **kwargs)
        except ValueError:
            original_init(self, rgb="00FFFFFF")
    Color.__init__ = patched_init
except Exception:
    pass

class TemplateFiller:
    def __init__(self, template_path: str):
        self.template_path = template_path
        self.wb = None
        # id_map stores: clean_id -> {"sheet": sheet_name, "row": r, "cols": dict_of_col_indexes}
        self.id_map: Dict[str, Dict] = {}

    def load_template(self):
        """Loads the Excel template, decrypts if necessary, and indexes rows across all sheets."""
        if not os.path.exists(self.template_path):
            raise FileNotFoundError(f"Template not found at: {self.template_path}")
            
        print(f"   [INFO] Loading template (with OLE2 decryption if needed): {self.template_path}")
        decrypted_stream = io.BytesIO()
        try:
            with open(self.template_path, "rb") as f:
                office_file = msoffcrypto.OfficeFile(f)
                if office_file.is_encrypted():
                    office_file.load_key(password="VelvetSweatshop")
                    office_file.decrypt(decrypted_stream)
                else:
                    decrypted_stream.write(f.read())
        except Exception as e:
            print(f"   [WARN] msoffcrypto failed ({e}), attempting raw load...")
            with open(self.template_path, "rb") as f:
                decrypted_stream.write(f.read())
                
        decrypted_stream.seek(0)
        self.wb = openpyxl.load_workbook(decrypted_stream)
        
        # Scan all sheets for headers
        for sheet_name in self.wb.sheetnames:
            sheet = self.wb[sheet_name]
            
            header_row = -1
            id_col_idx = -1
            cols_map = {}
            
            # Probe for header rows (usually within first 40 rows)
            for r in range(1, 40):
                for c in range(1, 15):
                    val = str(sheet.cell(row=r, column=c).value or "").strip().lower()
                    if val in ["ref code", "código", "codigo", "code", "id", "item"]:
                        header_row = r
                        id_col_idx = c
                        break
                if header_row != -1:
                    break
            
            if header_row != -1:
                # Map specific data columns
                for c in range(1, 30):
                    val = str(sheet.cell(row=header_row, column=c).value or "").strip().lower()
                    if not val:
                        continue
                    if "quant" in val or "cant" in val or "qty" in val:
                        cols_map['qty'] = c
                    elif "unit price" in val or "precio" in val:
                        cols_map['price'] = c
                    elif "total" in val:
                        cols_map['total'] = c
                    elif val == "notes" or val == "notas":
                        cols_map['notes'] = c
                    elif val == "comments" or val == "comentarios":
                        cols_map['comments'] = c
                
                # Index rows by their ID
                for row in range(header_row + 1, sheet.max_row + 1):
                    cell_val = sheet.cell(row=row, column=id_col_idx).value
                    if cell_val and str(cell_val).strip() != "":
                        clean_id = str(cell_val).strip()
                        self.id_map[clean_id] = {
                            "sheet": sheet_name,
                            "row": row,
                            "cols": cols_map
                        }
        
        print(f"   [INFO] Indexed {len(self.id_map)} V3 items across {len(self.wb.sheetnames)} sheets.")

    def fill_and_save(self, mappings: List[ItemMapping], output_path: str, include_traceability: bool = True):
        """
        Aggregates content via V3 mappings, fills the template (respecting formulas),
        and optionally appends an AI Traceability column outside the main tables.
        """
        if not self.wb:
            raise Exception("Template not loaded. Call load_template() first.")

        # 1. Aggregation (1:M Handling)
        aggregation: Dict[str, AggregationData] = defaultdict(AggregationData)
        
        # Track units to detect incompatible summations (e.g. m vs ud)
        aggregated_units: Dict[str, set] = defaultdict(set)
        # Store structured traceability information grouped
        grouped_traceability: Dict[str, List[Dict]] = defaultdict(list)

        for m in mappings:
            for dest in m.best_match_destinations:
                v3_id = dest.v3_id
                
                if v3_id and v3_id in self.id_map:
                    qty = dest.assigned_absolute_quantity if dest.assigned_absolute_quantity is not None else (m.v2_full_item.quantity or 0.0 if m.v2_full_item else 0.0)
                    price = m.v2_full_item.unit_price or 0.0 if m.v2_full_item else 0.0
                    v2_unit = m.v2_full_item.unit or "N/A" if m.v2_full_item else "N/A"
                    
                    aggregated_units[v3_id].add(str(v2_unit).lower())
                    
                    # We store the *subtotal* in price temporarily to calculate the weighted average later
                    aggregation[v3_id].qty += qty
                    if price > 0:
                         aggregation[v3_id].price += (price * qty)  # Weighted average subtotal accumulated
                         aggregation[v3_id].price_count += 1
                    
                    # Structured Traceability Context
                    trace_entry = {
                        "v2_id": m.v2_item_id,
                        "desc": m.v2_description[:40] + "..." if len(m.v2_description) > 40 else m.v2_description,
                        "qty": qty,
                        "price": price,
                        "unit": v2_unit,
                        "notes": m.v2_full_item.notes if m.v2_full_item and m.v2_full_item.notes else "",
                        "chars": m.v2_full_item.characteristics if m.v2_full_item and m.v2_full_item.characteristics else []
                    }
                    grouped_traceability[v3_id].append(trace_entry)

        # 2. Filling
        print(f"   [INFO] Filling data for {len(aggregation)} aggregated V3 items...")
        
        # Determine traceability columns per sheet
        trace_cols = {}
        if include_traceability:
            for sheet_name in self.wb.sheetnames:
                 sheet = self.wb[sheet_name]
                 # Leave one empty column between the table and the AI Notes
                 trace_col = sheet.max_column + 2
                 trace_cols[sheet_name] = trace_col
                 
                 # Set header somewhere at the top
                 header_cell = sheet.cell(row=2, column=trace_col)
                 header_cell.value = "NOTAS Y TRAZABILIDAD IA"
                 header_cell.font = Font(bold=True, color="FFFFFF")
                 header_cell.fill = PatternFill(start_color="333333", end_color="333333", fill_type="solid")
                 sheet.column_dimensions[openpyxl.utils.get_column_letter(trace_col)].width = 75

        count_filled = 0
        
        for v3_id, data in aggregation.items():
            info = self.id_map[v3_id]
            sheet = self.wb[info['sheet']]
            row_idx = info['row']
            cols = info['cols']
            
            # Unit collision check
            unit_warning = ""
            units_set = aggregated_units[v3_id]
            if len(units_set) > 1:
                unit_warning = f"\n[!! WARNING !!]: Colisión de unidades V2 agrupadas: {', '.join(units_set)}."
            
            # Fill Quantity
            if 'qty' in cols:
                qty_cell = sheet.cell(row=row_idx, column=cols['qty'])
                qty_cell.value = data.qty
                
                # Insertar Native Excel Comments y Background rojo en caso de discordancia
                from openpyxl.comments import Comment
                if include_traceability:
                    trace_comps = [f"{e['v2_id']} ({e['qty']} {e['unit']})" for e in grouped_traceability[v3_id]]
                    if len(trace_comps) > 15:
                        trace_summary = ", ".join(trace_comps[:15]) + f" y {len(trace_comps)-15} ítems más..."
                    else:
                        trace_summary = ", ".join(trace_comps)
                        
                    trace_str = f"Trazabilidad: Procede de {trace_summary}"
                    if unit_warning:
                        qty_cell.fill = PatternFill(start_color="FFFF0000", end_color="FFFF0000", fill_type="solid")
                        trace_str = f"ALERTA: Discordancia de Unidades identificada entre Orígenes. Revisar suma.{unit_warning}\n\n" + trace_str
                    qty_cell.comment = Comment(trace_str, "AI System")
                elif unit_warning:
                    qty_cell.fill = PatternFill(start_color="FFFF0000", end_color="FFFF0000", fill_type="solid")
                    qty_cell.comment = Comment(f"ALERTA: Discordancia de Unidades identificada entre Orígenes. Revisar suma.{unit_warning}", "AI System")
                
            # Fill Weighted Average Price
            if 'price' in cols and data.price_count > 0:
                if data.qty > 0:
                    # Weighted average: Sum(Price * Qty) / Sum(Qty)
                    weighted_avg_price = data.price / data.qty
                else:
                    # Fallback if qty is 0 but price exists (unlikely but safe)
                    weighted_avg_price = 0.0
                sheet.cell(row=row_idx, column=cols['price']).value = weighted_avg_price
            
            # Note: We specifically DO NOT touch cols['total'] or any existing formula.
            
            # Fill Traceability Stuctured String
            if include_traceability:
                target_col = trace_cols[info['sheet']]
                
                trace_lines = []
                trace_entries = grouped_traceability[v3_id]
                trace_lines.append(f"AGRUPACIÓN V2 ({len(trace_entries)} ítems origen):")
                if unit_warning:
                    trace_lines.append(unit_warning)
                
                for idx, entry in enumerate(trace_entries):
                    if idx >= 40:
                        trace_lines.append(f"... ¡Y {len(trace_entries)-40} ítems adicionales resumidos! (Límite de excel superado)")
                        break
                        
                    line = f"- [{entry['v2_id']}] {entry['desc']} | Cant: {entry['qty']} {entry['unit']}"
                    if entry['price'] > 0:
                        line += f" | {entry['price']}€"
                    trace_lines.append(line)
                    
                    if entry['notes']:
                        trace_lines.append(f"    * Nota: {entry['notes']}")
                    if entry['chars']:
                        trace_lines.append(f"    * Atributos: {', '.join(entry['chars'])}")
                        
                trace_lines.append("=======================")
                if data.qty > 0:
                    trace_lines.append(f"Total Integrado V3: {data.qty}")
                
                final_text = "\n".join(trace_lines)
                
                target_cell = sheet.cell(row=row_idx, column=target_col)
                target_cell.value = final_text
                target_cell.alignment = Alignment(wrap_text=True, vertical='top')

            count_filled += 1

        # Save
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self.wb.save(output_path)
        print(f"   [SUCCESS] Exported filled BoQ to: {output_path}")
        print(f"      Items filled: {count_filled}")
