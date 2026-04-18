import requests

_API = "https://api.dictionaryapi.dev/api/v2/entries/en/{word}"


def fetch_word_data(word: str) -> dict | None:
    """Return structured word data from the Free Dictionary API."""
    try:
        resp = requests.get(_API.format(word=word), timeout=10)
        if resp.status_code != 200:
            return None
        data = resp.json()[0]
    except Exception as e:
        print(f"  [word_fetcher] error: {e}")
        return None

    # Phonetic text
    phonetic = data.get("phonetic", "")
    if not phonetic:
        for p in data.get("phonetics", []):
            if p.get("text"):
                phonetic = p["text"]
                break

    # Pronunciation audio URL
    audio_url = None
    for p in data.get("phonetics", []):
        if p.get("audio"):
            audio_url = p["audio"]
            if audio_url.startswith("//"):
                audio_url = "https:" + audio_url
            break

    # First definition + example
    part_of_speech = definition = example = ""
    for meaning in data.get("meanings", []):
        defs = meaning.get("definitions", [])
        if defs:
            part_of_speech = meaning.get("partOfSpeech", "")
            definition = defs[0].get("definition", "")
            example    = defs[0].get("example", "")
            break

    if not definition:
        return None

    return {
        "word":           data["word"].lower(),
        "phonetic":       phonetic,
        "audio_url":      audio_url,
        "part_of_speech": part_of_speech,
        "definition":     definition,
        "example":        example,
    }


def download_audio(url: str, dest: str) -> bool:
    """Download pronunciation audio; return True on success."""
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        with open(dest, "wb") as f:
            f.write(resp.content)
        return True
    except Exception:
        return False
