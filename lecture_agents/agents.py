"""Structured agents: style, slide descriptions, premise, arc, narration."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from lecture_agents.llm import generate_json
from lecture_agents.models import (
    Arc,
    NarrationItem,
    Premise,
    SlideDescriptionFile,
    SlideDescriptionItem,
    SlideDescriptionNarrationFile,
    SlideWithNarration,
    StyleProfile,
)


def write_json(path: Path, data: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def run_style_agent(transcript_path: Path, style_out: Path, *, model: str | None = None) -> StyleProfile:
    text = transcript_path.read_text(encoding="utf-8", errors="replace")
    prompt = f"""You are a linguist and presentation coach. Read this lecture transcript and extract the instructor's SPEAKING STYLE only (not the factual content of the lesson).

Transcript:
---
{text[:120000]}
---

Return JSON matching the schema. If the instructor's name or how they refer to themselves is clear, put it in instructor_name_or_reference; otherwise use an empty string. Do not invent a name.

notes_for_narrator must be actionable bullets (as a single string is fine) for a voice actor to imitate this instructor."""
    profile = generate_json(prompt, StyleProfile, model=model)
    write_json(style_out, profile.model_dump())
    return profile


def run_slide_description_agent(
    project_dir: Path,
    *,
    model: str | None = None,
) -> SlideDescriptionFile:
    slide_dir = project_dir / "slide_images"
    pngs = sorted(slide_dir.glob("slide_*.png"))
    if not pngs:
        raise FileNotFoundError(f"No PNGs in {slide_dir}")

    slides: list[SlideDescriptionItem] = []
    for png in pngs:
        stem = png.stem
        try:
            idx = int(stem.split("_", 1)[1])
        except (IndexError, ValueError) as e:
            raise ValueError(f"Bad slide filename: {png.name}") from e

        prior = [s.model_dump() for s in slides]
        prior_json = json.dumps(prior, ensure_ascii=False, indent=2)
        prompt = f"""You describe lecture slides for accessibility and narration.

Previously described slides (JSON array, in order):
{prior_json}

Now describe slide number {idx} ONLY. Use the attached slide image.
- title_guess: short title if visible or inferable
- summary: 2-4 sentences on what this slide communicates
- bullets: key points as strings (can be empty)
- visual_notes: charts, diagrams, emphasis, layout worth mentioning

Set slide_index to {idx}."""
        img = Image.open(png).convert("RGB")
        item = generate_json(prompt, SlideDescriptionItem, model=model, image=img)
        if item.slide_index != idx:
            item = item.model_copy(update={"slide_index": idx})
        slides.append(item)
        write_json(project_dir / "slide_description.json", {"slides": [s.model_dump() for s in slides]})

    return SlideDescriptionFile(slides=slides)


def run_premise_agent(project_dir: Path, *, model: str | None = None) -> Premise:
    desc_path = project_dir / "slide_description.json"
    descriptions = desc_path.read_text(encoding="utf-8")
    prompt = f"""From these per-slide descriptions of one lecture, infer the overall lecture premise.

Slide descriptions JSON:
{descriptions[:200000]}

Return thesis, scope, learning_objectives, audience, assumed_prior_knowledge."""
    premise = generate_json(prompt, Premise, model=model)
    write_json(project_dir / "premise.json", premise.model_dump())
    return premise


def run_arc_agent(project_dir: Path, *, model: str | None = None) -> Arc:
    premise_text = (project_dir / "premise.json").read_text(encoding="utf-8")
    descriptions = (project_dir / "slide_description.json").read_text(encoding="utf-8")
    prompt = f"""Design a narrative arc for this lecture: how ideas build across slides, in phases.

Premise JSON:
{premise_text}

Slide descriptions JSON:
{descriptions[:200000]}

Return narrative_thread and phases. Each phase has name, slide_indices (1-based), purpose, transitions.
slide_indices must cover all slides exactly once in order (partition the slide range)."""
    arc = generate_json(prompt, Arc, model=model)
    write_json(project_dir / "arc.json", arc.model_dump())
    return arc


def run_narration_agent(project_dir: Path, style_path: Path, *, model: str | None = None) -> SlideDescriptionNarrationFile:
    style = json.loads(style_path.read_text(encoding="utf-8"))
    premise = json.loads((project_dir / "premise.json").read_text(encoding="utf-8"))
    arc = json.loads((project_dir / "arc.json").read_text(encoding="utf-8"))
    desc_data = json.loads((project_dir / "slide_description.json").read_text(encoding="utf-8"))
    slide_list = desc_data.get("slides", [])

    slide_dir = project_dir / "slide_images"
    combined: list[SlideWithNarration] = []
    prior_narrations: list[dict] = []

    for slide in slide_list:
        idx = int(slide["slide_index"])
        png = slide_dir / f"slide_{idx:03d}.png"
        if not png.is_file():
            raise FileNotFoundError(f"Missing {png}")

        prior_json = json.dumps(prior_narrations, ensure_ascii=False, indent=2)
        style_json = json.dumps(style, ensure_ascii=False, indent=2)
        premise_json = json.dumps(premise, ensure_ascii=False, indent=2)
        arc_json = json.dumps(arc, ensure_ascii=False, indent=2)
        all_desc_json = json.dumps(slide_list, ensure_ascii=False, indent=2)

        title_hint = ""
        if idx == 1:
            name = (style.get("instructor_name_or_reference") or "").strip()
            name_clause = (
                f"If a name or identifier is provided in instructor_name_or_reference ({name!r}), use it; "
                "otherwise say something neutral like 'In this session' without inventing a name."
            )
            title_hint = (
                f"This is the TITLE slide (slide 1). Start with a brief self-introduction following the style profile. "
                f"{name_clause} "
                "Then give a short summary of what the lecture will cover (topic-level, not slide-by-slide)."
            )

        prompt = f"""You write spoken lecture narration to match a specific instructor's style.

STYLE PROFILE (JSON):
{style_json}

PREMISE (JSON):
{premise_json}

ARC (JSON):
{arc_json}

ALL SLIDE DESCRIPTIONS (JSON):
{all_desc_json}

PRIOR SLIDE NARRATIONS ONLY (JSON array of {{slide_index, narration}}):
{prior_json}

Now write narration for slide_index {idx} ONLY. Use the attached slide image for grounding.
- Match tone, pacing, fillers level, and framing from the style profile (paraphrase; do not quote long transcript chunks).
- Stay consistent with prior narrations and the arc.
- One continuous script segment suitable for TTS (no stage directions in brackets unless essential).
- Do not read bullet symbols aloud as "bullet"; integrate naturally.

{title_hint}

Return JSON with slide_index {idx} and narration as the full script for this slide."""

        img = Image.open(png).convert("RGB")
        item = generate_json(prompt, NarrationItem, model=model, image=img)
        if item.slide_index != idx:
            item = item.model_copy(update={"slide_index": idx})
        prior_narrations.append({"slide_index": idx, "narration": item.narration})

        sw = SlideWithNarration(
            slide_index=idx,
            title_guess=slide.get("title_guess", ""),
            summary=slide.get("summary", ""),
            bullets=slide.get("bullets") or [],
            visual_notes=slide.get("visual_notes", ""),
            narration=item.narration,
        )
        combined.append(sw)
        out = SlideDescriptionNarrationFile(slides=combined)
        write_json(project_dir / "slide_description_narration.json", out.model_dump())

    return SlideDescriptionNarrationFile(slides=combined)
