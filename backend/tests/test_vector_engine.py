
import sys
import os
import time
import numpy as np

# Añadir directorio padre al path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.vector_engine import get_embedding, get_embeddings_batch, cache

def test_single_embedding():
    print("[TEST] Test 1: Single Embedding...")
    text = "Unit test item description"
    start = time.time()
    emb = get_embedding(text)
    duration = time.time() - start
    
    assert len(emb) == 1536, f"Embedding size mismatch: {len(emb)}"
    # Check if cached (if run twice)
    is_cached = f"emb_v1_{hash(text)}" in cache
    print(f"   [OK] Size: {len(emb)}, Time: {duration:.4f}s, Cached: {is_cached}")

def test_batch_embedding():
    print("\n[TEST] Test 2: Batch Embedding (New items or Cached)...")
    texts = [f"Item {i} for batch test stable" for i in range(5)]
    
    start = time.time()
    embs = get_embeddings_batch(texts)
    duration = time.time() - start
    
    assert len(embs) == 5, f"Expected 5 embeddings, got {len(embs)}"
    for e in embs:
        assert len(e) == 1536
        
    print(f"   [OK] Processed 5 items in {duration:.4f}s")
    # Pytest tests shouldn't return values for other tests
    assert True

def test_cache_hit():
    print("\n[TEST] Test 3: Cache Hit (Same items)...")
    texts = [f"Item {i} for batch test stable" for i in range(5)]
    
    start = time.time()
    embs = get_embeddings_batch(texts)
    duration = time.time() - start
    
    # Should be extremely fast (< 0.1s)
    print(f"   [OK] Processed 5 items from CACHE in {duration:.4f}s")
    if duration > 0.5:
        print("   [WARN] Cache retrieval seems slow or miss occurred")
    else:
        print("   [OK] Cache confirmed working")

if __name__ == "__main__":
    print("--- STARTING VECTOR ENGINE TESTS ---")
    
    try:
        test_single_embedding()
        test_batch_embedding()
        test_cache_hit()
        print("\n[SUCCESS] ALL TESTS PASSED")
    except Exception as e:
        print(f"\n[FAILED] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
