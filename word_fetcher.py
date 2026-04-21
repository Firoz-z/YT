import requests

_API = "https://api.dictionaryapi.dev/api/v2/entries/en/{word}"

# Definitions starting with these words are archaic/rare — skip them
_SKIP_PREFIXES = (
    "archaic", "obsolete", "dated", "historical", "rare",
    "old-fashioned", "formerly", "dialect", "poetic",
)

def _is_archaic(definition: str) -> bool:
    return definition.strip().lower().startswith(_SKIP_PREFIXES)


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

    # First non-archaic definition across all meanings
    part_of_speech = definition = example = ""
    for meaning in data.get("meanings", []):
        for d in meaning.get("definitions", []):
            defn = d.get("definition", "")
            if defn and not _is_archaic(defn):
                part_of_speech = meaning.get("partOfSpeech", "")
                definition     = defn
                example        = d.get("example", "")
                break
        if definition:
            break

    # Fallback: if all definitions are archaic, just take the first one
    if not definition:
        for meaning in data.get("meanings", []):
            defs = meaning.get("definitions", [])
            if defs:
                part_of_speech = meaning.get("partOfSpeech", "")
                definition     = defs[0].get("definition", "")
                example        = defs[0].get("example", "")
                break

    if not definition:
        return None

    # Synonyms across all meanings
    synonyms = []
    for meaning in data.get("meanings", []):
        for d in meaning.get("definitions", []):
            synonyms.extend(d.get("synonyms", []))
        synonyms.extend(meaning.get("synonyms", []))

    seen, unique_syns = set(), []
    for s in synonyms:
        if s.lower() not in seen:
            seen.add(s.lower())
            unique_syns.append(s)

    return {
        "word":           data["word"].lower(),
        "phonetic":       phonetic,
        "audio_url":      audio_url,
        "part_of_speech": part_of_speech,
        "definition":     definition,
        "example":        example,
        "synonyms":       unique_syns[:5],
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
