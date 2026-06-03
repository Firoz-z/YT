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
        scopes=["https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube"],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def _build_title(word_data: dict, is_short: bool = True) -> str:
    """Short title: Rose(/ˈroʊz/) | English Word of the Day #shorts
    Long title:  Let's learn the word: Rose"""
    word     = word_data.get("word", "").capitalize()
    phonetic = word_data.get("phonetic", "")
    if not is_short:
        return f"Let's learn the word: {word}"
    head = f"{word}({phonetic})" if phonetic else word
    return f"{head} | English Word of the Day #shorts"


def _build_description(word_data: dict) -> str:
    word     = word_data["word"]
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


def _add_to_playlist(yt, video_id: str, playlist_id: str) -> None:
    """Insert a video into a playlist. Silently skips if playlist_id is empty."""
    if not playlist_id:
        return
    yt.playlistItems().insert(
        part="snippet",
        body={
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {
                    "kind":    "youtube#video",
                    "videoId": video_id,
                },
            }
        },
    ).execute()


def upload_short_only(short_path: str, word_data: dict) -> str:
    """Upload only the Short. Returns video ID."""
    word        = word_data["word"]
    base_tags   = YT_TAGS + [word, f"how to pronounce {word}", f"{word} pronunciation"]
    description = _build_description(word_data)
    yt          = _get_client()
    return _insert(
        yt, short_path,
        title       = _build_title(word_data, is_short=True),
        description = description + "\n\n#pronunciation #english #vocabulary #learnEnglish #shorts",
        tags        = base_tags + ["shorts"],
    )


def upload_both(short_path: str, video_path: str, word_data: dict,
                playlist_id: str = "") -> dict:
    """Upload the Short and the long video. Adds long video to playlist if
    playlist_id is provided. Returns dict with 'short_id' and 'video_id'."""
    word        = word_data["word"]
    base_tags   = YT_TAGS + [word, f"how to pronounce {word}", f"{word} pronunciation"]
    description = _build_description(word_data)

    yt = _get_client()

    short_id = _insert(
        yt, short_path,
        title       = _build_title(word_data, is_short=True),
        description = description + "\n\n#pronunciation #english #vocabulary #learnEnglish #shorts",
        tags        = base_tags + ["shorts"],
    )

    video_id = _insert(
        yt, video_path,
        title       = _build_title(word_data, is_short=False),
        description = description + "\n\n#pronunciation #english #vocabulary #learnEnglish",
        tags        = base_tags,
    )

    _add_to_playlist(yt, video_id, playlist_id)

    return {"short_id": short_id, "video_id": video_id}
