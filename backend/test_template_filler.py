import sys
import os
sys.path.append(os.path.dirname(__file__))

from services.template_filler import TemplateFiller
from models.boq_models import ItemMapping, BoQItem, MatchSuggestion

tf = TemplateFiller('../Data/BoQ_EPC_Substation - Demo Anonima.xlsx')
tf.load_template()

mappings = [
    ItemMapping(
        v2_item_id="legacy-001",
        v2_description="Legacy surge arrester 120kV",
        v2_full_item=BoQItem(
            item_number="legacy-001",
            description="Legacy surge arrester 120kV",
            unit="Each",
            quantity=15.0,
            characteristics=["120kV", "Polymer"],
            notes="Needs urgent delivery"
        ),
        best_match_v3_id="S.MAIEQU.HVS.766",
        v2_chapter="Legacy electrical",
        v2_subchapter="High Voltage"
    )
]

os.makedirs('boq_extractor_embeddings/outputs/extractions', exist_ok=True)
tf.fill_and_save(mappings, 'boq_extractor_embeddings/outputs/extractions/test_filled_template.xlsx')
print("Test completed.")
