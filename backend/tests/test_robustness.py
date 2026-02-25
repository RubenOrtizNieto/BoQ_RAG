import pytest
import os
import threading
from concurrent.futures import ThreadPoolExecutor
# Fix syspath
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from services.feedback_service import FeedbackManager

def test_singleton_mutex_locks():
    # 1. Ensure FeedbackManager operates as a strict Singleton across threads
    instances = []
    
    def fetch_instance():
        fm = FeedbackManager()
        # Mock pending writes
        fm._pending_updates += 1
        return id(fm)
        
    # Simulate 50 concurrent web requests importing and instantiating it
    with ThreadPoolExecutor(max_workers=50) as executor:
        futures = [executor.submit(fetch_instance) for _ in range(50)]
        for f in futures:
            instances.append(f.result())
            
    # All 50 threads MUST have received the EXACT same object instance memory ID
    assert len(set(instances)) == 1, "FeedbackManager is not thread-safe or not a Singleton!"
    
    # 2. Re-instantiate locally to verify pending updates was shared and aggregated
    fm_check = FeedbackManager()
    assert fm_check._pending_updates == 50, f"Mutex lock failed to sync shared state. Expected 50, got {fm_check._pending_updates}"
    print("\n[SUCCESS] Singleton and Threading Locks hold firmly.")
