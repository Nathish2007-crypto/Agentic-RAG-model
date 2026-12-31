import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

key = os.environ["LLM_API_KEY"]
model = os.environ["LLM_MODEL"]
url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

print("Model:", model)
start = time.time()
try:
    r = requests.post(
        url,
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
        json={"contents": [{"parts": [{"text": "Say hi in 5 words"}]}]},
        timeout=60,
    )
    print("Status:", r.status_code)
    print(r.text[:400])
except Exception as e:
    print("ERROR:", type(e).__name__, "-", str(e)[:300])
print(f"Took {time.time() - start:.1f} seconds")
