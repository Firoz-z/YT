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

def _make_bg(w: int, h: int) -> Image.Image:
    img  = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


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


# ---------- frame builder (works for both portrait & landscape) ----------

def _make_frame(word_data: dict, w: int, h: int,
                show_phonetic=False, show_definition=False,
                show_example=False) -> Image.Image:
    img  = _make_bg(w, h)
    draw = ImageDraw.Draw(img)

    # Scale font sizes relative to canvas width
    scale = w / 1080
    f_word  = _load_font("bold",    int((120 if not show_definition else 96)  * scale))
    f_phone = _load_font("regular", int(56 * scale))
    f_pos   = _load_font("regular", int(40 * scale))
    f_def   = _load_font("regular", int(48 * scale))
    f_ex    = _load_font("italic",  int(44 * scale))
    f_brand = _load_font("regular", int(34 * scale))

    # Brand
    brand_y = h - int(110 * (h / 1920))
    bbox    = f_brand.getbbox(YT_CHANNEL_NAME)
    draw.text(((w - (bbox[2] - bbox[0])) // 2, brand_y),
              YT_CHANNEL_NAME, font=f_brand, fill=BRAND_COLOR)

    word     = word_data["word"].upper()
    phonetic = word_data.get("phonetic", "")
    pos      = word_data.get("part_of_speech", "")
    defn     = word_data.get("definition", "")
    example  = word_data.get("example", "")

    # Vertical start position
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


# ---------- audio ----------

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


def _render(scenes: list, w: int, h: int, audio: str, output: str,
            prefix: str) -> None:
    """Render a list of (kwargs, duration) scenes to output_path."""
    frame_paths = []
    for i, (kwargs, _) in enumerate(scenes):
        frame = _make_frame(word_data=kwargs["word_data"], w=w, h=h,
                            show_phonetic=kwargs.get("show_phonetic", False),
                            show_definition=kwargs.get("show_definition", False),
                            show_example=kwargs.get("show_example", False))
        path = os.path.join(TEMP_DIR, f"{prefix}_scene_{i}.png")
        frame.save(path)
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


# ---------- public API ----------

def create_short(word_data: dict, pron_audio: str,
                 narration_audio: str, output_path: str) -> None:
    """9:16 vertical Short (~14s, normal speed)."""
    os.makedirs(TEMP_DIR, exist_ok=True)
    combined = os.path.join(TEMP_DIR, "short_audio.mp3")
    _combine_audio(pron_audio, narration_audio, combined)

    d = word_data
    scenes = [
        ({"word_data": d},                                                         SCENE1_DUR),
        ({"word_data": d, "show_phonetic": True},                                  SCENE2_DUR),
        ({"word_data": d, "show_phonetic": True, "show_definition": True},         SCENE3_DUR),
        ({"word_data": d, "show_phonetic": True, "show_definition": True,
          "show_example": True},                                                   SCENE4_DUR),
    ]
    _render(scenes, WIDTH, HEIGHT, combined, output_path, "short")


def create_long_video(word_data: dict, pron_audio: str,
                      narration_audio: str, output_path: str) -> None:
    """16:9 horizontal video (~27s, slow narration)."""
    os.makedirs(TEMP_DIR, exist_ok=True)
    combined = os.path.join(TEMP_DIR, "long_audio.mp3")
    _combine_audio(pron_audio, narration_audio, combined)

    d = word_data
    scenes = [
        ({"word_data": d},                                                              LONG_SCENE1_DUR),
        ({"word_data": d, "show_phonetic": True},                                      LONG_SCENE2_DUR),
        ({"word_data": d, "show_phonetic": True, "show_definition": True},             LONG_SCENE3_DUR),
        ({"word_data": d, "show_phonetic": True, "show_definition": True,
          "show_example": True},                                                       LONG_SCENE4_DUR),
    ]
    _render(scenes, LONG_WIDTH, LONG_HEIGHT, combined, output_path, "long")
