import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Short (9:16 vertical)
WIDTH  = 1080
HEIGHT = 1920
FPS    = 30

# Long video (16:9 horizontal)
LONG_WIDTH  = 1920
LONG_HEIGHT = 1080

# Color palette (dark theme)
BG_TOP     = (10, 10, 20)
BG_BOTTOM  = (18, 18, 45)
WORD_COLOR = (255, 255, 255)
PHONETIC_COLOR   = (100, 180, 255)
POS_COLOR        = (180, 120, 255)
DEFINITION_COLOR = (220, 220, 220)
EXAMPLE_COLOR    = (140, 140, 165)
BRAND_COLOR      = (70, 70, 95)

# Short scene durations (seconds)
SCENE0_DUR = 4.0   # intro
SCENE1_DUR = 2.0
SCENE2_DUR = 2.5
SCENE3_DUR = 6.5
SCENE4_DUR = 3.0

# Long video scene durations (seconds)
LONG_SCENE0_DUR =  5.0   # intro
LONG_SCENE1_DUR =  3.0
LONG_SCENE2_DUR =  4.0
LONG_SCENE3_DUR = 10.0
LONG_SCENE4_DUR = 10.0

# Paths
TEMP_DIR   = os.path.join(BASE_DIR, "temp")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

# Font search order — first match wins
FONT_PATHS = {
    "bold": [
        "/usr/share/fonts/truetype/roboto/Roboto-Bold.ttf",
        "/usr/share/fonts/truetype/roboto/hinted/Roboto-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ],
    "regular": [
        "/usr/share/fonts/truetype/roboto/Roboto-Regular.ttf",
        "/usr/share/fonts/truetype/roboto/hinted/Roboto-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    ],
    "italic": [
        "/usr/share/fonts/truetype/roboto/Roboto-Italic.ttf",
        "/usr/share/fonts/truetype/roboto/hinted/Roboto-Italic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansOblique.ttf",
    ],
}

# YouTube metadata
YT_TAGS = [
    "pronunciation", "english words", "vocabulary", "learn english",
    "word of the day", "english pronunciation", "english learning",
    "english vocabulary", "shorts",
]
YT_CATEGORY_ID = "27"   # Education
YT_CHANNEL_NAME = "English Words Daily"
