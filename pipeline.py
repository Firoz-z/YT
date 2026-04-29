"""Main pipeline — fetches today's word, builds video, uploads it."""
import os
import sys
import random
from datetime import date, datetime, timezone

from word_fetcher import fetch_word_data, download_audio
from video_builder import create_short
from image_fetcher import fetch_word_images
from llm import enrich_word_data
from uploader import upload_short_only
from config import TEMP_DIR, OUTPUT_DIR

VIDEOS_PER_DAY = 3
WORD_LOG       = "uploaded_words.md"


def _log_word(word: str) -> None:
    if not os.path.exists(WORD_LOG):
        with open(WORD_LOG, "w") as f:
            f.write("# Uploaded Words\n\n")
    with open(WORD_LOG, "a") as f:
        f.write(f"{word}\n")


def _get_word(slot: int) -> str:
    """Pick a unique word for today's slot.
    Each cycle through the full list uses a different shuffle so order varies
    between cycles while guaranteeing no repeats within a cycle.
    """
    with open("words.txt") as f:
        words = [
            w.strip().lower()
            for w in f
            if w.strip() and not w.startswith("#")
        ]
    days        = (date.today() - date(2024, 1, 1)).days
    global_slot = days * VIDEOS_PER_DAY + slot
    cycle       = global_slot // len(words)
    position    = global_slot % len(words)

    rng = random.Random(cycle)
    shuffled = words[:]
    rng.shuffle(shuffled)
    return shuffled[position]


def run(slot: int = 0) -> None:
    os.makedirs(TEMP_DIR,   exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    word = _get_word(slot)
    print(f"\n[slot {slot}] word: {word}")

    # 1 — fetch dictionary data (phonetic + audio URL)
    word_data = fetch_word_data(word)
    if not word_data:
        print(f"  skipping — no dictionary data for '{word}'")
        return

    # 2 — enrich with Groq (definition, example, memory tip, synonyms)
    word_data = enrich_word_data(word, word_data)

    print(f"  phonetic   : {word_data['phonetic']}")
    print(f"  definition : {word_data['definition'][:80]}...")
    print(f"  synonyms   : {word_data.get('synonyms', [])}")

    # 2 — pronunciation audio
    pron_path = os.path.join(TEMP_DIR, f"pron_{slot}.mp3")
    has_pron  = False
    if word_data["audio_url"]:
        has_pron = download_audio(word_data["audio_url"], pron_path)
    pron_arg = pron_path if has_pron else ""

    # 3 — background images (Pexels, definition-keyword search)
    word_images = fetch_word_images(word_data, count=5)
    print(f"  images     : {len(word_images)} fetched")

    today = date.today().isoformat()

    # 4 — build Short (per-scene audio + sync, hook + definition + synonyms + tip)
    short_path = os.path.join(OUTPUT_DIR, f"{word}_{today}_s{slot}_short.mp4")
    create_short(word_data, pron_arg, short_path, word_images=word_images)

    # 5 — upload
    short_id = upload_short_only(short_path, word_data)
    print(f"  short  → https://youtube.com/shorts/{short_id}")

    # 6 — log word to repo file (committed back by the workflow)
    _log_word(word)

    # cleanup
    if os.path.exists(pron_path):
        os.remove(pron_path)


def _slot_from_hour() -> int:
    """Map current UTC hour to a slot (0-2) matching the cron schedule."""
    hour = datetime.now(timezone.utc).hour
    if hour < 12:   return 0
    elif hour < 17: return 1
    else:           return 2


if __name__ == "__main__":
    slot = int(sys.argv[1]) if len(sys.argv) > 1 else _slot_from_hour()
    run(slot)
