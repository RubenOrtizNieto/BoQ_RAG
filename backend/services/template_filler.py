import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from typing import List, Dict, Optional
import os
from collections import defaultdict
from models.boq_models import ItemMapping

class TemplateFiller:
    def __init__(self, template_path: str):
        self.template_path = template_path
        self.wb = None
        self.sheet = None
        self.id_map = {}  # Map V3 Item ID -> Row Index

    def load_template(self):
        """Loads the Excel template and indexes rows by Item ID."""
        if not os.path.exists(self.template_path):
            raise FileNotFoundError(f"Template not found at: {self.template_path}")
        
        self.wb = openpyxl.load_workbook(self.template_path)
        self.sheet = self.wb.active  # Assume first sheet is the BoQ
        
        # Analyze headers to find ID column
        header_row = 1
        id_col_idx = None
        
        # Simple heuristic: Look for "Codigo", "Code", "ID" in first 10 rows
        for r in range(1, 11):
            for c in range(1, 10):
                cell_val = self.sheet.cell(row=r, column=c).value
                if cell_val and isinstance(cell_val, str):
                    if any(x in cell_val.lower() for x in ['código', 'codigo', 'code', 'id', 'item']):
                        header_row = r
                        id_col_idx = c
                        break
            if id_col_idx:
                break
        
        if not id_col_idx:
            print("[WARN] Could not detect ID column in template. Assuming Column A (1).")
            id_col_idx = 1
            header_row = 1

        # Index the sheet
        print(f"   [INFO] Indexing template items from Column {id_col_idx} (Starting row {header_row+1})...")
        for row in range(header_row + 1, self.sheet.max_row + 1):
            cell_val = self.sheet.cell(row=row, column=id_col_idx).value
            if cell_val:
                clean_id = str(cell_val).strip()
                self.id_map[clean_id] = row
        
        print(f"   [INFO] Indexed {len(self.id_map)} V3 items from template.")

    def fill_and_save(self, mappings: List[ItemMapping], output_path: str):
        """
        Aggregates content via V3 mappings and fills the template.
        """
        if not self.wb:
            raise Exception("Template not loaded. Call load_template() first.")

        # 1. Aggregation
        aggregation = defaultdict(lambda: {
            'qty': 0.0,
            'sources': [],
            'notes': set()
        })

        for m in mappings:
            # Check if this item has a CONFIRMED match (automated or manual)
            v3_id = m.best_match_v3_id
            
            # If there's a correction in the future, we would use it here.
            # For now, we trust best_match_v3_id from the pipeline.
            
            if v3_id and v3_id in self.id_map:
                qty = 0.0
                if m.v2_full_item:
                    qty = m.v2_full_item.quantity
                
                aggregation[v3_id]['qty'] += qty
                
                # Collect source info for traceability
                source_desc = m.v2_description[:30] + "..." if len(m.v2_description) > 30 else m.v2_description
                aggregation[v3_id]['sources'].append(f"{m.v2_item_id}: {source_desc} ({qty})")
                
                if m.v2_full_item and m.v2_full_item.notes:
                    aggregation[v3_id]['notes'].add(m.v2_full_item.notes)

        # 2. Filling
        print(f"   [INFO] Filling data for {len(aggregation)} aggregated V3 items...")
        
        # We need to find which columns are Quantity, Price, Notes.
        # Simple heuristic: look for headers again or assume standard offsets from ID.
        # Let's try to find headers.
        qty_col = None
        price_col = None
        notes_col = None
        
        # Scan header row
        header_row = 1 # Simplified, reused from load but we don't store it in self. 
        # Refetching logic is safer or storing it in __init__
        
        for c in range(1, 20):
             val = self.sheet.cell(row=header_row, column=c).value
             if val and isinstance(val, str):
                 v = val.lower()
                 if 'cant' in v or 'qty' in v or 'total' in v or 'medición' in v:
                     qty_col = c
                 elif 'precio' in v or 'price' in v or 'unitario' in v:
                     price_col = c
                 elif 'notas' in v or 'obs' in v or 'comentarios' in v:
                     notes_col = c

        # Fallbacks
        if not qty_col: qty_col = 4 # D
        if not price_col: price_col = 5 # E
        if not notes_col: notes_col = 6 # F (or whatever)

        count_filled = 0
        for v3_id, data in aggregation.items():
            row_idx = self.id_map[v3_id]
            
            # Fill Quantity
            qty_cell = self.sheet.cell(row=row_idx, column=qty_col)
            qty_cell.value = data['qty']
            
            # Fill Notes/Traceability
            # If notes column exists, put sources there
            if notes_col:
                sources_text = "\n".join(data['sources'])
                existing_notes = self.sheet.cell(row=row_idx, column=notes_col).value or ""
                new_notes = f"{existing_notes}\n[Origen V2]:\n{sources_text}".strip()
                self.sheet.cell(row=row_idx, column=notes_col).value = new_notes
                self.sheet.cell(row=row_idx, column=notes_col).alignment = Alignment(wrap_text=True)

            count_filled += 1

        # Save
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self.wb.save(output_path)
        print(f"   [SUCCESS] Exported filled BoQ to: {output_path}")
        print(f"      Items filled: {count_filled}")
