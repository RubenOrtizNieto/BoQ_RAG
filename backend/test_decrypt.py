import msoffcrypto
import io
import openpyxl
from openpyxl.styles.colors import Color

# Monkey-patch openpyxl to ignore bad colors
try:
    from openpyxl.descriptors import Typed
    # Color actually uses a Typed or MinMax or standard descriptor. Wait, Color in openpyxl:
    # class Color(Serialisable):
    #   rgb = RGB() # which is a Typed(expected_type=str)
    # Let's just catch all exceptions inside Color's init if possible
    original_init = Color.__init__
    def patched_init(self, *args, **kwargs):
        try:
            original_init(self, *args, **kwargs)
        except ValueError:
            # Fallback
            original_init(self, rgb="00FFFFFF")
    Color.__init__ = patched_init
except Exception as e:
    print(e)
    pass

try:
    decrypted_file = io.BytesIO()
    with open('../Data/BoQ_EPC_Substation - Demo Anonima.xlsx', 'rb') as f:
        office_file = msoffcrypto.OfficeFile(f)
        office_file.load_key(password='VelvetSweatshop')
        office_file.decrypt(decrypted_file)
            
    decrypted_file.seek(0)
    wb = openpyxl.load_workbook(decrypted_file)
    print("Successfully loaded. Sheets:", wb.sheetnames)
except Exception as e:
    import traceback
    traceback.print_exc()
