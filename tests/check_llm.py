import os
import time

import openai
from dotenv import load_dotenv

load_dotenv()

client = openai.OpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.environ["LLM_BASE_URL"],
    timeout=30,
    max_retries=0,
)

print("Model:", os.environ["LLM_MODEL"])
start = time.time()
try:
    r = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "user", "content": "Say hi in 5 words"}],
    )
    print("OK:", r.choices[0].message.content)
except Exception as e:
    print("ERROR:", type(e).__name__, "-", str(e)[:300])
print(f"Took {time.time() - start:.1f} seconds")
