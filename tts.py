import asyncio
import edge_tts

VOICE = "en-US-AriaNeural"


async def _speak(text: str, path: str) -> None:
    await edge_tts.Communicate(text, VOICE).save(path)


def generate_speech(text: str, path: str) -> None:
    asyncio.run(_speak(text, path))


def generate_narration(word_data: dict, path: str) -> None:
    """Build a natural narration and write it to path."""
    word = word_data["word"]
    pos  = word_data.get("part_of_speech", "")
    defn = word_data["definition"]
    ex   = word_data.get("example", "")

    parts = [f"{word}.", f"{word}."]   # say word twice for emphasis
    if pos:
        parts.append(f"{pos}.")
    parts.append(defn + ".")
    if ex:
        parts.append(f"For example: {ex}.")

    generate_speech("  ".join(parts), path)
