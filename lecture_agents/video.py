"""ffmpeg: still image + audio → segment; concat segments → final MP4."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


def _run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        msg = r.stderr or r.stdout or "ffmpeg failed"
        raise RuntimeError(msg)


def mux_still_image_with_audio(
    image_path: Path,
    audio_path: Path,
    out_path: Path,
) -> None:
    """Loop still image; output length follows audio (-shortest)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-framerate",
        "1",
        "-i",
        str(image_path),
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-tune",
        "stillimage",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    _run(cmd)


def concat_videos_reencode(segment_paths: list[Path], out_path: Path) -> None:
    """Concatenate segments with uniform encode (avoids codec mismatch)."""
    if not segment_paths:
        raise ValueError("No segments to concatenate")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    list_file = out_path.parent / "_concat_video_list.txt"
    try:
        lines = []
        for p in segment_paths:
            s = str(p.resolve()).replace("\\", "/")
            s = s.replace("'", r"'\''")
            lines.append(f"file '{s}'")
        list_file.write_text("\n".join(lines), encoding="utf-8")
        cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_path),
        ]
        _run(cmd)
    finally:
        for _ in range(3):
            try:
                list_file.unlink(missing_ok=True)
                break
            except PermissionError:
                time.sleep(0.5)


def build_final_video(
    project_dir: Path,
    pdf_stem: str,
    *,
    keep_segments: bool = False,
) -> Path:
    """Mux each slide PNG with slide_NNN.mp3, concat to {pdf_stem}.mp4."""
    narr_path = project_dir / "slide_description_narration.json"
    data = json.loads(narr_path.read_text(encoding="utf-8"))
    slides = data.get("slides", [])
    slide_dir = project_dir / "slide_images"
    audio_dir = project_dir / "audio"
    segments: list[Path] = []
    for slide in slides:
        idx = int(slide["slide_index"])
        png = slide_dir / f"slide_{idx:03d}.png"
        mp3 = audio_dir / f"slide_{idx:03d}.mp3"
        if not png.is_file():
            raise FileNotFoundError(str(png))
        if not mp3.is_file():
            raise FileNotFoundError(str(mp3))
        seg = project_dir / f"segment_{idx:03d}.mp4"
        mux_still_image_with_audio(png, mp3, seg)
        segments.append(seg)

    final = project_dir / f"{pdf_stem}.mp4"
    concat_videos_reencode(segments, final)
    if not keep_segments:
        for s in segments:
            try:
                s.unlink(missing_ok=True)
            except PermissionError:
                pass
    return final
