"""
test_extended.py — Preview the extended ~60s Short format locally.

Usage:
    python test_extended.py              # uses "ephemeral"
    python test_extended.py serendipity  # any word you want

Output: output/extended_preview.mp4
Does NOT touch any production files or upload to YouTube.
"""
import os
import sys
import textwrap
import subprocess
from io import BytesIO

import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from word_fetcher import download_audio
from tts import generate_speech
from config import (
    TEMP_DIR, OUTPUT_DIR, WIDTH, HEIGHT, FPS,
    FONT_PATHS, BG_TOP, BG_BOTTOM, BRAND_COLOR,
    YT_CHANNEL_NAME,
)

TEST_WORD   = sys.argv[1] if len(sys.argv) > 1 else "ephemeral"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "extended_preview.mp4")
PREFIX      = "ext"

PADDING     = 0.4   # seconds of visual hold after each audio clip ends

# ── colors ─────────────────────────────────────────────────────────────────
WHITE   = (255, 255, 255)
ORANGE  = (255, 140, 50)
GOLD    = (255, 200, 80)
CREAM   = (220, 220, 220)
TAUPE   = (180, 160, 140)
DIVIDER = (55,  55,  75)


# ── helpers ────────────────────────────────────────────────────────────────

def _font(style: str, size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS.get(style, []):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _bg(img_src=None, blur: bool = True) -> Image.Image:
    w, h = WIDTH, HEIGHT
    if img_src:
        img = img_src.resize((w, h), Image.LANCZOS)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(radius=22))
            overlay = Image.new("RGB", (w, h), (5, 5, 18))
            return Image.blend(img, overlay, alpha=0.62)
        else:
            overlay = Image.new("RGB", (w, h), (0, 0, 0))
            return Image.blend(img, overlay, alpha=0.30)
    img  = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


