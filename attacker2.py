import requests
import time

TARGET_URL = "http://127.0.0.1:8000/api/v1/resource" # Change to your actual endpoint

print("🚀 Starting Automated Attack Simulation...")

for i in range(15):
    try:
        # Sending requests with almost 0 variance (Bot-like behavior)
        response = requests.get(TARGET_URL)
        print(f"Request {i+1}: Status {response.status_code}")
        
        if response.status_code == 403:
            print("\n✅ SUCCESS: Hard Block Triggered!")
            data = response.json()
            print(f"🤖 AI Coach Message: {data.get('ai_mentor_coach')}")
            break
            
        time.sleep(1.5) # High RPM
    except Exception as e:
        print(f"Error: {e}")