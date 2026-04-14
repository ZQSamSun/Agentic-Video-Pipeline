# Agentic Lecture Video Pipeline

This repository turns a lecture slide deck PDF into one narrated MP4:
- one still image per slide
- one narration audio track per slide
- ffmpeg assembly into a single final video

## Required repository structure

```
your-repo/
+-- README.md
+-- style.json
+-- Lecture_17_AI_screenplays.pdf
+-- requirements.txt
+-- run_lecture_pipeline.py
+-- lecture_agents/
+-- projects/
    +-- project_YYYYMMDD_HHMMSS/
        +-- premise.json
        +-- arc.json
        +-- slide_description.json
        +-- slide_description_narration.json
```

`slide_images/`, `audio/`, and final `.mp4` files are generated at runtime and are excluded by `.gitignore`.

## Prerequisites

- Python 3.11+
- `ffmpeg` and `ffprobe` on PATH
- `.env` file with:
  - `GEMINI_API_KEY` (required)
  - optional `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID`

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

Use the required entrypoint:

```bash
python run_lecture_pipeline.py --transcript "path/to/lecture_transcript.txt" --pdf "Lecture_17_AI_screenplays.pdf"
```

Common options:

- `--tts gemini` (default) or `--tts elevenlabs`
- `--skip-style`
- `--from-step style|raster|descriptions|premise|arc|narration|audio|video`
- `--project-dir projects/project_YYYYMMDD_HHMMSS`

## Notes

- The title slide narration is prompted to include a short self-introduction and lecture summary.
- `style.json` is generated from the transcript and reused by narration.
- To keep repo size small, media outputs are not committed.
