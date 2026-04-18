"""Main pipeline — fetches today's word, builds the video, uploads it."""
import os
import shutil
from datetime import date

from word_fetcher import fetch_word_data, download_audio
from tts import generate_narration
from video_builder import create_video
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

    # 2 — pronunciation audio (dictionary API)
    pron_path = os.path.join(TEMP_DIR, "pronunciation.mp3")
    has_pron  = False
    if word_data["audio_url"]:
        has_pron = download_audio(word_data["audio_url"], pron_path)
        print(f"  pron audio : {'ok' if has_pron else 'unavailable'}")

    # 3 — TTS narration
    narration_path = os.path.join(TEMP_DIR, "narration.mp3")
    generate_narration(word_data, narration_path)
    print("  narration  : generated")

    # 4 — build video
    output_path = os.path.join(
        OUTPUT_DIR,
        f"{word}_{date.today().isoformat()}.mp4",
    )
    create_video(
        word_data,
        pron_audio      = pron_path if has_pron else "",
        narration_audio = narration_path,
        output_path     = output_path,
    )
    print(f"  video      : {output_path}")

    # 5 — upload (Short + regular video)
    ids = upload_both(output_path, word_data)
    print(f"  short      : https://youtube.com/shorts/{ids['short_id']}")
    print(f"  video      : https://youtube.com/watch?v={ids['video_id']}")

    # 6 — cleanup
    shutil.rmtree(TEMP_DIR, ignore_errors=True)


if __name__ == "__main__":
    run()
