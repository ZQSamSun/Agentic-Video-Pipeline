"""Orchestrate the full lecture deck pipeline."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from lecture_agents.agents import (
    run_arc_agent,
    run_narration_agent,
    run_premise_agent,
    run_slide_description_agent,
    run_style_agent,
)
from lecture_agents.config import DEFAULT_GEMINI_MODEL
from lecture_agents.pdf_render import render_pdf_to_pngs
from lecture_agents.tts import synthesize_text_to_mp3
from lecture_agents.video import build_final_video

STEPS = ["style", "raster", "descriptions", "premise", "arc", "narration", "audio", "video"]


def _idx(step: str) -> int:
    if step not in STEPS:
        raise ValueError(f"Unknown step {step!r}; choose from {STEPS}")
    return STEPS.index(step)


def _require(path: Path, what: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{what} not found: {path}")


def run_pipeline(
    *,
    repo_root: Path,
    transcript_path: Path,
    pdf_path: Path,
    tts_provider: str = "gemini",
    skip_style: bool = False,
    from_step: str | None = None,
    project_dir: Path | None = None,
    gemini_model: str | None = None,
) -> Path:
    """
    Execute pipeline steps. Returns path to final MP4.
    If from_step is set, project_dir must exist; style.json must exist when starting after style.
    """
    model = gemini_model or DEFAULT_GEMINI_MODEL
    style_path = repo_root / "style.json"
    start_i = 0 if from_step is None else _idx(from_step)

    if from_step is not None and start_i > _idx("style") and not style_path.is_file():
        raise FileNotFoundError(f"Starting from {from_step} requires {style_path}")

    if start_i <= _idx("style"):
        if skip_style and style_path.is_file():
            pass
        else:
            run_style_agent(transcript_path, style_path, model=model)

    if project_dir is None:
        if from_step is not None and from_step != "style":
            raise ValueError(
                "--project-dir is required when using --from-step "
                f"({from_step!r}); exception: --from-step style may omit it to create a new project folder."
            )
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        project_dir = repo_root / "projects" / f"project_{stamp}"
        project_dir.mkdir(parents=True, exist_ok=True)
    else:
        project_dir = Path(project_dir)
        if not project_dir.is_dir():
            raise NotADirectoryError(f"Not a directory: {project_dir}")

    pdf_stem = pdf_path.stem
    slide_images = project_dir / "slide_images"

    if start_i <= _idx("raster"):
        render_pdf_to_pngs(pdf_path, slide_images)
    else:
        if not any(slide_images.glob("slide_*.png")):
            raise FileNotFoundError(f"No slide PNGs in {slide_images}")

    if start_i <= _idx("descriptions"):
        run_slide_description_agent(project_dir, model=model)
    else:
        _require(project_dir / "slide_description.json", "slide_description.json")

    if start_i <= _idx("premise"):
        run_premise_agent(project_dir, model=model)
    else:
        _require(project_dir / "premise.json", "premise.json")

    if start_i <= _idx("arc"):
        run_arc_agent(project_dir, model=model)
    else:
        _require(project_dir / "arc.json", "arc.json")

    if start_i <= _idx("narration"):
        run_narration_agent(project_dir, style_path, model=model)
    else:
        _require(project_dir / "slide_description_narration.json", "slide_description_narration.json")

    if start_i <= _idx("audio"):
        narr = json.loads((project_dir / "slide_description_narration.json").read_text(encoding="utf-8"))
        audio_dir = project_dir / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        for slide in narr.get("slides", []):
            idx = int(slide["slide_index"])
            text = (slide.get("narration") or "").strip()
            out_mp3 = audio_dir / f"slide_{idx:03d}.mp3"
            synthesize_text_to_mp3(
                text,
                out_mp3,
                provider=tts_provider,
            )
    else:
        if not any((project_dir / "audio").glob("slide_*.mp3")):
            raise FileNotFoundError(f"No slide MP3s in {project_dir / 'audio'}")

    if start_i <= _idx("video"):
        final = build_final_video(project_dir, pdf_stem)
    else:
        final = project_dir / f"{pdf_stem}.mp4"
        if not final.is_file():
            raise FileNotFoundError(final)

    return final
