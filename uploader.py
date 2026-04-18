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


def upload_video(video_path: str, word_data: dict) -> str:
    """Upload video to YouTube; return video ID."""
    word    = word_data["word"]
    phonetic = word_data.get("phonetic", "")
    pos      = word_data.get("part_of_speech", "")
    defn     = word_data["definition"]
    example  = word_data.get("example", "")

    title = f"How to Pronounce {word.upper()} | Meaning & Definition #shorts"

    desc_lines = [
        f"Learn how to pronounce '{word}' correctly!\n",
        f"Word: {word.upper()}",
    ]
    if phonetic:
        desc_lines.append(f"Phonetic: {phonetic}")
    if pos:
        desc_lines.append(f"Part of Speech: {pos}")
    desc_lines.append(f"Definition: {defn}")
    if example:
        desc_lines.append(f"Example: {example}")
    desc_lines += [
        "",
        "#pronunciation #english #vocabulary #learnEnglish #shorts",
    ]
    description = "\n".join(desc_lines)

    tags = YT_TAGS + [word, f"how to pronounce {word}", f"{word} pronunciation"]

    yt = _get_client()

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
                "privacyStatus":          "public",
                "selfDeclaredMadeForKids": False,
            },
        },
        media_body=MediaFileUpload(video_path, mimetype="video/mp4", resumable=True),
    )

    response = None
    while response is None:
        _, response = request.next_chunk()

    return response["id"]
