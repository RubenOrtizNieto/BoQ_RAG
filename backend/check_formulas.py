import openpyxl
import io, msoffcrypto
try:
  from openpyxl.styles.colors import Color
  original_init = Color.__init__
  def patched_init(self, *args, **kwargs):
    try: original_init(self, *args, **kwargs)
    except: original_init(self, rgb='00FFFFFF')
  Color.__init__ = patched_init
except Exception: pass

decrypted_stream=io.BytesIO()
with open('../Data/BoQ_EPC_Substation - Demo Anonima.xlsx','rb') as f:
  office_file=msoffcrypto.OfficeFile(f)
  office_file.load_key(password='VelvetSweatshop')
  office_file.decrypt(decrypted_stream)
decrypted_stream.seek(0)

wb=openpyxl.load_workbook(decrypted_stream, data_only=False)
sheet=wb['2.1']
# Check the columns where QUANTITY, UNIT, UNIT PRICE, TOTAL PRICE are usually present (Columns 6 to 9)
for r in range(5, 18):
    row_data = []
    for c in range(5, 10):
        val = sheet.cell(row=r, column=c).value
        # if val begins with =, it's a formula
        row_data.append(str(val))
    print(f'Row {r}:', row_data)
