"""CLI entry."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lecture_agents.pipeline import STEPS, run_pipeline


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="PDF lecture slides → narrated MP4")
    sub = p.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Run full or partial pipeline")
    run_p.add_argument(
        "--transcript",
        type=Path,
        required=True,
        help="Path to lecture transcript text file",
    )
    run_p.add_argument("--pdf", type=Path, required=True, help="Path to slide deck PDF")
    run_p.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Repository root (default: current working directory)",
    )
    run_p.add_argument(
        "--tts",
        choices=("gemini", "elevenlabs"),
        default="gemini",
        help="TTS provider",
    )
    run_p.add_argument(
        "--skip-style",
        action="store_true",
        help="Skip style agent if style.json already exists (only when running style step)",
    )
    run_p.add_argument(
        "--from-step",
        choices=STEPS,
        default=None,
        help="Resume from this step; requires --project-dir and prior artifacts",
    )
    run_p.add_argument(
        "--project-dir",
        type=Path,
        default=None,
        help="Project folder under projects/ (required for --from-step except style, which can create a new folder)",
    )
    run_p.add_argument(
        "--gemini-model",
        default=None,
        help="Override Gemini model for text/vision agents",
    )

    args = p.parse_args(argv)
    if args.cmd != "run":
        return 2

    repo_root = (args.repo_root or Path.cwd()).resolve()

    try:
        final = run_pipeline(
            repo_root=repo_root,
            transcript_path=args.transcript.resolve(),
            pdf_path=args.pdf.resolve(),
            tts_provider=args.tts,
            skip_style=args.skip_style,
            from_step=args.from_step,
            project_dir=args.project_dir.resolve() if args.project_dir else None,
            gemini_model=args.gemini_model,
        )
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    print(f"Done: {final}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
