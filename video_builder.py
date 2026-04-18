import os
import subprocess
import textwrap
from PIL import Image, ImageDraw, ImageFont
from config import *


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

def _make_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        t = y / HEIGHT
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))
    return img


# ---------- text helpers ----------

def _draw_centered(draw, text, font, color, y):
    """Draw horizontally centered text; return bottom y."""
    bbox = font.getbbox(text)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(((WIDTH - tw) // 2, y), text, font=font, fill=color)
    return y + th


def _draw_wrapped(draw, text, font, color, y, padding=80):
    """Draw word-wrapped centered text; return bottom y."""
    max_w = WIDTH - padding * 2
    avg_w = max(1, font.getlength("x"))
    cpl = max(1, int(max_w / avg_w))
    lines = textwrap.wrap(text, width=cpl)
    for line in lines:
        bbox = font.getbbox(line)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text(((WIDTH - tw) // 2, y), line, font=font, fill=color)
        y += th + 12
    return y


# ---------- frame builders ----------

def _make_frame(word_data: dict, show_phonetic=False,
                show_definition=False, show_example=False,
                is_endcard=False) -> Image.Image:
    img = _make_bg()
    draw = ImageDraw.Draw(img)

    f_brand = _load_font("regular", 34)
    brand_y = HEIGHT - 110
    brand = YT_CHANNEL_NAME
    bbox = f_brand.getbbox(brand)
    draw.text(((WIDTH - (bbox[2] - bbox[0])) // 2, brand_y),
              brand, font=f_brand, fill=BRAND_COLOR)

    if is_endcard:
        f_big = _load_font("bold", 82)
        f_med = _load_font("regular", 52)
        y = HEIGHT // 2 - 90
        y = _draw_centered(draw, "Like & Subscribe", f_big, WORD_COLOR, y) + 30
        _draw_centered(draw, "for daily English words!", f_med, PHONETIC_COLOR, y)
        return img

    word     = word_data["word"].upper()
    phonetic = word_data.get("phonetic", "")
    pos      = word_data.get("part_of_speech", "")
    defn     = word_data.get("definition", "")
    example  = word_data.get("example", "")

    f_word  = _load_font("bold",    120 if not show_definition else 96)
    f_phone = _load_font("regular", 56)
    f_pos   = _load_font("regular", 40)
    f_def   = _load_font("regular", 48)
    f_ex    = _load_font("italic",  44)

    # Vertical positioning
    if show_definition:
        y = 250
    elif show_phonetic:
        y = HEIGHT // 2 - 130
    else:
        y = HEIGHT // 2 - 80

    y = _draw_centered(draw, word, f_word, WORD_COLOR, y) + 28

    if show_phonetic and phonetic:
        y = _draw_centered(draw, phonetic, f_phone, PHONETIC_COLOR, y) + 22

    if show_definition:
        if pos:
            y = _draw_centered(draw, pos, f_pos, POS_COLOR, y) + 20
        # divider
        lx1, lx2 = WIDTH // 4, 3 * WIDTH // 4
        draw.line([(lx1, y + 8), (lx2, y + 8)], fill=(55, 55, 75), width=2)
        y += 36
        if defn:
            y = _draw_wrapped(draw, defn, f_def, DEFINITION_COLOR, y) + 18

    if show_example and example:
        _draw_wrapped(draw, f'"{example}"', f_ex, EXAMPLE_COLOR, y)

    return img


# ---------- audio combining ----------

def _combine_audio(pron: str, narration: str, out: str) -> None:
    if os.path.exists(pron):
        cmd = [
            "ffmpeg", "-y",
            "-i", pron, "-i", narration,
            "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[out]",
            "-map", "[out]", out,
        ]
    else:
        cmd = ["ffmpeg", "-y", "-i", narration, "-c", "copy", out]
    subprocess.run(cmd, check=True, capture_output=True)


# ---------- public API ----------

def create_video(word_data: dict, pron_audio: str,
                 narration_audio: str, output_path: str) -> None:
    os.makedirs(TEMP_DIR, exist_ok=True)

    scenes = [
        (dict(),                                                    SCENE1_DUR),
        (dict(show_phonetic=True),                                  SCENE2_DUR),
        (dict(show_phonetic=True, show_definition=True),            SCENE3_DUR),
        (dict(show_phonetic=True, show_definition=True,
              show_example=True),                                   SCENE4_DUR),
        (dict(is_endcard=True),                                     SCENE5_DUR),
    ]

    frame_paths = []
    for i, (kwargs, _) in enumerate(scenes):
        frame = _make_frame(word_data, **kwargs)
        path = os.path.join(TEMP_DIR, f"scene_{i}.png")
        frame.save(path)
        frame_paths.append(path)

    # Combined audio
    combined = os.path.join(TEMP_DIR, "audio.mp3")
    _combine_audio(pron_audio, narration_audio, combined)

    # FFmpeg concat file
    concat = os.path.join(TEMP_DIR, "concat.txt")
    with open(concat, "w") as f:
        for path, (_, dur) in zip(frame_paths, scenes):
            f.write(f"file '{path}'\n")
            f.write(f"duration {dur}\n")
        f.write(f"file '{frame_paths[-1]}'\n")   # required by concat demuxer

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", concat,
        "-i", combined,
        "-vf", f"scale={WIDTH}:{HEIGHT},fps={FPS}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        output_path,
    ], check=True, capture_output=True)
