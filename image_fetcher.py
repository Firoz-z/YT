import os
import requests
from io import BytesIO
from PIL import Image


def fetch_word_image(word: str) -> Image.Image | None:
    """Fetch a relevant photo from Pexels. Returns None if key missing or call fails."""
    api_key = os.environ.get("PEXELS_API_KEY", "")
    if not api_key:
        return None
    try:
        resp = requests.get(
            "https://api.pexels.com/v1/search",
            headers={"Authorization": api_key},
            params={"query": word, "per_page": 3, "orientation": "landscape"},
            timeout=10,
        )
        photos = resp.json().get("photos", [])
        if not photos:
            return None
        img_url = photos[0]["src"]["large"]
        img_resp = requests.get(img_url, timeout=15)
        return Image.open(BytesIO(img_resp.content)).convert("RGB")
    except Exception:
        return None
