"""
llm.py — Groq LLM calls for definition, example sentence, memory tip, synonyms.
Falls back to dictionary data if Groq is unavailable or key is missing.
"""
import os
import json
from groq import Groq

_MODEL = "llama-3.3-70b-versatile"

_PROMPT = """You are a vocabulary assistant for an English learning YouTube channel.

Given the word "{word}", return a JSON object with exactly these 4 fields:

{{
  "definition": "The primary, most commonly used modern meaning. One clear sentence. No archaic or technical meanings.",
  "example": "One natural, vivid example sentence that clearly shows the word's meaning. Make it memorable.",
  "memory_tip": "One creative sentence to help remember this word. Use wordplay, sound-alikes, vivid imagery, or associations. Start with 'Think of' or 'Remember'. Max 20 words.",
  "synonyms": ["synonym1", "synonym2", "synonym3", "synonym4", "synonym5"]
}}

Rules:
- Return ONLY the JSON object, no explanation, no markdown
- Definition must be the everyday modern meaning
- Example sentence must use the word naturally
- Memory tip must be clever and memorable
- Synonyms must be common English words

Word: {word}"""


def enrich_word_data(word: str, fallback: dict) -> dict:
    """
    Call Groq to get definition, example, memory tip and synonyms.
    If Groq fails or key is missing, returns fallback (dictionary API data) unchanged.
    """
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        print("  [llm] GROQ_API_KEY not set — using dictionary data")
        return fallback

    try:
        client   = Groq(api_key=api_key)
        response = client.chat.completions.create(
            model    = _MODEL,
            messages = [{"role": "user", "content": _PROMPT.format(word=word)}],
            temperature      = 0.7,
            max_tokens       = 300,
            response_format  = {"type": "json_object"},
        )
        raw  = response.choices[0].message.content.strip()
        data = json.loads(raw)

        # Validate all expected fields are present and non-empty
        for field in ("definition", "example", "memory_tip", "synonyms"):
            if not data.get(field):
                raise ValueError(f"missing field: {field}")

        print(f"  [llm] definition  : {data['definition'][:70]}...")
        print(f"  [llm] example     : {data['example'][:70]}...")
        print(f"  [llm] memory_tip  : {data['memory_tip']}")
        print(f"  [llm] synonyms    : {data['synonyms']}")

        return {
            **fallback,
            "definition":  data["definition"],
            "example":     data["example"],
            "memory_tip":  data["memory_tip"],
            "synonyms":    data["synonyms"][:5],
        }

    except Exception as e:
        print(f"  [llm] error ({e}) — falling back to dictionary data")
        return fallback
