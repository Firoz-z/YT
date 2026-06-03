import glob
import os
import random
import subprocess
import textwrap
import time
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from config import *
from tts import generate_speech

AUDIO_PADDING = 0.15   # seconds of visual hold after each audio clip

# Background music — drop .mp3/.m4a/.wav files into music/ to enable
MUSIC_DIR        = os.path.join(BASE_DIR, "music")
MUSIC_VOLUME_DB  = -18     # background level relative to speech (dB)
MUSIC_FADE_SEC   = 1.5     # fade in/out duration


# ---------- font loading ----------

def _load_font(style: str, size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS.get(style, []):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


# ---------- background ----------

def _make_bg(w: int, h: int, bg_image: Image.Image | None = None) -> Image.Image:
    if bg_image is not None:
        img = bg_image.resize((w, h), Image.LANCZOS)
        img = img.filter(ImageFilter.GaussianBlur(radius=22))
        overlay = Image.new("RGB", (w, h), (5, 5, 18))
        img = Image.blend(img, overlay, alpha=0.62)
        return img
    img  = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


def _make_bg_clear(w: int, h: int, bg_image: Image.Image | None = None) -> Image.Image:
    """Non-blurred background for memory tip scene."""
    if bg_image is not None:
        img = bg_image.resize((w, h), Image.LANCZOS)
        overlay = Image.new("RGB", (w, h), (0, 0, 0))
        return Image.blend(img, overlay, alpha=0.30)
    return _make_bg(w, h)


# ---------- text helpers ----------

def _draw_centered(draw, text, font, color, y, w):
    bbox = font.getbbox(text)
    tw   = bbox[2] - bbox[0]
    th   = bbox[3] - bbox[1]
    draw.text(((w - tw) // 2, y), text, font=font, fill=color)
    return y + th


def _draw_wrapped(draw, text, font, color, y, w, padding=80):
    max_w = w - padding * 2
    avg_w = max(1, font.getlength("x"))
    cpl   = max(1, int(max_w / avg_w))
    lines = textwrap.wrap(text, width=cpl)
    for line in lines:
        bbox = font.getbbox(line)
        tw   = bbox[2] - bbox[0]
        th   = bbox[3] - bbox[1]
        draw.text(((w - tw) // 2, y), line, font=font, fill=color)
        y += th + 12
    return y


def _draw_brand(draw, w, h):
    scale   = w / 1080
    f_brand = _load_font("regular", int(34 * scale))
    brand_y = h - int(110 * (h / 1920))
    bbox    = f_brand.getbbox(YT_CHANNEL_NAME)
    draw.text(((w - (bbox[2] - bbox[0])) // 2, brand_y),
              YT_CHANNEL_NAME, font=f_brand, fill=BRAND_COLOR)


# ---------- frame builders ----------

def _make_frame(word_data: dict, w: int, h: int,
                show_phonetic=False, show_definition=False,
                show_example=False,
                bg_image: Image.Image | None = None) -> Image.Image:

    img  = _make_bg(w, h, bg_image if show_definition else None)
    draw = ImageDraw.Draw(img)
    _draw_brand(draw, w, h)

    scale   = w / 1080
    f_word  = _load_font("bold",    int((120 if not show_definition else 96) * scale))
    f_phone = _load_font("regular", int(56 * scale))
    f_pos   = _load_font("regular", int(40 * scale))
    f_def   = _load_font("regular", int(48 * scale))
    f_ex    = _load_font("italic",  int(44 * scale))

    word     = word_data["word"].upper()
    phonetic = word_data.get("phonetic", "")
    pos      = word_data.get("part_of_speech", "")
    defn     = word_data.get("definition", "")
    example  = word_data.get("example", "")

    if show_definition:
        y = int(h * 0.13)
    elif show_phonetic:
        y = h // 2 - int(130 * scale)
    else:
        y = h // 2 - int(80 * scale)

    y = _draw_centered(draw, word, f_word, WORD_COLOR, y, w) + int(28 * scale)

    if show_phonetic and phonetic:
        y = _draw_centered(draw, phonetic, f_phone, PHONETIC_COLOR, y, w) + int(22 * scale)

    if show_definition:
        if pos:
            y = _draw_centered(draw, pos, f_pos, POS_COLOR, y, w) + int(20 * scale)
        lx1, lx2 = w // 4, 3 * w // 4
        draw.line([(lx1, y + 8), (lx2, y + 8)], fill=(55, 55, 75), width=2)
        y += int(36 * scale)
        if defn:
            y = _draw_wrapped(draw, defn, f_def, DEFINITION_COLOR, y, w) + int(18 * scale)

    if show_example and example:
        _draw_wrapped(draw, f'"{example}"', f_ex, EXAMPLE_COLOR, y, w)

    return img


def _make_hook_frame(word_data: dict, w: int, h: int) -> Image.Image:
    scale  = w / 1080
    img    = _make_bg(w, h)
    draw   = ImageDraw.Draw(img)
    _draw_brand(draw, w, h)

    f_hook = _load_font("regular", int(52 * scale))
    f_word = _load_font("bold",    int(130 * scale))
    word   = word_data["word"].upper()

    h_top  = f_hook.getbbox("Do you know what")[3]
    h_mid  = f_word.getbbox(word)[3]
    h_bot  = f_hook.getbbox("means?")[3]
    gap    = int(24 * scale)
    total  = h_top + gap + h_mid + gap + h_bot
    y      = (h - total) // 2

    y = _draw_centered(draw, "Do you know what", f_hook, DEFINITION_COLOR, y, w) + gap
    y = _draw_centered(draw, word,                f_word, WORD_COLOR,       y, w) + gap
    _draw_centered(draw,     "means?",            f_hook, DEFINITION_COLOR, y, w)


def _make_long_intro_frame(word_data: dict, w: int, h: int) -> Image.Image:
    """'Let's learn the word:' / WORD intro for 16:9 long video."""
    scale  = w / 1080
    img    = _make_bg(w, h)
    draw   = ImageDraw.Draw(img)
    _draw_brand(draw, w, h)

    f_sub  = _load_font("regular", int(52 * scale))
    f_word = _load_font("bold",    int(130 * scale))
    word   = word_data["word"].upper()

    h_sub  = f_sub.getbbox("Let's learn the word:")[3]
    h_mid  = f_word.getbbox(word)[3]
    gap    = int(28 * scale)
    total  = h_sub + gap + h_mid
    y      = (h - total) // 2

    y = _draw_centered(draw, "Let's learn the word:", f_sub,  DEFINITION_COLOR, y, w) + gap
    _draw_centered(draw,     word,                    f_word, WORD_COLOR,       y, w)
    return img
    return img


def _make_example_frame(word_data: dict, w: int, h: int,
                         bg_image: Image.Image | None = None) -> Image.Image:
    scale  = w / 1080
    img    = _make_bg(w, h, bg_image)
    draw   = ImageDraw.Draw(img)
    _draw_brand(draw, w, h)

    f_word  = _load_font("bold",    int(80 * scale))
    f_label = _load_font("regular", int(44 * scale))
    f_ex    = _load_font("italic",  int(46 * scale))

    y = int(h * 0.12)
    y = _draw_centered(draw, word_data["word"].upper(), f_word, WORD_COLOR, y, w) + int(32 * scale)
    y = _draw_centered(draw, "Example", f_label, POS_COLOR, y, w) + int(12 * scale)
    draw.line([(w // 4, y + 8), (3 * w // 4, y + 8)], fill=(55, 55, 75), width=2)
    y += int(28 * scale) + int(20 * scale)
    example = word_data.get("example", "")
    if example:
        _draw_wrapped(draw, f'"{example}"', f_ex, DEFINITION_COLOR, y, w)
    return img


def _make_synonyms_frame(word_data: dict, w: int, h: int,
                          bg_image: Image.Image | None = None) -> Image.Image:
    scale  = w / 1080
    img    = _make_bg(w, h, bg_image)
    draw   = ImageDraw.Draw(img)
    _draw_brand(draw, w, h)

    f_word  = _load_font("bold",    int(80 * scale))
    f_label = _load_font("regular", int(44 * scale))
    f_syn   = _load_font("regular", int(52 * scale))

    y = int(h * 0.12)
    y = _draw_centered(draw, word_data["word"].upper(), f_word, WORD_COLOR, y, w) + int(32 * scale)
    y = _draw_centered(draw, "Synonyms", f_label, POS_COLOR, y, w) + int(12 * scale)
    draw.line([(w // 4, y + 8), (3 * w // 4, y + 8)], fill=(55, 55, 75), width=2)
    y += int(28 * scale) + int(20 * scale)

    for syn in word_data.get("synonyms", [])[:4]:
        y = _draw_centered(draw, syn, f_syn, PHONETIC_COLOR, y, w) + int(18 * scale)
    return img


def _make_tip_text(word_data: dict) -> str:
    word      = word_data["word"]
    pos       = word_data.get("part_of_speech", "")
    short_def = " ".join(word_data.get("definition", "").split()[:8])
    if pos == "adjective":
        return f"If something is {word}, it means it's {short_def}..."
    elif pos == "verb":
        return f"To {word} means to {short_def}..."
    elif pos == "noun":
        return f"A {word} is {short_def}..."
    return f"Remember: {word.upper()} = {short_def}..."


def _make_tip_frame(word_data: dict, tip: str, w: int, h: int,
                     bg_image: Image.Image | None = None) -> Image.Image:
    scale  = w / 1080
    img    = _make_bg_clear(w, h, bg_image)
    draw   = ImageDraw.Draw(img)
    _draw_brand(draw, w, h)

    f_word  = _load_font("bold",    int(80 * scale))
    f_label = _load_font("regular", int(44 * scale))
    f_tip   = _load_font("italic",  int(46 * scale))

    y = int(h * 0.12)
    y = _draw_centered(draw, word_data["word"].upper(), f_word, WORD_COLOR, y, w) + int(32 * scale)
    y = _draw_centered(draw, "Memory Tip", f_label, POS_COLOR, y, w) + int(12 * scale)
    draw.line([(w // 4, y + 8), (3 * w // 4, y + 8)], fill=(55, 55, 75), width=2)
    y += int(28 * scale) + int(20 * scale)
    _draw_wrapped(draw, tip, f_tip, DEFINITION_COLOR, y, w)
    return img


# ---------- audio ----------

def get_audio_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "csv=p=0", path],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


def _tts_with_retry(text: str, path: str, rate: str = "-15%", retries: int = 4) -> None:
    for attempt in range(retries):
        try:
            generate_speech(text, path, rate=rate)
            return
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(3 * (attempt + 1))


def _concat_audio(files: list, out: str) -> None:
    """Concat audio, normalising all streams to 44100 Hz mono first."""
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
    aformat = "".join(
        f"[{i}:a]aformat=sample_rates=44100:channel_layouts=mono[a{i}];"
        for i in range(n)
    )
    concat_in = "".join(f"[a{i}]" for i in range(n))
    fc = aformat + concat_in + f"concat=n={n}:v=0:a=1[out]"
    subprocess.run(["ffmpeg", "-y"] + inputs +
                   ["-filter_complex", fc, "-map", "[out]", out],
                   check=True, capture_output=True)


def _render_one_scene(img: Image.Image, audio: str, duration: float,
                      out: str, w: int, h: int) -> None:
    """Encode one static frame + its audio into a self-contained MP4 clip."""
    png = out + ".png"
    img.save(png)
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", png,
        "-i", audio,
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "1",
        "-vf", f"scale={w}:{h},fps={FPS}",
        "-t", str(duration),
        out,
    ], check=True, capture_output=True)
    os.remove(png)


def _concat_clips(clips: list, output: str) -> None:
    """Concatenate pre-encoded scene clips via stream copy."""
    lst = output + ".list.txt"
    with open(lst, "w") as f:
        for p in clips:
            f.write(f"file '{os.path.abspath(p)}'\n")
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", lst,
        "-c", "copy", "-movflags", "+faststart",
        output,
    ], check=True, capture_output=True)
    os.remove(lst)


def _render_scenes(scenes: list, audio: str, w: int, h: int,
                   output: str, prefix: str) -> None:
    frame_paths = []
    for i, (img, _) in enumerate(scenes):
        path = os.path.join(TEMP_DIR, f"{prefix}_scene_{i}.png")
        img.save(path)
        frame_paths.append(path)

    concat = os.path.join(TEMP_DIR, f"{prefix}_concat.txt")
    with open(concat, "w") as f:
        for path, (_, dur) in zip(frame_paths, scenes):
            f.write(f"file '{path}'\n")
            f.write(f"duration {dur}\n")
        f.write(f"file '{frame_paths[-1]}'\n")

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", concat,
        "-i", audio,
        "-vf", f"scale={w}:{h},fps={FPS}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        output,
    ], check=True, capture_output=True)

    for path in frame_paths:
        if os.path.exists(path):
            os.remove(path)
    if os.path.exists(concat):
        os.remove(concat)


# ---------- background music ----------

def _select_music_track() -> str | None:
    """Pick a random music file from MUSIC_DIR. Returns None if the
    directory is empty or missing — pipeline runs without music in that
    case (no breakage)."""
    if not os.path.isdir(MUSIC_DIR):
        return None
    tracks = []
    for ext in ("*.mp3", "*.m4a", "*.wav", "*.ogg", "*.aac"):
        tracks.extend(glob.glob(os.path.join(MUSIC_DIR, ext)))
    if not tracks:
        return None
    return random.choice(tracks)


def _mix_background_music(video_in: str, music_path: str, video_out: str) -> None:
    """Overlay music under speech. Music is lowered to MUSIC_VOLUME_DB,
    looped if shorter than the video, trimmed to video length, and fades
    in at the start and out at the end."""
    dur = get_audio_duration(video_in)
    fade_out_start = max(0.0, dur - MUSIC_FADE_SEC)
    music_filter = (
        f"[1:a]volume={MUSIC_VOLUME_DB}dB,"
        f"afade=t=in:st=0:d={MUSIC_FADE_SEC},"
        f"afade=t=out:st={fade_out_start:.3f}:d={MUSIC_FADE_SEC}[m];"
        f"[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]"
    )
    subprocess.run([
        "ffmpeg", "-y",
        "-i", video_in,
        "-stream_loop", "-1", "-i", music_path,
        "-filter_complex", music_filter,
        "-map", "0:v", "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-shortest", "-movflags", "+faststart",
        video_out,
    ], check=True, capture_output=True)


# ---------- public API ----------

def create_short(word_data: dict, pron_audio: str,
                 output_path: str, word_images: list = None) -> None:
    os.makedirs(TEMP_DIR, exist_ok=True)

    word   = word_data["word"]
    pos    = word_data.get("part_of_speech", "")
    defn   = word_data["definition"]
    syns   = word_data.get("synonyms", [])
    tip    = word_data.get("memory_tip") or _make_tip_text(word_data)
    images = word_images or []

    def img(i):
        return images[i] if i < len(images) else (images[-1] if images else None)

    img_slot = 0
    specs = [
        {"frame": _make_hook_frame(word_data, WIDTH, HEIGHT),
         "tts":   f"Do you know what {word} means?",
         "rate":  "+50%"},
        {"frame": _make_frame(word_data, WIDTH, HEIGHT, show_phonetic=True),
         "audio": pron_audio if pron_audio and os.path.exists(pron_audio) else None,
         "tts":   f"{word}.",
         "rate":  "+0%"},
        {"frame": _make_frame(word_data, WIDTH, HEIGHT, show_phonetic=True,
                              show_definition=True, bg_image=img(img_slot)),
         "tts":   (f"{pos}.  " if pos else "") + defn + ".",
         "rate":  "+25%"},
    ]
    img_slot += 1

    example = word_data.get("example", "")
    if example:
        specs.append({
            "frame": _make_example_frame(word_data, WIDTH, HEIGHT, img(img_slot)),
            "tts":   f"For example.  {example}",
            "rate":  "+25%",
        })
        img_slot += 1

    if syns:
        specs.append({
            "frame": _make_synonyms_frame(word_data, WIDTH, HEIGHT, img(img_slot)),
            "tts":   f"Synonyms for {word}:  {',  '.join(syns[:4])}.",
            "rate":  "+0%",
        })
        img_slot += 1

    specs.append({
        "frame": _make_tip_frame(word_data, tip, WIDTH, HEIGHT, img(img_slot)),
        "tts":   f"Memory tip.  {tip}",
        "rate":  "+25%",
    })
    specs.append({
        "frame": _make_frame(word_data, WIDTH, HEIGHT, show_phonetic=True),
        "tts":   f"{word}.",
        "rate":  "+25%",
    })

    # Render each scene as its own clip (frame + audio married together),
    # then concatenate — avoids MP3 encoder-delay drift across scenes.
    clip_paths = []
    for i, spec in enumerate(specs):
        pre = spec.get("audio")
        if pre and os.path.exists(pre):
            apath, owned = pre, False
        else:
            apath = os.path.join(TEMP_DIR, f"short_a_{i}.mp3")
            _tts_with_retry(spec["tts"], apath, rate=spec.get("rate", "+0%"))
            owned = True

        dur  = get_audio_duration(apath) + AUDIO_PADDING
        clip = os.path.join(TEMP_DIR, f"short_clip_{i}.mp4")
        _render_one_scene(spec["frame"], apath, dur, clip, WIDTH, HEIGHT)
        clip_paths.append(clip)

        if owned and os.path.exists(apath):
            os.remove(apath)

    music = _select_music_track()
    if music:
        # Concat into a temp file first, then mix music on top
        pre_music = output_path + ".no_music.mp4"
        _concat_clips(clip_paths, pre_music)
        print(f"  [music] mixing {os.path.basename(music)}")
        _mix_background_music(pre_music, music, output_path)
        os.remove(pre_music)
    else:
        _concat_clips(clip_paths, output_path)

    for p in clip_paths:
        if os.path.exists(p):
            os.remove(p)


def create_long_video(word_data: dict, pron_audio: str,
                      output_path: str, word_images: list = None) -> None:
    """Build a 16:9 long-form video: intro → phonetic → definition → example
    → synonyms → memory tip → outro. Each scene gets its own TTS clip."""
    os.makedirs(TEMP_DIR, exist_ok=True)

    W, H   = LONG_WIDTH, LONG_HEIGHT
    word   = word_data["word"]
    pos    = word_data.get("part_of_speech", "")
    defn   = word_data["definition"]
    syns   = word_data.get("synonyms", [])
    tip    = word_data.get("memory_tip") or _make_tip_text(word_data)
    images = word_images or []

    def img(i):
        return images[i] if i < len(images) else (images[-1] if images else None)

    img_slot = 0
    specs = [
        # 1 — intro hook
        {"frame": _make_long_intro_frame(word_data, W, H),
         "tts":   f"Let's learn the word: {word}.",
         "rate":  "+0%"},
        # 2 — phonetic + real pronunciation audio
        {"frame": _make_frame(word_data, W, H, show_phonetic=True),
         "audio": pron_audio if pron_audio and os.path.exists(pron_audio) else None,
         "tts":   f"{word}.",
         "rate":  "+0%"},
        # 3 — definition
        {"frame": _make_frame(word_data, W, H, show_phonetic=True,
                              show_definition=True, bg_image=img(img_slot)),
         "tts":   (f"{pos}.  " if pos else "") + defn + ".",
         "rate":  "+10%"},
    ]
    img_slot += 1

    example = word_data.get("example", "")
    if example:
        specs.append({
            "frame": _make_example_frame(word_data, W, H, img(img_slot)),
            "tts":   f"For example.  {example}",
            "rate":  "+10%",
        })
        img_slot += 1

    if syns:
        specs.append({
            "frame": _make_synonyms_frame(word_data, W, H, img(img_slot)),
            "tts":   f"Synonyms for {word}:  {',  '.join(syns[:4])}.",
            "rate":  "+0%",
        })
        img_slot += 1

    specs.append({
        "frame": _make_tip_frame(word_data, tip, W, H, img(img_slot)),
        "tts":   f"Memory tip.  {tip}",
        "rate":  "+10%",
    })
    # outro — repeat pronunciation once more
    specs.append({
        "frame": _make_frame(word_data, W, H, show_phonetic=True),
        "audio": pron_audio if pron_audio and os.path.exists(pron_audio) else None,
        "tts":   f"{word}.",
        "rate":  "+0%",
    })

    clip_paths = []
    for i, spec in enumerate(specs):
        pre = spec.get("audio")
        if pre and os.path.exists(pre):
            apath, owned = pre, False
        else:
            apath = os.path.join(TEMP_DIR, f"long_a_{i}.mp3")
            _tts_with_retry(spec["tts"], apath, rate=spec.get("rate", "+0%"))
            owned = True

        dur  = get_audio_duration(apath) + AUDIO_PADDING
        clip = os.path.join(TEMP_DIR, f"long_clip_{i}.mp4")
        _render_one_scene(spec["frame"], apath, dur, clip, W, H)
        clip_paths.append(clip)

        if owned and os.path.exists(apath):
            os.remove(apath)

    music = _select_music_track()
    if music:
        pre_music = output_path + ".no_music.mp4"
        _concat_clips(clip_paths, pre_music)
        print(f"  [music] mixing {os.path.basename(music)}")
        _mix_background_music(pre_music, music, output_path)
        os.remove(pre_music)
    else:
        _concat_clips(clip_paths, output_path)

    for p in clip_paths:
        if os.path.exists(p):
            os.remove(p)
