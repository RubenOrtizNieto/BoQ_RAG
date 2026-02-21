import win32com.client
import os
import json

excel = win32com.client.Dispatch("Excel.Application")
excel.Visible = False
file_path = os.path.abspath(r"..\Data\BoQ_EPC_Substation - Demo Anonima.xlsx")

try:
    wb = excel.Workbooks.Open(file_path, Password="VelvetSweatshop")
    
    sheet = wb.Sheets("2.1")
    
    # Find the header row (look for "Item" or "Description" in the first 20 rows and 5 columns)
    header_row = -1
    for r in range(1, 40):
        val = str(sheet.Cells(r, 2).Value or "").lower()
        if "description" in val or "item" in val or "descripci" in val:
            header_row = r
            break
            
    if header_row != -1:
        headers = []
        for c in range(1, 30):
            val = sheet.Cells(header_row, c).Value
            if val:
                headers.append(str(val))
            else:
                if len(headers) > 0 and not sheet.Cells(header_row, c+1).Value: # double empty to stop
                    break
                    
        # Grab a few rows of data
        data = []
        for r in range(header_row + 1, header_row + 10):
            row_data = []
            is_empty = True
            for c in range(1, len(headers) + 1):
                val = sheet.Cells(r, c).Value
                row_data.append(str(val) if val is not None else "")
                if val: is_empty = False
            if not is_empty:
                data.append(row_data)
                
        print("HEADERS:")
        print(headers)
        print("\nDATA:")
        for d in data:
            print(d)
    else:
        print("Header row not found")
        
    wb.Close(False)
except Exception as e:
    print(f"Error: {e}")
finally:
    excel.Quit()
