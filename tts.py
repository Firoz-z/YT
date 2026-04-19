import asyncio
import edge_tts

VOICE = "en-US-AriaNeural"


async def _speak(text: str, path: str, rate: str = "+0%") -> None:
    await edge_tts.Communicate(text, VOICE, rate=rate).save(path)


def generate_speech(text: str, path: str, rate: str = "+0%") -> None:
    asyncio.run(_speak(text, path, rate))


def generate_narration(word_data: dict, path: str, slow: bool = False) -> None:
    """Build a natural narration and write it to path.
    Pass slow=True for the long video (clearer, learning-friendly pace)."""
    word = word_data["word"]
    pos  = word_data.get("part_of_speech", "")
    defn = word_data["definition"]
    ex   = word_data.get("example", "")

    parts = [f"{word}.", f"{word}."]
    if pos:
        parts.append(f"{pos}.")
    parts.append(defn + ".")
    if ex:
        parts.append(f"For example: {ex}.")

    rate = "-30%" if slow else "+0%"
    generate_speech("  ".join(parts), path, rate=rate)
