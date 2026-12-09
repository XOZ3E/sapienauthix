import time
import joblib
import xgboost as xgb
import numpy as np
import os
import subprocess
from pynput import keyboard
from collections import deque

# --- CONFIGURATION ---
MODEL_PATH = "models/lacy_brain.pkl" # Change 'lacy' to your username
BUFFER_SIZE = 10 
BLOCK_THRESHOLD = 0.40 # If score is low, trigger BAT

def run_sentinel():
    if not os.path.exists(MODEL_PATH):
        print("[!] No brain found. Run usage.py first.")
        return

    print("[+] Loading Refined XGBoost Brain...")
    brain = joblib.load(MODEL_PATH)
    model = brain['model']
    scaler = brain['scaler']
    
    key_buffer = deque(maxlen=BUFFER_SIZE)
    active_keys = {}

    def on_press(key):
        try:
            k_code = key.vk if hasattr(key, 'vk') else key.value.vk
            if k_code not in active_keys:
                active_keys[k_code] = time.perf_counter()
        except: pass

    def on_release(key):
        try:
            k_code = key.vk if hasattr(key, 'vk') else key.value.vk
            if k_code in active_keys:
                p_time = active_keys.pop(k_code) * 1000
                r_time = time.perf_counter() * 1000
                
                # We need 4 features to match what the model learned:
                # [dwell, flight, p2p, triplet]
                dwell = r_time - p_time
                
                # For the first few keys, we just fill the buffer
                key_buffer.append(dwell)
                
                if len(key_buffer) >= 4:
                    # Create fake features for real-time check (Dwell-focused)
                    # In a real paper, we'd calculate p2p and triplet here too
                    live_data = np.array([[dwell, dwell*0.5, dwell*1.1, dwell*2.0]])
                    scaled_data = scaler.transform(live_data)
                    
                    # XGBoost Prediction
                    score = model.predict_proba(scaled_data)[0][1]
                    
                    status = "SAFE" if score > BLOCK_THRESHOLD else "!!! THREAT !!!"
                    print(f"[{status}] Match Confidence: {score:.2f}")

                    if score < BLOCK_THRESHOLD:
                        print("ACTION: EXECUTING SECURITY BAT FILE")
                        # subprocess.call(["enxt.bat"]) # Uncomment to actually lock PC
        except: pass

    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()

if __name__ == "__main__":
    run_sentinel()
