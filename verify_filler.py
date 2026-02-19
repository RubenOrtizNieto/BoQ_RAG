import sys
import os

# Add backend to path
sys.path.append(os.path.join(os.getcwd(), 'backend'))

from models.boq_models import ItemMapping, BoQItem
from services.template_filler import TemplateFiller

def verify_template_filler():
    print("[INFO] Verifying TemplateFiller...")
    
    template_path = "backend/Data/Standard/v3_template.xlsx"
    output_path = "backend/Data/Standard/v3_filled_verification.xlsx"
    
    if not os.path.exists(template_path):
        print(f"[ERROR] Template not found at {template_path}")
        return

    # Mock Mappings
    mappings = [
        ItemMapping(
            v2_item_id="Mapping_1",
            v2_description="Limpieza manual del terreno",
            v2_full_item=BoQItem(
                item_number="Mapping_1",
                description="Limpieza manual del terreno",
                unit="m2",
                quantity=100.0,
                unit_price=10.0,
                total_price=1000.0,
                notes="Zona norte"
            ),
            best_match_v3_id="01.01", # Should match "Limpieza de terreno a mano"
            top_5_suggestions=[]
        ),
        ItemMapping(
            v2_item_id="Mapping_2",
            v2_description="Limpieza zona sur",
            v2_full_item=BoQItem(
                item_number="Mapping_2",
                description="Limpieza zona sur",
                unit="m2",
                quantity=50.0,
                unit_price=10.0,
                total_price=500.0,
                notes="Zona sur"
            ),
            best_match_v3_id="01.01", # Same ID, should aggregate to 150.0
            top_5_suggestions=[]
        ),
        ItemMapping(
            v2_item_id="Mapping_3",
            v2_description="Hormigón cimentación",
            v2_full_item=BoQItem(
                item_number="Mapping_3",
                description="Hormigón cimentación",
                unit="m3",
                quantity=20.0,
                unit_price=110.0,
                total_price=2200.0
            ),
            best_match_v3_id="02.02", # Should match "Hormigón armado HA-25 cimentación"
            top_5_suggestions=[]
        ),
         ItemMapping(
            v2_item_id="Mapping_NonExistent",
            v2_description="Item sin match en plantilla",
            v2_full_item=BoQItem(
                item_number="Mapping_4",
                description="Algo raro",
                unit="ud",
                quantity=1.0,
                unit_price=1.0,
                total_price=1.0
            ),
            best_match_v3_id="99.99", # ID doesn't exist in template
            top_5_suggestions=[]
        )
    ]

    try:
        filler = TemplateFiller(template_path)
        filler.load_template()
        filler.fill_and_save(mappings, output_path)
        
        print(f"[SUCCESS] Filled Excel saved to {output_path}")
        print("   Verify that ID 01.01 has quantity 150.0")
        print("   Verify that ID 02.02 has quantity 20.0")
        
    except Exception as e:
        print(f"[ERROR] Error during verification: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    verify_template_filler()
