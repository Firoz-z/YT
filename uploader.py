import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from config import YT_TAGS, YT_CATEGORY_ID


def _get_client():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def _build_description(word_data: dict) -> str:
    word    = word_data["word"]
    phonetic = word_data.get("phonetic", "")
    pos      = word_data.get("part_of_speech", "")
    defn     = word_data["definition"]
    example  = word_data.get("example", "")

    lines = [f"Learn how to pronounce '{word}' correctly!\n",
             f"Word: {word.upper()}"]
    if phonetic:
        lines.append(f"Phonetic: {phonetic}")
    if pos:
        lines.append(f"Part of Speech: {pos}")
    lines.append(f"Definition: {defn}")
    if example:
        lines.append(f"Example: {example}")
    return "\n".join(lines)


def _insert(yt, video_path: str, title: str, description: str, tags: list) -> str:
    request = yt.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title":           title,
                "description":     description,
                "tags":            tags,
                "categoryId":      YT_CATEGORY_ID,
                "defaultLanguage": "en",
            },
            "status": {
                "privacyStatus":           "public",
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=MediaFileUpload(video_path, mimetype="video/mp4", resumable=True),
    )
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response["id"]


def upload_short_only(short_path: str, word_data: dict,
                      thumbnail_path: str = "") -> str:
    """Upload only the Short. Returns video ID."""
    word        = word_data["word"]
    base_tags   = YT_TAGS + [word, f"how to pronounce {word}", f"{word} pronunciation"]
    description = _build_description(word_data)
    yt          = _get_client()
    video_id = _insert(
        yt, short_path,
        title       = f"How to Pronounce {word.upper()} | Meaning & Definition #shorts",
        description = description + "\n\n#pronunciation #english #vocabulary #learnEnglish #shorts",
        tags        = base_tags + ["shorts"],
    )
    if thumbnail_path and os.path.exists(thumbnail_path):
        try:
            yt.thumbnails().set(
                videoId    = video_id,
                media_body = MediaFileUpload(thumbnail_path, mimetype="image/jpeg"),
            ).execute()
        except Exception as e:
            print(f"  thumbnail upload failed (channel may need verification): {e}")
    return video_id


def upload_both(short_path: str, video_path: str, word_data: dict) -> dict:
    """Upload the Short and the long video separately.
    Returns dict with 'short_id' and 'video_id'."""
    word      = word_data["word"]
    base_tags = YT_TAGS + [word, f"how to pronounce {word}", f"{word} pronunciation"]
    description = _build_description(word_data)

    yt = _get_client()

    short_id = _insert(
        yt, short_path,
        title       = f"How to Pronounce {word.upper()} | Meaning & Definition #shorts",
        description = description + "\n\n#pronunciation #english #vocabulary #learnEnglish #shorts",
        tags        = base_tags + ["shorts"],
    )

    video_id = _insert(
        yt, video_path,
        title       = f"How to Pronounce {word.upper()} | Meaning & Definition",
        description = description + "\n\n#pronunciation #english #vocabulary #learnEnglish",
        tags        = base_tags,
    )

    return {"short_id": short_id, "video_id": video_id}
