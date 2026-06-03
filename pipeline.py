"""Main pipeline — fetches today's word, builds video, uploads it."""
import os
import sys
import random
from datetime import date, datetime, timedelta, timezone

from word_fetcher import fetch_word_data, download_audio
from video_builder import create_short, create_long_video
from image_fetcher import fetch_word_images
from llm import enrich_word_data
from uploader import upload_both
from config import TEMP_DIR, OUTPUT_DIR

VIDEOS_PER_DAY      = 4
DEDUPE_WINDOW_DAYS  = 365   # words can repeat after this — perpetual channel via spaced repetition

UPLOAD_LOG = "uploads.md"
UPLOAD_LOG_HEADER = (
    "# Upload History\n\n"
    "Every published Short, in chronological order. Appended automatically\n"
    "by the pipeline after each successful upload.\n\n"
    "| Date | Slot | Word | Phonetic | POS | Definition | Short | Video |\n"
    "|------|------|------|----------|-----|------------|-------|-------|\n"
)


def _log_upload(word_data: dict, short_id: str, video_id: str, slot: int) -> None:
    """Append a row to uploads.md so we have a permanent history of what
    was published when. The GitHub Actions workflow commits this file
    back to the repo after the pipeline succeeds."""
    path = os.path.join(os.path.dirname(__file__), UPLOAD_LOG)
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(UPLOAD_LOG_HEADER)
    today    = date.today().isoformat()
    word     = word_data.get("word", "")
    phonetic = word_data.get("phonetic", "") or "—"
    pos      = word_data.get("part_of_speech", "") or "—"
    defn     = (word_data.get("definition", "") or "")
    # Markdown table cells can't contain raw pipes — escape them
    defn     = defn.replace("|", "\\|")
    short_url = f"https://youtube.com/shorts/{short_id}"
    video_url = f"https://youtube.com/watch?v={video_id}"
    row = (f"| {today} | {slot} | {word} | {phonetic} | {pos} | "
           f"{defn} | [short]({short_url}) | [video]({video_url}) |\n")
    with open(path, "a", encoding="utf-8") as f:
        f.write(row)
    print(f"  history → {UPLOAD_LOG}")


def _already_uploaded() -> set:
    """Return the set of words uploaded within the last DEDUPE_WINDOW_DAYS days.

    Older entries are intentionally ignored so words cycle back roughly yearly
    — this turns the channel into a perpetual loop, and the gap doubles as
    spaced repetition for learners. Within the window we still hard-block
    duplicates (covers manual reruns, schedule collisions, etc.)."""
    path = os.path.join(os.path.dirname(__file__), UPLOAD_LOG)
    if not os.path.exists(path):
        return set()
    cutoff = date.today() - timedelta(days=DEDUPE_WINDOW_DAYS)
    used = set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            # Markdown table row: "| 2026-04-29 | 2 | abate | ... |"
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 5:
                continue
            date_cell = parts[1]
            word_cell = parts[3]
            if not (len(date_cell) >= 4 and date_cell[:4].isdigit()):
                continue   # skip header / separator rows
            try:
                upload_date = date.fromisoformat(date_cell)
            except ValueError:
                continue
            if upload_date < cutoff:
                continue   # outside the window — eligible to repeat
            if word_cell:
                used.add(word_cell.lower())
    return used


def _get_word(slot: int) -> str:
    """Pick a unique word for today's slot.

    The base position is deterministic from date + slot, but we then
    walk forward in the shuffled list past any word that's already
    appeared in uploads.md. That guarantees no repeat even when a
    manual run collides with the cron, or when VIDEOS_PER_DAY shifts
    the position formula mid-cycle.
    """
    with open("words.txt") as f:
        words = [
            w.strip().lower()
            for w in f
            if w.strip() and not w.startswith("#")
        ]
    used = _already_uploaded()

    days        = (date.today() - date(2024, 1, 1)).days
    global_slot = days * VIDEOS_PER_DAY + slot
    cycle       = global_slot // len(words)
    position    = global_slot % len(words)

    # Walk through the shuffled list, advancing across cycle boundaries
    # if needed, until we find a word that hasn't been uploaded yet.
    for offset in range(len(words) * 4):
        c = cycle + (position + offset) // len(words)
        i = (position + offset) % len(words)
        rng = random.Random(c)
        shuffled = words[:]
        rng.shuffle(shuffled)
        candidate = shuffled[i]
        if candidate not in used:
            return candidate

    # Astronomically unlikely — would mean every word was already used
    # across 4 full cycles. Fall back to the deterministic pick.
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

    # 3 — pronunciation audio
    pron_path = os.path.join(TEMP_DIR, f"pron_{slot}.mp3")
    has_pron  = False
    if word_data["audio_url"]:
        has_pron = download_audio(word_data["audio_url"], pron_path)
    pron_arg = pron_path if has_pron else ""

    # 4 — background images (Pexels, definition-keyword search)
    word_images = fetch_word_images(word_data, count=5)
    print(f"  images     : {len(word_images)} fetched")

    today = date.today().isoformat()

    # 5 — build Short (vertical 9:16, hook → definition → synonyms → tip)
    short_path = os.path.join(OUTPUT_DIR, f"{word}_{today}_s{slot}_short.mp4")
    create_short(word_data, pron_arg, short_path, word_images=word_images)

    # 6 — build Long video (horizontal 16:9, intro → phonetic → definition → example → tip)
    long_path = os.path.join(OUTPUT_DIR, f"{word}_{today}_s{slot}_long.mp4")
    create_long_video(word_data, pron_arg, long_path, word_images=word_images)

    # 7 — upload both; add long video to playlist if configured
    playlist_id = os.environ.get("YOUTUBE_PLAYLIST_ID", "")
    ids = upload_both(short_path, long_path, word_data, playlist_id=playlist_id)
    short_id = ids["short_id"]
    video_id = ids["video_id"]
    print(f"  short  → https://youtube.com/shorts/{short_id}")
    print(f"  video  → https://youtube.com/watch?v={video_id}")

    # 8 — append to upload history (committed back by the workflow)
    _log_upload(word_data, short_id, video_id, slot)

    # cleanup
    if os.path.exists(pron_path):
        os.remove(pron_path)


def _slot_from_hour() -> int:
    """Map current UTC hour to a slot (0-3) matching the cron schedule.

    Cron fires at 08:00, 14:00, 19:00, 23:00 UTC. Each branch covers the
    window up to (but not including) the next cron, so a workflow that
    runs slightly late still picks the right slot it was meant for.
    """
    hour = datetime.now(timezone.utc).hour
    if hour < 12:   return 0   # 8 AM UTC run
    elif hour < 17: return 1   # 2 PM UTC run
    elif hour < 22: return 2   # 7 PM UTC run
    else:           return 3   # 11 PM UTC run


if __name__ == "__main__":
    slot = int(sys.argv[1]) if len(sys.argv) > 1 else _slot_from_hour()
    run(slot)
