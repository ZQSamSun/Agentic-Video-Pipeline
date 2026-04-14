"""Rasterize PDF pages to PNG files."""

from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF


def render_pdf_to_pngs(
    pdf_path: str | Path,
    out_dir: str | Path,
    *,
    dpi: int = 150,
) -> list[Path]:
    """Render each PDF page to slide_NNN.png. Returns paths in order."""
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    doc = fitz.open(pdf_path)
    try:
        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        paths: list[Path] = []
        for i in range(len(doc)):
            page = doc.load_page(i)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            out_path = out_dir / f"slide_{i + 1:03d}.png"
            pix.save(str(out_path))
            paths.append(out_path)
        return paths
    finally:
        doc.close()
