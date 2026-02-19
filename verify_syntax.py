
import sys
import os

# Add backend to path
sys.path.append(os.path.abspath("backend"))

try:
    print("Importing models...")
    from models.boq_models import ItemMapping, MatchSuggestion
    print("Models imported successfully.")
    
    print("Importing openai_extractor...")
    from services import openai_extractor
    print("openai_extractor imported successfully.")
    
    print("Syntax verification PASSED.")
except Exception as e:
    print(f"Syntax verification FAILED: {e}")
    import traceback
    traceback.print_exc()
