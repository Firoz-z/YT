"""Main pipeline — fetches today's word, builds two videos, uploads them."""
import os
import sys
import shutil
from datetime import date, datetime, timezone

from word_fetcher import fetch_word_data, download_audio
from tts import generate_narration
from video_builder import create_short, create_long_video
from image_fetcher import fetch_word_image
from uploader import upload_short_only
from config import TEMP_DIR, OUTPUT_DIR

VIDEOS_PER_DAY = 5


def _get_word(slot: int) -> str:
    """Pick a unique word for today's slot. No word repeats until list is exhausted."""
    with open("words.txt") as f:
        words = [
            w.strip().lower()
            for w in f
            if w.strip() and not w.startswith("#")
        ]
    days  = (date.today() - date(2024, 1, 1)).days
    index = (days * VIDEOS_PER_DAY + slot) % len(words)
    return words[index]


def run(slot: int = 0) -> None:
    os.makedirs(TEMP_DIR,   exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    word = _get_word(slot)
    print(f"\n[slot {slot}] word: {word}")

    # 1 — fetch dictionary data
    word_data = fetch_word_data(word)
    if not word_data:
        print(f"  skipping — no dictionary data for '{word}'")
        return

    print(f"  phonetic   : {word_data['phonetic']}")
    print(f"  definition : {word_data['definition'][:80]}...")

    # 2 — pronunciation audio
    pron_path = os.path.join(TEMP_DIR, f"pron_{slot}.mp3")
    has_pron  = False
    if word_data["audio_url"]:
        has_pron = download_audio(word_data["audio_url"], pron_path)
    pron_arg = pron_path if has_pron else ""

    # 3 — TTS narration
    narration_short = os.path.join(TEMP_DIR, f"narration_short_{slot}.mp3")
    narration_long  = os.path.join(TEMP_DIR, f"narration_long_{slot}.mp3")
    generate_narration(word_data, narration_short, slow=False)
    generate_narration(word_data, narration_long,  slow=True)

    # 4 — word image
    word_image = fetch_word_image(word)
    print(f"  image      : {'ok' if word_image else 'none'}")

    today = date.today().isoformat()

    # 5 — build Short only (long video disabled until quota increase approved)
    short_path = os.path.join(OUTPUT_DIR, f"{word}_{today}_s{slot}_short.mp4")
    create_short(word_data, pron_arg, narration_short, short_path, word_image=word_image)

    short_id = upload_short_only(short_path, word_data)
    print(f"  short  → https://youtube.com/shorts/{short_id}")

    # cleanup slot temp files
    for f in [pron_path, narration_short, narration_long]:
        if os.path.exists(f):
            os.remove(f)


def _slot_from_hour() -> int:
    """Map current UTC hour to a slot (0-4) matching the cron schedule."""
    hour = datetime.now(timezone.utc).hour
    if hour < 9:    return 0   # 7:00 AM trigger
    elif hour < 13: return 1   # 11:00 AM trigger
    elif hour < 17: return 2   # 3:00 PM trigger
    elif hour < 20: return 3   # 6:30 PM trigger
    else:           return 4   # 9:00 PM trigger


if __name__ == "__main__":
    slot = int(sys.argv[1]) if len(sys.argv) > 1 else _slot_from_hour()
    run(slot)
