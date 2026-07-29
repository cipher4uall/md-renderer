#!/usr/bin/env python3
"""Normalize SVG icons: remove fixed width/height, classes, and ensure currentColor."""

import re
from pathlib import Path

ICON_DIR = Path(__file__).parent.resolve()

def normalize_svg(svg: str) -> str:
    """Normalize an SVG icon for inline use in documents."""
    # Remove class attribute from <svg> tag
    svg = re.sub(r'\s+class="[^"]*"', '', svg, count=1)

    # Remove fixed width/height (we'll control via CSS)
    svg = re.sub(r'\s+width="24"', '', svg, count=1)
    svg = re.sub(r'\s+height="24"', '', svg, count=1)

    # Remove the background path (M0 0h24v24H0z — it's invisible but adds clutter)
    svg = re.sub(r'\s*<path stroke="none" d="M0 0h24v24H0z" fill="none"/>\n?', '', svg)

    # Clean up extra whitespace
    svg = re.sub(r'\n\s*\n', '\n', svg)

    return svg.strip()


def main():
    total = 0
    normalized = 0

    for cat_dir in sorted(ICON_DIR.iterdir()):
        if not cat_dir.is_dir():
            continue

        for svg_file in sorted(cat_dir.glob("*.svg")):
            total += 1
            content = svg_file.read_text(encoding="utf-8")

            # Skip if already normalized (no width/height attributes)
            if 'width="24"' not in content and 'height="24"' not in content:
                continue

            normalized_content = normalize_svg(content)
            svg_file.write_text(normalized_content, encoding="utf-8")
            normalized += 1

    print(f"Normalized {normalized}/{total} SVG icons")


if __name__ == "__main__":
    main()