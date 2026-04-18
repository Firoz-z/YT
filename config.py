import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Video dimensions — YouTube Shorts (9:16)
WIDTH = 1080
HEIGHT = 1920
FPS = 30

# Color palette (dark theme)
BG_TOP     = (10, 10, 20)
BG_BOTTOM  = (18, 18, 45)
WORD_COLOR = (255, 255, 255)
PHONETIC_COLOR  = (100, 180, 255)
POS_COLOR       = (180, 120, 255)
DEFINITION_COLOR = (220, 220, 220)
EXAMPLE_COLOR    = (140, 140, 165)
BRAND_COLOR      = (70, 70, 95)

# Scene durations (seconds)
SCENE1_DUR = 2.0   # word only
SCENE2_DUR = 2.5   # + phonetic
SCENE3_DUR = 6.5   # + definition
SCENE4_DUR = 3.0   # + example
SCENE5_DUR = 2.0   # end card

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