def _centered(draw, text, font, color, y) -> int:
    bbox = font.getbbox(text)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((WIDTH - tw) // 2, y), text, font=font, fill=color)
    return y + th


def _wrapped(draw, text, font, color, y, padding=80) -> int:
    max_w = WIDTH - padding * 2
    cpl   = max(1, int(max_w / max(1, font.getlength("x"))))
    for line in textwrap.wrap(text, width=cpl):
        bbox = font.getbbox(line)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((WIDTH - tw) // 2, y), line, font=font, fill=color)
        y += th + 12
    return y


def _brand(draw):
    f    = _font("regular", 34)
    bbox = f.getbbox(YT_CHANNEL_NAME)
    draw.text(
        ((WIDTH - (bbox[2] - bbox[0])) // 2, HEIGHT - 110),
        YT_CHANNEL_NAME, font=f, fill=BRAND_COLOR,
    )


def _divider(draw, y) -> int:
    draw.line([(WIDTH // 4, y + 8), (3 * WIDTH // 4, y + 8)], fill=DIVIDER, width=2)
    return y + 28


def get_audio_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


# ── image fetcher ──────────────────────────────────────────────────────────

def _build_prompt(wd: dict, angle: str = "concept") -> str:
    word = wd["word"]
    defn = wd.get("definition", "")
    syns = wd.get("synonyms", [])
    pos  = wd.get("part_of_speech", "")

    # Pull key words from definition
    stop = {"a","an","the","of","in","to","is","are","that","which","or","and","for","with"}
    defn_keywords = [w.strip(".,;") for w in defn.split()[:12] if w.lower() not in stop]

    if angle == "concept":
        prompt = f"{word}, {' '.join(defn_keywords[:6])}, conceptual photography, cinematic, dramatic lighting, 4k"
    elif angle == "emotion":
        syn_str = ", ".join(syns[:3]) if syns else word
        prompt = f"{syn_str}, emotional atmosphere, moody, cinematic portrait, dramatic, 4k"
    elif angle == "scene":
        prompt = f"a scene showing {' '.join(defn_keywords[:8])}, storytelling photography, vivid, 4k"
    elif angle == "memory":
        prompt = f"{word} meaning {' '.join(defn_keywords[:5])}, symbolic, artistic, clear sharp photo, 4k"
    else:
        prompt = f"{word}, {defn[:80]}, photorealistic, 4k"

    return prompt


def _pollinations_image(prompt: str, seed: int = 42) -> Image.Image | None:
    """Fetch one AI-generated image from Pollinations.ai."""
    for attempt in range(3):
        try:
            url = (
                "https://image.pollinations.ai/prompt/"
                + requests.utils.quote(prompt)
                + f"?width=1080&height=1920&nologo=true&seed={seed}"
            )
            resp = requests.get(url, timeout=120)
            if resp.status_code == 200:
                return Image.open(BytesIO(resp.content)).convert("RGB")
        except Exception as e:
            print(f"    attempt {attempt+1} failed: {e}")
    return None


def generate_word_images(wd: dict) -> list:
    """Generate 5 AI images via Pollinations.ai — one per image-scene."""
    angles = ["concept", "emotion", "scene", "emotion", "memory"]
    images = []
    for i, angle in enumerate(angles):
        prompt = _build_prompt(wd, angle)
        print(f"    [{i+1}/5] {prompt[:70]}...")
        img = _pollinations_image(prompt, seed=i * 17)
        images.append(img)
    return images


def fetch_word_images(word: str, count: int = 5) -> list:
    """Pexels fallback (used only if PEXELS_API_KEY is set)."""
    api_key = os.environ.get("PEXELS_API_KEY", "")
    if not api_key:
        return []
    try:
        resp = requests.get(
            "https://api.pexels.com/v1/search",
            headers={"Authorization": api_key},
            params={"query": word, "per_page": count, "orientation": "portrait"},
            timeout=10,
        )
        if resp.status_code != 200:
            return []
        photos = resp.json().get("photos", [])
        images = []
        for photo in photos:
            url = (photo.get("src", {}).get("large2x")
                   or photo.get("src", {}).get("large")
                   or photo.get("src", {}).get("medium"))
            if not url:
                continue
            img_resp = requests.get(url, timeout=15)
            if img_resp.status_code == 200:
                images.append(Image.open(BytesIO(img_resp.content)).convert("RGB"))
        return images
    except Exception as e:
        print(f"  [pexels] error: {e}")
        return []


def _img(images: list, index: int):
    return images[index] if index < len(images) else (images[-1] if images else None)


# ── scene frame builders ───────────────────────────────────────────────────

def frame_word(wd: dict) -> Image.Image:
    img  = _bg()
    draw = ImageDraw.Draw(img)
    _brand(draw)

    f_hook  = _font("regular", 52)
    f_word  = _font("bold",    130)
    f_hook2 = _font("regular", 52)

    # measure heights to vertically centre the group
    h_top  = f_hook.getbbox("Do you know what")[3]
    h_word = f_word.getbbox(wd["word"].upper())[3]
    h_bot  = f_hook2.getbbox("means?")[3]
    gap    = 24
    total  = h_top + gap + h_word + gap + h_bot
    y      = (HEIGHT - total) // 2

    y = _centered(draw, "Do you know what", f_hook, CREAM,  y) + gap
    y = _centered(draw, wd["word"].upper(), f_word, WHITE,  y) + gap
    _centered(draw,     "means?",           f_hook2, CREAM, y)
    return img


def frame_phonetic(wd: dict) -> Image.Image:
    img  = _bg()
    draw = ImageDraw.Draw(img)
    _brand(draw)
    y = HEIGHT // 2 - 130
    y = _centered(draw, wd["word"].upper(), _font("bold", 110), WHITE, y) + 28
    if wd.get("phonetic"):
        _centered(draw, wd["phonetic"], _font("regular", 56), ORANGE, y)
    return img


def frame_definition(wd: dict, bg_image=None) -> Image.Image:
    img  = _bg(bg_image, blur=True)
    draw = ImageDraw.Draw(img)
    _brand(draw)
    y = int(HEIGHT * 0.13)
    y = _centered(draw, wd["word"].upper(), _font("bold", 96), WHITE, y) + 28
    if wd.get("phonetic"):
        y = _centered(draw, wd["phonetic"], _font("regular", 56), ORANGE, y) + 22
    if wd.get("part_of_speech"):
        y = _centered(draw, wd["part_of_speech"], _font("regular", 40), GOLD, y) + 20
    y = _divider(draw, y)
    if wd.get("definition"):
        _wrapped(draw, wd["definition"], _font("regular", 48), CREAM, y)
    return img


def frame_example(wd: dict, example: str, label: str, bg_image=None) -> Image.Image:
    img  = _bg(bg_image, blur=True)
    draw = ImageDraw.Draw(img)
    _brand(draw)
    y = int(HEIGHT * 0.12)
    y = _centered(draw, wd["word"].upper(), _font("bold", 80), WHITE, y) + 32
    y = _centered(draw, label + ":", _font("regular", 44), GOLD, y) + 12
    y = _divider(draw, y) + 20
    _wrapped(draw, f'"{example}"', _font("italic", 46), TAUPE, y)
    return img


def frame_synonyms(wd: dict, synonyms: list, bg_image=None) -> Image.Image:
    img  = _bg(bg_image, blur=True)
    draw = ImageDraw.Draw(img)
    _brand(draw)
    y = int(HEIGHT * 0.12)
    y = _centered(draw, wd["word"].upper(), _font("bold", 80), WHITE, y) + 32
    y = _centered(draw, "Synonyms", _font("regular", 44), GOLD, y) + 12
    y = _divider(draw, y) + 20
    for syn in synonyms[:5]:
        y = _centered(draw, syn, _font("regular", 52), ORANGE, y) + 18
    return img


def frame_tip(wd: dict, tip: str, bg_image=None) -> Image.Image:
    img  = _bg(bg_image, blur=False)
    draw = ImageDraw.Draw(img)
    _brand(draw)
    y = int(HEIGHT * 0.12)
    y = _centered(draw, wd["word"].upper(), _font("bold", 80), WHITE, y) + 32
    y = _centered(draw, "Memory Tip", _font("regular", 44), GOLD, y) + 12
    y = _divider(draw, y) + 20
    _wrapped(draw, tip, _font("italic", 46), CREAM, y)
    return img


# ── data fetcher ───────────────────────────────────────────────────────────

def fetch_extended(word: str) -> dict | None:
    try:
        resp = requests.get(
            f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}", timeout=10
        )
        if resp.status_code != 200:
            return None
        data = resp.json()[0]
    except Exception as e:
        print(f"  [fetch] error: {e}")
        return None

    phonetic = data.get("phonetic", "")
    if not phonetic:
        for p in data.get("phonetics", []):
            if p.get("text"):
                phonetic = p["text"]
                break

    audio_url = None
    for p in data.get("phonetics", []):
        if p.get("audio"):
            audio_url = p["audio"]
            if audio_url.startswith("//"):
                audio_url = "https:" + audio_url
            break

    part_of_speech = definition = ""
    all_examples = []
    synonyms     = []

    for meaning in data.get("meanings", []):
        pos  = meaning.get("partOfSpeech", "")
        defs = meaning.get("definitions", [])
        for d in defs:
            defn = d.get("definition", "")
            ex   = d.get("example", "")
            if defn and not definition:
                definition     = defn
                part_of_speech = pos
            if ex:
                all_examples.append(ex)
            synonyms.extend(d.get("synonyms", []))
        synonyms.extend(meaning.get("synonyms", []))

    if not definition:
        return None

    seen, unique_syns = set(), []
    for s in synonyms:
        if s.lower() not in seen:
            seen.add(s.lower())
            unique_syns.append(s)

    word = data["word"].lower()

    # If API gave no examples, try fetching a different entry (some words have multiple)
    if not all_examples:
        try:
            r2 = requests.get(
                f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}", timeout=10
            )
            if r2.status_code == 200:
                for entry in r2.json():
                    for meaning in entry.get("meanings", []):
                        for d in meaning.get("definitions", []):
                            ex = d.get("example", "")
                            if ex:
                                all_examples.append(ex)
        except Exception:
            pass

    ex1  = all_examples[0] if len(all_examples) > 0 else _fallback_example(word, part_of_speech, definition)
    ex2  = all_examples[1] if len(all_examples) > 1 else ""

    return {
        "word":           word,
        "phonetic":       phonetic,
        "audio_url":      audio_url,
        "part_of_speech": part_of_speech,
        "definition":     definition,
        "example":        ex1,
        "example2":       ex2,
        "synonyms":       unique_syns[:5],
    }


def _fallback_example(word: str, pos: str, definition: str) -> str:
    if pos == "adjective":
        return f"The {word} nature of the experience left everyone deeply moved."
    elif pos == "verb":
        return f"She decided to {word} it slowly, paying close attention to every detail."
    elif pos == "noun":
        return f"She picked up the {word} and examined it carefully before putting it down."
    elif pos == "adverb":
        return f"He spoke {word}, making sure every word landed with full effect."
    return f"People often overlook '{word}', yet it plays a vital role in everyday life."


def _make_tip(wd: dict) -> str:
    word      = wd["word"]
    pos       = wd.get("part_of_speech", "")
    short_def = " ".join(wd.get("definition", "").split()[:8])
    if pos == "adjective":
        return f"If something is {word}, it means it's {short_def}..."
    elif pos == "verb":
        return f"To {word} means to {short_def}..."
    elif pos == "noun":
        return f"A {word} is {short_def}..."
    return f"Remember: {word.upper()} = {short_def}..."


# ── per-scene audio builder ────────────────────────────────────────────────

def build_scene_specs(wd: dict, pron_path: str, has_pron: bool, images: list) -> list:
    """
    Returns list of dicts: {frame, audio_path, tts_text}
    audio_path is pre-filled only for the pron scene; others get tts_text generated.
    """
    word = wd["word"]
    pos  = wd.get("part_of_speech", "")
    defn = wd["definition"]
    ex1  = wd.get("example", "")
    ex2  = wd.get("example2", "")
    syns = wd.get("synonyms", [])
    tip  = _make_tip(wd)

    specs = []
    img_slot = 0

    # Scene 1 — hook question
    specs.append({
        "frame": frame_word(wd),
        "tts":   f"Do you know what {word} means?",
    })

    # Scene 2 — phonetic: use pronunciation audio from API if available
    if has_pron:
        specs.append({
            "frame":      frame_phonetic(wd),
            "audio_path": pron_path,   # measured, not generated
        })
    else:
        specs.append({
            "frame": frame_phonetic(wd),
            "tts":   f"{word}.",
        })

    # Scene 3 — definition
    def_text = (f"{pos}.  " if pos else "") + defn + "."
    specs.append({
        "frame": frame_definition(wd, _img(images, img_slot)),
        "tts":   def_text,
    })
    img_slot += 1

    # Scene 4 — example 1
    if ex1:
        specs.append({
            "frame": frame_example(wd, ex1, "Example", _img(images, img_slot)),
            "tts":   f"For example.  {ex1}.",
        })
        img_slot += 1

    # Scene 5 — example 2
    if ex2:
        specs.append({
            "frame": frame_example(wd, ex2, "Another Example", _img(images, img_slot)),
            "tts":   f"Another example.  {ex2}.",
        })
        img_slot += 1

    # Scene 6 — synonyms
    if syns:
        specs.append({
            "frame": frame_synonyms(wd, syns, _img(images, img_slot)),
            "tts":   f"Synonyms for {word}:  {',  '.join(syns[:4])}.",
        })
        img_slot += 1

    # Scene 7 — memory tip (clear image)
    specs.append({
        "frame": frame_tip(wd, tip, _img(images, img_slot)),
        "tts":   f"Memory tip.  {tip}",
    })

    # Scene 8 — recap
    specs.append({
        "frame": frame_phonetic(wd),
        "tts":   f"{word}.",
    })

    return specs


# ── audio concat ───────────────────────────────────────────────────────────

def _concat_audio(files: list, out: str) -> None:
    existing = [f for f in files if f and os.path.exists(f)]
    if not existing:
        return
    if len(existing) == 1:
        subprocess.run(["ffmpeg", "-y", "-i", existing[0],
                        "-ar", "44100", "-ac", "1", out],
                       check=True, capture_output=True)
        return
    inputs = []
    for f in existing:
        inputs += ["-i", f]
    n  = len(existing)
    # aformat normalises each stream to same rate/layout before concat
    aformat = "".join(
        f"[{i}:a]aformat=sample_rates=44100:channel_layouts=mono[a{i}];"
        for i in range(n)
    )
    concat_in = "".join(f"[a{i}]" for i in range(n))
    fc = aformat + concat_in + f"concat=n={n}:v=0:a=1[out]"
    subprocess.run(["ffmpeg", "-y"] + inputs +
                   ["-filter_complex", fc, "-map", "[out]", out],
                   check=True, capture_output=True)


# ── render ─────────────────────────────────────────────────────────────────

def _render(scenes: list, audio: str, output: str) -> None:
    frame_paths = []
    for i, (img, _) in enumerate(scenes):
        path = os.path.join(TEMP_DIR, f"{PREFIX}_scene_{i}.png")
        img.save(path)
        frame_paths.append(path)

    concat = os.path.join(TEMP_DIR, f"{PREFIX}_concat.txt")
    with open(concat, "w") as f:
        for path, (_, dur) in zip(frame_paths, scenes):
            f.write(f"file '{path}'\n")
            f.write(f"duration {dur}\n")
        f.write(f"file '{frame_paths[-1]}'\n")

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", concat,
        "-i", audio,
        "-vf", f"scale={WIDTH}:{HEIGHT},fps={FPS}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        output,
    ], check=True, capture_output=True)

    for path in frame_paths:
        os.remove(path)
    os.remove(concat)


# ── main ───────────────────────────────────────────────────────────────────

def main():
    os.makedirs(TEMP_DIR,   exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print(f"\nWord: {TEST_WORD}")
    print("Fetching data...")
    wd = fetch_extended(TEST_WORD)
    if not wd:
        print("ERROR: no dictionary data found for that word.")
        sys.exit(1)

    print(f"  phonetic   : {wd['phonetic']}")
    print(f"  pos        : {wd['part_of_speech']}")
    print(f"  definition : {wd['definition'][:80]}...")
    print(f"  example 1  : {wd.get('example', '')[:70] or '(none)'}")
    print(f"  example 2  : {wd.get('example2', '')[:70] or '(none)'}")
    print(f"  synonyms   : {wd.get('synonyms', [])}")

    # pronunciation audio
    pron_path = os.path.join(TEMP_DIR, f"{PREFIX}_pron.mp3")
    has_pron  = False
    if wd.get("audio_url"):
        has_pron = download_audio(wd["audio_url"], pron_path)
    print(f"  pron audio : {'ok' if has_pron else 'none'}")

    # background images — Pollinations.ai (AI-generated, always relevant)
    # falls back to Pexels if Pollinations fails
    print("  generating 5 AI images via Pollinations.ai (takes 2-5 min, please wait)...")
    images = generate_word_images(wd)
    if not any(images):
        print("  Pollinations failed, falling back to Pexels...")
        images = fetch_word_images(TEST_WORD, count=5)
    ok = sum(1 for img in images if img is not None)
    print(f"  images     : {ok}/5 generated")

    # build scene specs (frames + tts text per scene)
    specs = build_scene_specs(wd, pron_path, has_pron, images)

    # generate per-scene TTS and measure durations
    print(f"  generating audio for {len(specs)} scenes...")
    scene_audio_paths = []
    for i, spec in enumerate(specs):
        if "audio_path" in spec:
            # pre-supplied audio (e.g. pronunciation from API)
            scene_audio_paths.append(spec["audio_path"])
        else:
            path = os.path.join(TEMP_DIR, f"{PREFIX}_audio_{i}.mp3")
            generate_speech(spec["tts"], path, rate="-15%")
            scene_audio_paths.append(path)

    # measure each clip duration → set scene duration = audio duration + padding
    scenes = []
    for spec, audio_path in zip(specs, scene_audio_paths):
        dur = get_audio_duration(audio_path) + PADDING
        scenes.append((spec["frame"], dur))

    # concatenate all scene audio into one track
    combined = os.path.join(TEMP_DIR, f"{PREFIX}_combined.mp3")
    _concat_audio(scene_audio_paths, combined)

    total = sum(d for _, d in scenes)
    print(f"\n  scenes     : {len(scenes)}")
    print(f"  duration   : ~{total:.0f}s")
    print("\nRendering video...")

    _render(scenes, combined, OUTPUT_FILE)

    # cleanup
    for path in scene_audio_paths:
        if path != pron_path and os.path.exists(path):
            os.remove(path)
    for f in [pron_path, combined]:
        if os.path.exists(f):
            os.remove(f)

    print(f"\nDone! Preview saved to:\n  {OUTPUT_FILE}\n")
    print("Watch it, then let me know if you want to push this to production.\n")


if __name__ == "__main__":
    main()
