import numpy as np

def simulate_scores(dense_sims, raw_bm25s, query_len=10, bm25_weight=0.3, chapter_bonus_val=0.15, id_bonus_val=0.1, spatial_val=0.0):
    max_score = np.max(raw_bm25s)
    
    # OLD LOGIC
    old_denominator = max(max_score, 10.0)
    old_bm25_scores = np.maximum(0, raw_bm25s) / old_denominator
    
    # NEW LOGIC
    # A typical BM25 score per word is around 2.0 to 3.0. 
    # By expecting a max score proportional to query length, we prevent a bad "best" match from getting 1.0
    expected_max = query_len * 2.5
    new_denominator = max(max_score, expected_max, 10.0)
    new_bm25_scores = np.maximum(0, raw_bm25s) / new_denominator
    
    print(f"OLD Denominator: {old_denominator:.1f} | NEW Denominator: {new_denominator:.1f} (Expected Max: {expected_max})")
    
    for i in range(len(dense_sims)):
        similarity = dense_sims[i]
        
        # We also might want to stretch the cosine similarity, because ada-002 text embeddings 
        # naturally bottom out around 0.70 - 0.75 for unrelated text.
        # Adjusted Sim: (sim - 0.75) / 0.25. If sim < 0.75, it's 0.
        adjusted_sim = max(0.0, (similarity - 0.70) / 0.30)
        
        # OLD
        old_combined = (similarity * (1.0 - bm25_weight)) + (old_bm25_scores[i] * bm25_weight)
        old_final = old_combined + chapter_bonus_val + id_bonus_val + spatial_val
        old_capped = min(0.99, old_final)
        
        # NEW
        new_combined = (adjusted_sim * (1.0 - bm25_weight)) + (new_bm25_scores[i] * bm25_weight)
        new_final = new_combined + chapter_bonus_val + id_bonus_val + spatial_val
        new_capped = min(0.99, new_final)
        
        print(f"Doc {i}: Dense={similarity:.2f} (Adj={adjusted_sim:.2f}), BM25={raw_bm25s[i]:.1f}")
        print(f"  -> OLD: NormBM25={old_bm25_scores[i]:.2f} | Final={old_capped:.3f}")
        print(f"  -> NEW: NormBM25={new_bm25_scores[i]:.2f} | Final={new_capped:.3f}")
        print()

if __name__ == "__main__":
    dense_sims = [0.85, 0.84, 0.83, 0.82, 0.81]
    raw_bm25s = [12.0, 11.5, 11.0, 10.5, 10.0]
    
    print("Test 1: Normal query length (10 words)")
    simulate_scores(dense_sims, raw_bm25s, query_len=10)

    print("\nTest 2: Perfect match query (5 words, max BM25 is 15)")
    simulate_scores([0.95, 0.84, 0.83, 0.82, 0.81], [15.0, 11.5, 11.0, 10.5, 10.0], query_len=5)
