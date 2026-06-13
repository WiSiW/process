#!/usr/bin/env python3
"""
Extract pages from a PDF as images.

Usage:
    python pdf_to_images.py <pdf_path> [--output-dir OUT] [--dpi DPI] [--fmt FMT]

Dependencies:
    pip install pymupdf Pillow
"""

import argparse
import os
import sys
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render each PDF page to an image file."
    )
    parser.add_argument("pdf", help="Path to input PDF file.")
    parser.add_argument(
        "-o", "--output-dir",
        default="pdf_images",
        help="Directory for output images (default: pdf_images).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=300,
        help="Rendering resolution in DPI (default: 300).",
    )
    parser.add_argument(
        "--fmt",
        default="png",
        choices=["png", "jpg", "jpeg", "tiff", "bmp"],
        help="Output image format (default: png).",
    )
    parser.add_argument(
        "--prefix",
        default="page",
        help="Output filename prefix (default: page).",
    )
    return parser.parse_args()


def extract_pages(pdf_path: str, output_dir: Path, dpi: int, fmt: str, prefix: str) -> list[Path]:
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    output_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(pdf_path)
    saved: list[Path] = []

    # PyMuPDF matrix: zoom factor = dpi / 72
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)

    fmt = fmt.lower()
    ext = "jpg" if fmt in ("jpg", "jpeg") else fmt

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        pix = page.get_pixmap(matrix=mat)
        img_path = output_dir / f"{prefix}_{page_num + 1:04d}.{ext}"

        # Pillow handles format-specific options (e.g., JPEG quality)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

        save_kwargs: dict = {}
        if fmt in ("jpg", "jpeg"):
            save_kwargs["quality"] = 95
            save_kwargs["optimize"] = True
        elif fmt == "png":
            save_kwargs["compress_level"] = 6

        img.save(img_path, format=fmt.upper() if fmt != "jpg" else "JPEG", **save_kwargs)
        saved.append(img_path)
        print(f"Saved: {img_path}")

    doc.close()
    return saved


def main() -> int:
    args = parse_args()
    try:
        extract_pages(
            args.pdf,
            Path(args.output_dir),
            args.dpi,
            args.fmt,
            args.prefix,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())


# python pdf_to_images.py scan.pdf -o images --dpi 300 --fmt png