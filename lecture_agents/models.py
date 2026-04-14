"""Pydantic schemas for agent JSON outputs."""

from __future__ import annotations

from pydantic import BaseModel, Field


class StyleProfile(BaseModel):
    tone: str = Field(description="Overall vocal/teaching tone")
    pacing: str = Field(description="Speed, pauses, rhythm")
    fillers_and_hedges: str = Field(description="Um, you know, sort of, etc.")
    how_ideas_are_framed: str = Field(description="How the speaker introduces and connects ideas")
    typical_sentence_shape: str = Field(description="Short vs long, questions, lists")
    warmth_formality: str = Field(description="Casual vs formal register")
    emphasis_patterns: str = Field(description="Repetition, stress, signposting")
    instructor_name_or_reference: str = Field(
        default="",
        description="Name or how they refer to themselves, if stated; empty if unknown",
    )
    notes_for_narrator: str = Field(
        default="",
        description="Concrete instructions to mimic this style in scripted narration",
    )


class SlideDescriptionItem(BaseModel):
    slide_index: int
    title_guess: str = ""
    summary: str = ""
    bullets: list[str] = Field(default_factory=list)
    visual_notes: str = ""


class SlideDescriptionFile(BaseModel):
    slides: list[SlideDescriptionItem]


class Premise(BaseModel):
    thesis: str
    scope: str
    learning_objectives: list[str] = Field(default_factory=list)
    audience: str = ""
    assumed_prior_knowledge: str = ""


class ArcPhase(BaseModel):
    name: str
    slide_indices: list[int]
    purpose: str = ""
    transitions: str = ""


class Arc(BaseModel):
    narrative_thread: str
    phases: list[ArcPhase]


class NarrationItem(BaseModel):
    slide_index: int
    narration: str


class SlideWithNarration(BaseModel):
    slide_index: int
    title_guess: str = ""
    summary: str = ""
    bullets: list[str] = Field(default_factory=list)
    visual_notes: str = ""
    narration: str = ""


class SlideDescriptionNarrationFile(BaseModel):
    slides: list[SlideWithNarration]
