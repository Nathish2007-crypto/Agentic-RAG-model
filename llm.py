import os

from openai import OpenAI


def get_chat():
    client = OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.getenv("LLM_BASE_URL") or None,
        timeout=60,      # give up after 60 seconds instead of hanging
        max_retries=3,   # retry automatically on 503 "high demand" and 429
    )
    model = os.environ["LLM_MODEL"]

    def chat(system, user):
        resp = client.chat.completions.create(
            model=model,
            temperature=0.2,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""

    return chat