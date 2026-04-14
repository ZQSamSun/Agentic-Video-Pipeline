"""Text-to-speech: ElevenLabs or Gemini, with chunking and MP3 merge."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import httpx

from lecture_agents.config import (
    DEFAULT_ELEVENLABS_MODEL,
    DEFAULT_GEMINI_TTS_MODEL,
    DEFAULT_GEMINI_VOICE_NAME,
    ELEVENLABS_API_KEY,
    ELEVENLABS_VOICE_ID,
    GEMINI_API_KEY,
)


def split_text_for_tts(text: str, max_chars: int = 2400) -> list[str]:
    """Split on sentence boundaries; hard-split long fragments."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    pieces = re.split(r"(?<=[.!?])\s+", text)
    out: list[str] = []
    cur = ""
    for piece in pieces:
        if not piece:
            continue
        candidate = f"{cur} {piece}".strip() if cur else piece
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            if cur:
                out.append(cur)
            if len(piece) <= max_chars:
                cur = piece
            else:
                for i in range(0, len(piece), max_chars):
                    out.append(piece[i : i + max_chars])
                cur = ""
    if cur:
        out.append(cur)
    return out


def _pcm_to_mp3(pcm: bytes, mp3_path: Path) -> None:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_f:
        wav_path = wav_f.name
    try:
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(pcm)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                wav_path,
                "-acodec",
                "libmp3lame",
                "-q:a",
                "2",
                str(mp3_path),
            ],
            check=True,
            capture_output=True,
        )
    finally:
        Path(wav_path).unlink(missing_ok=True)


def generate_gemini_tts_chunk(
    text: str,
    *,
    voice_name: str | None = None,
    model: str | None = None,
    output_path: Path,
) -> None:
    from google import genai
    from google.genai import types

    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY must be set in .env")
    voice_name = voice_name or DEFAULT_GEMINI_VOICE_NAME
    model = model or DEFAULT_GEMINI_TTS_MODEL
    client = genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model=model,
        contents=text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                )
            ),
        ),
    )
    data = response.candidates[0].content.parts[0].inline_data.data
    if isinstance(data, str):
        import base64

        pcm = base64.b64decode(data)
    else:
        pcm = data
    output_path.parent.mkdir(parents=True, exist_ok=True)
    _pcm_to_mp3(pcm, output_path)


def generate_elevenlabs_chunk(
    text: str,
    *,
    voice_id: str | None = None,
    model_id: str | None = None,
    output_path: Path,
    stability: float = 0.5,
    similarity_boost: float = 0.8,
) -> None:
    voice_id = voice_id or ELEVENLABS_VOICE_ID
    model_id = model_id or DEFAULT_ELEVENLABS_MODEL
    if not ELEVENLABS_API_KEY or not voice_id:
        raise ValueError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID must be set for ElevenLabs TTS")

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity_boost,
        },
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client() as client:
        resp = client.post(url, json=payload, headers=headers, timeout=120)
        resp.raise_for_status()
        output_path.write_bytes(resp.content)


def _ffmpeg_escape_path(p: Path) -> str:
    s = p.resolve().as_posix()
    return s.replace("'", r"'\''")


def concat_mp3_files(chunk_paths: list[Path], out_path: Path) -> None:
    if not chunk_paths:
        raise ValueError("No audio chunks to concatenate")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if len(chunk_paths) == 1:
        shutil.copy(chunk_paths[0], out_path)
        return

    list_file = out_path.parent / f"_concat_{out_path.stem}.txt"
    lines = [f"file '{_ffmpeg_escape_path(p)}'" for p in chunk_paths]
    list_file.write_text("\n".join(lines), encoding="utf-8")
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-c:a",
                "libmp3lame",
                "-q:a",
                "2",
                str(out_path),
            ],
            check=True,
            capture_output=True,
        )
    finally:
        list_file.unlink(missing_ok=True)


def write_short_silence_mp3(out_path: Path, duration_sec: float = 0.5) -> None:
    """Avoid empty MP3 files that break ffmpeg muxing."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono",
            "-t",
            str(duration_sec),
            "-acodec",
            "libmp3lame",
            "-q:a",
            "9",
            str(out_path),
        ],
        check=True,
        capture_output=True,
    )


def synthesize_text_to_mp3(
    text: str,
    out_path: Path,
    *,
    provider: str = "gemini",
    voice_name: str | None = None,
    tts_model: str | None = None,
    elevenlabs_voice_id: str | None = None,
    elevenlabs_model_id: str | None = None,
) -> None:
    chunks = split_text_for_tts(text)
    if not chunks:
        write_short_silence_mp3(out_path)
        return

    tmpdir = tempfile.mkdtemp(prefix="lecture_tts_")
    try:
        part_paths: list[Path] = []
        for i, ch in enumerate(chunks):
            part = Path(tmpdir) / f"part_{i:04d}.mp3"
            if provider == "elevenlabs":
                generate_elevenlabs_chunk(
                    ch,
                    voice_id=elevenlabs_voice_id,
                    model_id=elevenlabs_model_id,
                    output_path=part,
                )
            else:
                generate_gemini_tts_chunk(
                    ch,
                    voice_name=voice_name,
                    model=tts_model,
                    output_path=part,
                )
            part_paths.append(part)
        concat_mp3_files(part_paths, out_path)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
