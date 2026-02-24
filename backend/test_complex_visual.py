import sys
import os
import time

# Ensure imports work
sys.path.append(os.path.join(os.path.dirname(__file__)))

from boq_pipeline import process_excel_in_chunks

if __name__ == "__main__":
    test_file = "../Data/BoQ_EPC_Substation - Demo Anonima.xlsx"
    if not os.path.exists(test_file):
        print(f"File not found: {test_file}")
        sys.exit(1)
        
    print(f"Testing extraction on {test_file}...")
    start = time.time()
    
    # We will just test the extraction part, which uses the new JSON pathway
    boq = process_excel_in_chunks(test_file, chunk_size=40, save_path="test_complex_visual_output.json")
    
    end = time.time()
    print(f"Extraction completed in {end - start:.2f} seconds.")
    print(f"Total Chapters extracted: {len(boq.chapters)}")
    print("Check test_complex_visual_output.json for details.")
