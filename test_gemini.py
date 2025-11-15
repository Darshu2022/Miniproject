"""Quick test script to verify Gemini API connection"""
import requests
import os

# Get API key from app.py or environment
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', 'AIzaSyDc-apimoZWIXpwRHpFbtahlnm6Hp_wRKc')

print("Testing Gemini API connection...")
print(f"API Key: {GEMINI_API_KEY[:20]}...")

# Test with gemini-1.5-flash
url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"

payload = {
    "contents": [{
        "parts": [{
            "text": "Say hello in one word"
        }]
    }]
}

try:
    print("\nTrying gemini-1.5-flash...")
    response = requests.post(url, json=payload, timeout=10)
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        if data.get('candidates'):
            text = data['candidates'][0]['content']['parts'][0]['text']
            print(f"✅ SUCCESS! Response: {text}")
        else:
            print(f"❌ No candidates in response: {data}")
    else:
        print(f"❌ Error: {response.status_code}")
        print(f"Response: {response.text[:500]}")
        
except requests.exceptions.RequestException as e:
    print(f"❌ Connection Error: {e}")
except Exception as e:
    print(f"❌ Error: {e}")

