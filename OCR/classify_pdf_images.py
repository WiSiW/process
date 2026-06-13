#!/usr/bin/env python3
"""
Classify extracted PDF page images into folders using the PDF outline/TOC.

Categories: cover, copyright, body, appendix, index

Usage:
    python classify_pdf_images.py scan.pdf -i pdf_images -o classified --move
"""

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

import fitz  # PyMuPDF


KEYWORDS = {
    "cover": {"封面", "cover"},
    "copyright": {"版权", "copyright"},
    "appendix": {"附录", "appendix"},
    "index": {"索引", "index"},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Classify PDF page images by TOC/outlines."
    )
    parser.add_argument("pdf", help="Path to input PDF.")
    parser.add_argument(
        "-i", "--images-dir",
        required=True,
        help="Directory containing extracted page images.",
    )
    parser.add_argument(
        "-o", "--output-dir",
        default="classified_images",
        help="Output directory (default: classified_images).",
    )
    parser.add_argument(
        "--copy",
        action="store_true",
        help="Copy instead of move images.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print plan without moving/copying files.",
    )
    return parser.parse_args()


def classify_title(title: str) -> str | None:
    t = title.lower()
    for category, words in KEYWORDS.items():
        if any(word in t for word in words):
            return category
    return None


def build_sections(doc: fitz.Document) -> list[dict]:
    toc = doc.get_toc()
    if not toc:
        return []

    page_count = len(doc)
    sections = []
    for i, item in enumerate(toc):
        _level, title, page = item
        start = max(1, int(page))
        end = page_count
        if i + 1 < len(toc):
            end = max(start, int(toc[i + 1][2]) - 1)
        sections.append({
            "title": title,
            "start": start,
            "end": end,
            "category": classify_title(title),
        })
    return sections


def compute_page_categories(page_count: int, sections: list[dict]) -> dict[int, str]:
    cats: dict[int, str] = {}

    # explicit sections
    for sec in sections:
        if sec["category"]:
            for p in range(sec["start"], sec["end"] + 1):
                if p not in cats:
                    cats[p] = sec["category"]

    if not sections:
        return {p: "body" for p in range(1, page_count + 1)}

    # body boundaries
    body_starts = [
        sec["start"] for sec in sections
        if sec["category"] is None
    ]
    special_starts = {
        cat: min(sec["start"] for sec in sections if sec["category"] == cat)
        for cat in KEYWORDS
        if any(sec["category"] == cat for sec in sections)
    }

    body_start = min(body_starts) if body_starts else (
        max(special_starts["cover"], special_starts.get("copyright", 0)) + 1
        if "cover" in special_starts else 1
    )

    if "appendix" in special_starts and "index" in special_starts:
        body_end = special_starts["appendix"] - 1
    elif "appendix" in special_starts:
        body_end = special_starts["appendix"] - 1
    elif "index" in special_starts:
        body_end = special_starts["index"] - 1
    else:
        body_end = page_count

    # pre-body: cover / copyright
    for p in range(1, body_start):
        if p in cats:
            continue
        if "cover" in special_starts and p <= sections_with(special_starts["cover"], sections)["end"]:
            cats[p] = "cover"
        elif "copyright" in special_starts:
            cats[p] = "copyright"
        else:
            cats[p] = "cover" if "cover" in special_starts else "copyright"

    # body pages
    for p in range(body_start, body_end + 1):
        if p not in cats:
            cats[p] = "body"

    # post-body: appendix / index
    if "appendix" in special_starts and "index" in special_starts:
        idx_start = special_starts["index"]
        for p in range(body_end + 1, page_count + 1):
            if p not in cats:
                cats[p] = "index" if p >= idx_start else "appendix"
    elif "appendix" in special_starts:
        for p in range(body_end + 1, page_count + 1):
            if p not in cats:
                cats[p] = "appendix"
    elif "index" in special_starts:
        for p in range(body_end + 1, page_count + 1):
            if p not in cats:
                cats[p] = "index"
    else:
        for p in range(body_end + 1, page_count + 1):
            if p not in cats:
                cats[p] = "body"

    return cats


def sections_with(start: int, sections: list[dict]) -> dict:
    for sec in sections:
        if sec["start"] == start:
            return sec
    return sections[0]


def collect_images(images_dir: Path) -> list[tuple[Path, int]]:
    pattern = re.compile(r"page_(\d+)\.(?:png|jpe?g|tiff?|bmp)", re.IGNORECASE)
    found: list[tuple[Path, int]] = []
    for path in images_dir.iterdir():
        m = pattern.match(path.name)
        if m:
            found.append((path, int(m.group(1))))
    found.sort(key=lambda x: x[1])
    return found


def main() -> int:
    args = parse_args()
    pdf_path = Path(args.pdf)
    images_dir = Path(args.images_dir)
    output_dir = Path(args.output_dir)

    if not pdf_path.is_file():
        print(f"PDF not found: {pdf_path}", file=sys.stderr)
        return 1
    if not images_dir.is_dir():
        print(f"Images dir not found: {images_dir}", file=sys.stderr)
        return 1

    doc = fitz.open(pdf_path)
    page_count = len(doc)
    sections = build_sections(doc)
    doc.close()

    page_cats = compute_page_categories(page_count, sections)
    images = collect_images(images_dir)

    action = "copy" if args.copy else "move"

    for img_path, page_num in images:
        category = page_cats.get(page_num, "body")
        target_dir = output_dir / category
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / img_path.name

        print(f"{action}: {img_path.name} -> {category}/")
        if not args.dry_run:
            if args.copy:
                shutil.copy2(img_path, target)
            else:
                shutil.move(str(img_path), str(target))

    print(f"\nDone. {len(images)} images classified into {output_dir}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#   

# Options:
# - -i images dir
# - -o output dir
# - --copy keep originals
# - --dry-run preview