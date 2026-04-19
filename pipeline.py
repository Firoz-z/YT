"""Main pipeline — fetches today's word, builds two videos, uploads them."""
import os
import shutil
from datetime import date

from word_fetcher import fetch_word_data, download_audio
from tts import generate_intro, generate_narration
from video_builder import create_short, create_long_video
from uploader import upload_both
from config import TEMP_DIR, OUTPUT_DIR


def _get_todays_word() -> str:
    with open("words.txt") as f:
        words = [
            w.strip().lower()
            for w in f
            if w.strip() and not w.startswith("#")
        ]
    days = (date.today() - date(2024, 1, 1)).days
    return words[days % len(words)]


def run() -> None:
    os.makedirs(TEMP_DIR,   exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    word = _get_todays_word()
    print(f"Today's word: {word}")

    # 1 — fetch dictionary data
    word_data = fetch_word_data(word)
    if not word_data:
        raise RuntimeError(f"Could not fetch data for '{word}'")

    print(f"  phonetic   : {word_data['phonetic']}")
    print(f"  pos        : {word_data['part_of_speech']}")
    print(f"  definition : {word_data['definition'][:80]}...")

    # 2 — pronunciation audio
    pron_path = os.path.join(TEMP_DIR, "pronunciation.mp3")
    has_pron  = False
    if word_data["audio_url"]:
        has_pron = download_audio(word_data["audio_url"], pron_path)
        print(f"  pron audio : {'ok' if has_pron else 'unavailable'}")

    pron_arg = pron_path if has_pron else ""

    # 3 — intro + narration audio
    intro_path      = os.path.join(TEMP_DIR, "intro.mp3")
    narration_short = os.path.join(TEMP_DIR, "narration_short.mp3")
    narration_long  = os.path.join(TEMP_DIR, "narration_long.mp3")
    generate_intro(intro_path)
    generate_narration(word_data, narration_short, slow=False)
    generate_narration(word_data, narration_long,  slow=True)
    print("  narration  : intro + normal + slow generated")

    today = date.today().isoformat()

    # 4 — build Short (9:16 vertical, ~18s with intro)
    short_path = os.path.join(OUTPUT_DIR, f"{word}_{today}_short.mp4")
    create_short(word_data, intro_path, pron_arg, narration_short, short_path)
    print(f"  short      : {short_path}")

    # 5 — build long video (16:9 horizontal, ~33s with intro, slow narration)
    long_path = os.path.join(OUTPUT_DIR, f"{word}_{today}_video.mp4")
    create_long_video(word_data, intro_path, pron_arg, narration_long, long_path)
    print(f"  long video : {long_path}")

    # 6 — upload both
    ids = upload_both(short_path, long_path, word_data)
    print(f"  short      : https://youtube.com/shorts/{ids['short_id']}")
    print(f"  video      : https://youtube.com/watch?v={ids['video_id']}")

    # 7 — cleanup
    shutil.rmtree(TEMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    run()
