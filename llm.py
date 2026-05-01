import os
from groq import Groq

client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))

def call_llm(system: str, user: str, max_tokens: int = 800) -> str:
    """Call Groq LLaMA 70B. Returns raw text."""
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ],
        temperature=0.2,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content