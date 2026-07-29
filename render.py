#!/usr/bin/env python3
"""
md-renderer: Markdown → HTML / DOCX with LaTeX math support.

Usage:
  python3 render.py input.md -o output.html --theme navy
  python3 render.py input.md -o output.docx --theme navy
  python3 render.py input.md -o output --theme mist --format html,docx

Features:
  - $...$ inline math, $$...$$ block math (KaTeX for HTML, OMML for DOCX)
  - Themes: navy (house style), mist (ocean mist), or custom CSS
  - Standalone HTML with inlined CSS/JS (no external dependencies)
  - DOCX via pandoc with reference docx for styling
  - British English friendly (no content modification, just rendering)
"""

import argparse
import os
import sys
import subprocess
import re
from pathlib import Path

# Third-party
import markdown
from jinja2 import Environment, FileSystemLoader

# ===== Paths =====
SCRIPT_DIR = Path(__file__).parent.resolve()
TEMPLATES_DIR = SCRIPT_DIR / "templates"
STYLES_DIR = SCRIPT_DIR / "styles"
KATEX_DIR = SCRIPT_DIR / "assets" / "katex"
REFERENCE_DIR = SCRIPT_DIR / "reference"
DIAGRAM_RENDERER = SCRIPT_DIR / "render_diagrams.js"
ICON_DIR = SCRIPT_DIR / "assets" / "icons"
ICON_INDEX = ICON_DIR / "icon_index.json"

# ===== Markdown extensions =====
MD_EXTENSIONS = [
    "tables",
    "fenced_code",
    "codehilite",
    "toc",
    "nl2br",
    "sane_lists",
    "pymdownx.arithmatex",  # Math support via $...$ and $$...$$
]

MD_EXTENSION_CONFIGS = {
    "pymdownx.arithmatex": {
        "generic": True,  # Output $...$ as-is for KaTeX auto-render
    },
    "codehilite": {
        "css_class": "highlight",
        "guess_lang": True,
    },
}

# ===== Theme mapping =====
THEMES = {
    "navy": "navy.css",
    "mist": "mist.css",
    "sage": "sage.css",
    "lavender": "lavender.css",
    "coral": "coral.css",
}


def read_file(path: Path) -> str:
    """Read a file and return its contents."""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ===== Mermaid diagram support =====

def extract_mermaid_blocks(md_text: str) -> tuple:
    """Extract ```mermaid code blocks from markdown.

    Returns (modified_md_text, diagrams) where:
      - modified_md_text has mermaid blocks replaced with placeholder tokens
      - diagrams is a list of {"id", "code", "placeholder"} dicts

    Placeholders are formatted as: <!--MDIAGRAM:diag_N-->
    For DOCX, they become ![Diagram N](png_path) image references.
    """
    diagrams = []
    counter = [0]  # mutable closure counter

    def replace_mermaid(match):
        idx = counter[0]
        counter[0] += 1
        diag_id = f"diag_{idx}"
        code = match.group(1).strip()
        placeholder = f"<!--MDIAGRAM:{diag_id}-->"
        diagrams.append({
            "id": diag_id,
            "code": code,
            "placeholder": placeholder,
        })
        return placeholder

    # Match ```mermaid ... ``` blocks (non-greedy)
    pattern = r'```mermaid\s*\n(.*?)```'
    modified_md = re.sub(pattern, replace_mermaid, md_text, flags=re.DOTALL)

    return modified_md, diagrams


def render_diagrams(diagrams: list, theme: str, output_dir: Path) -> dict:
    """Render mermaid diagrams via Node.js Puppeteer script.

    Returns dict mapping diag_id → {"svg": str, "png_path": str, "error": str|None}
    """
    if not diagrams:
        return {}

    if not DIAGRAM_RENDERER.exists():
        print("Warning: render_diagrams.js not found, skipping diagram rendering.")
        return {}

    import json
    import tempfile

    # Create temp dir for diagram outputs
    diag_dir = output_dir.parent / f".{output_dir.stem}_diagrams"
    diag_dir.mkdir(parents=True, exist_ok=True)

    # Prepare input for Node script
    node_input = {
        "diagrams": [
            {"id": d["id"], "code": d["code"], "format": "svg+png"}
            for d in diagrams
        ],
        "outputDir": str(diag_dir),
        "theme": theme,
    }

    # Write input to temp file (avoid shell escaping issues with pipe)
    input_file = diag_dir / "_input.json"
    with open(input_file, "w") as f:
        json.dump(node_input, f)

    # Call Node renderer
    try:
        result = subprocess.run(
            ["node", str(DIAGRAM_RENDERER)],
            stdin=open(input_file, "r"),
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            print(f"Warning: Diagram renderer error: {result.stderr[:200]}", file=sys.stderr)
            return {}

        data = json.loads(result.stdout)
        results = {}
        for r in data.get("results", []):
            results[r["id"]] = {
                "svg": r.get("svg"),
                "png_path": r.get("pngPath"),
                "error": r.get("error"),
            }
            if r.get("error"):
                print(f"  ⚠ Diagram {r['id']}: {r['error'][:100]}", file=sys.stderr)

        successful = sum(1 for r in results.values() if not r["error"])
        print(f"   ↳ Rendered {successful}/{len(diagrams)} diagrams via Node.js + Mermaid.js")

        return results

    except subprocess.TimeoutExpired:
        print("Warning: Diagram rendering timed out (60s), skipping diagrams.", file=sys.stderr)
        return {}
    except Exception as e:
        print(f"Warning: Diagram rendering failed: {e}", file=sys.stderr)
        return {}


def inject_diagrams_html(md_text: str, diagrams: list, diag_results: dict) -> str:
    """Replace diagram placeholders in markdown with SVG before HTML conversion.

    We inject the SVG as a raw HTML block (markdown will pass it through).
    """
    for d in diagrams:
        result = diag_results.get(d["id"])
        if result and result.get("svg"):
            svg = result["svg"]
            # Wrap SVG in a figure div for styling
            replacement = f'<div class="mermaid-diagram">{svg}</div>'
            md_text = md_text.replace(d["placeholder"], replacement)
        else:
            # Fallback: show the code block
            md_text = md_text.replace(
                d["placeholder"],
                f"```mermaid\n{d['code']}\n```"
            )
    return md_text


def inject_diagrams_docx(md_text: str, diagrams: list, diag_results: dict) -> str:
    """Replace diagram placeholders in markdown with PNG image references for DOCX."""
    for d in diagrams:
        result = diag_results.get(d["id"])
        if result and result.get("png_path"):
            png_path = result["png_path"]
            # Use markdown image syntax — pandoc will embed the PNG
            md_text = md_text.replace(d["placeholder"], f"![Diagram]({png_path})")
        else:
            # Fallback: show the code as a code block
            md_text = md_text.replace(
                d["placeholder"],
                f"```\n{d['code']}\n```"
            )
    return md_text


# ===== Icon library support =====

# Icon index cache (loaded once)
_icon_index_cache = None


def load_icon_index() -> dict:
    """Load and cache the icon index."""
    global _icon_index_cache
    if _icon_index_cache is not None:
        return _icon_index_cache

    if not ICON_INDEX.exists():
        return {}

    import json
    with open(ICON_INDEX, "r", encoding="utf-8") as f:
        _icon_index_cache = json.load(f)
    return _icon_index_cache


def lookup_icon(name: str) -> Path | None:
    """Look up an icon by name across all categories.

    Search order:
      1. Exact match: "server" → find server.svg in any category
      2. Category-qualified: "infrastructure/server" → specific category
      3. Tag search: "database" matches tags like "db", "sql", etc.

    Returns the Path to the SVG file, or None if not found.
    """
    index = load_icon_index()
    if not index:
        return None

    # Category-qualified lookup: "infrastructure/server"
    if "/" in name:
        cat, icon_name = name.split("/", 1)
        svg_path = ICON_DIR / cat / f"{icon_name}.svg"
        if svg_path.exists():
            return svg_path
        return None

    # Exact name match across all categories
    for cat_name, icons in index.get("categories", {}).items():
        for icon in icons:
            if icon["name"] == name:
                svg_path = ICON_DIR / icon["file"]
                if svg_path.exists():
                    return svg_path

    # Tag search (fallback)
    name_lower = name.lower()
    for cat_name, icons in index.get("categories", {}).items():
        for icon in icons:
            if name_lower in [t.lower() for t in icon.get("tags", [])]:
                svg_path = ICON_DIR / icon["file"]
                if svg_path.exists():
                    return svg_path

    return None


def inject_icons(md_text: str) -> str:
    """Replace {{icon:name}} tokens in markdown with inline SVG.

    Syntax:
      {{icon:server}}           → inline icon (1.2em, inherits color)
      {{icon:cloud|large}}      → large icon (2em)
      {{icon:check|success}}    → icon with semantic color class
      {{icon:infrastructure/database}} → category-qualified lookup

    Semantic color classes: success (green), danger (red), warning (amber),
    info (blue), muted (grey). These map to CSS classes.
    """
    def replace_icon(match):
        icon_spec = match.group(1)

        # Parse icon name and optional modifier
        parts = icon_spec.split("|")
        icon_name = parts[0].strip()
        modifier = parts[1].strip() if len(parts) > 1 else None

        # Look up the icon
        svg_path = lookup_icon(icon_name)
        if not svg_path:
            # Leave the token as-is if icon not found (visible in output)
            return match.group(0)

        # Read the SVG
        svg_content = svg_path.read_text(encoding="utf-8")

        # Determine size class
        size_class = "icon-inline"  # default 1.2em
        if modifier == "large":
            size_class = "icon-large"
        elif modifier == "small":
            size_class = "icon-small"
        elif modifier in ("success", "danger", "warning", "info", "muted"):
            size_class = f"icon-inline icon-{modifier}"
        elif modifier:
            # Custom modifier — use as additional class
            size_class = f"icon-inline icon-{modifier}"

        # Wrap SVG in a span with the class
        return f'<span class="{size_class}">{svg_content}</span>'

    # Match {{icon:name}} or {{icon:name|modifier}}
    pattern = r'\{\{icon:([^}]+)\}\}'
    return re.sub(pattern, replace_icon, md_text)


def inject_icons_docx(md_text: str, output_path: Path) -> str:
    """Replace {{icon:name}} tokens with PNG images for DOCX embedding.

    Uses rsvg-convert to render SVG icons to PNG at 2x DPI.
    PNGs are stored in a temp directory alongside the output.
    """
    import hashlib

    # Create temp dir for icon PNGs
    icon_png_dir = output_path.parent / f".{output_path.stem}_icons"
    icon_png_dir.mkdir(parents=True, exist_ok=True)

    def replace_icon_docx(match):
        icon_spec = match.group(1)
        parts = icon_spec.split("|")
        icon_name = parts[0].strip()
        modifier = parts[1].strip() if len(parts) > 1 else None

        svg_path = lookup_icon(icon_name)
        if not svg_path:
            return match.group(0)  # leave as-is if not found

        # Determine size (pixels at 2x DPI)
        if modifier == "large":
            px_size = 48
        elif modifier == "small":
            px_size = 16
        else:
            px_size = 24

        # Generate PNG filename (hashed to avoid collisions)
        hash_key = hashlib.md5(f"{icon_name}_{px_size}".encode()).hexdigest()[:8]
        png_path = icon_png_dir / f"icon_{icon_name}_{hash_key}.png"

        # Convert SVG to PNG using rsvg-convert
        if not png_path.exists():
            try:
                subprocess.run(
                    ["rsvg-convert", "-w", str(px_size * 2), "-h", str(px_size * 2),
                     "-o", str(png_path), str(svg_path)],
                    capture_output=True, timeout=5,
                )
            except Exception:
                return match.group(0)

        if png_path.exists():
            return f"![icon]({png_path})"
        return match.group(0)

    pattern = r'\{\{icon:([^}]+)\}\}'
    return re.sub(pattern, replace_icon_docx, md_text)


def markdown_to_html(md_text: str) -> str:
    """Convert markdown to HTML with math and table support."""
    md = markdown.Markdown(
        extensions=MD_EXTENSIONS,
        extension_configs=MD_EXTENSION_CONFIGS,
    )
    html = md.convert(md_text)

    # Arithmatex with generic=True wraps math in <span class="arithmatex"> with $...$ inside.
    # We need to unwrap those so KaTeX auto-render can find the $...$ delimiters.
    # Replace <span class="arithmatex">$...$</span> with just $...$
    html = re.sub(
        r'<span class="arithmatex">(\$[^$]+\$)</span>',
        r'\1',
        html,
    )
    # Same for block math $$...$$
    html = re.sub(
        r'<div class="arithmatex">(\$\$[^$]+\$\$)</div>',
        r'\1',
        html,
    )

    # Wrap standalone images (with alt text) in <figure> with <figcaption>
    # Markdown renders block-level images as <p><img alt="caption" src="..." /></p>
    # We convert: <p><img alt="Caption text" src="path" /></p> → <figure><img .../><figcaption>Caption text</figcaption></figure>
    # Only wrap if alt text is non-empty (alt="" is decorative, skip)
    # Inline images within text paragraphs are left as-is (they're not wrapped in <p> alone)
    html = re.sub(
        r'<p>(<img alt="([^"]+)" src="([^"]+)"(?:\s+[^>]*)?/>)</p>',
        r'<figure>\1<figcaption>\2</figcaption></figure>',
        html,
    )

    return html


def render_html(
    md_text: str,
    output_path: Path,
    theme: str = "navy",
    title: str = None,
    print_header: str = None,
) -> None:
    """Render markdown to a standalone HTML file with inlined CSS and KaTeX."""

    # Extract mermaid diagrams and render them
    md_text, diagrams = extract_mermaid_blocks(md_text)
    diag_results = render_diagrams(diagrams, theme, output_path)
    md_text = inject_diagrams_html(md_text, diagrams, diag_results)

    # Inject icons from the icon library
    md_text = inject_icons(md_text)

    # Convert markdown to HTML
    content_html = markdown_to_html(md_text)

    # Extract title from first H1 if not provided
    if not title:
        h1_match = re.search(r"^#\s+(.+)$", md_text, re.MULTILINE)
        title = h1_match.group(1).strip() if h1_match else "Document"

    # Load CSS
    base_css = read_file(STYLES_DIR / "base.css")
    theme_css_name = THEMES.get(theme, f"{theme}.css")
    theme_css_path = STYLES_DIR / theme_css_name
    if not theme_css_path.exists():
        print(f"Warning: Theme '{theme}' not found, using base only.")
        theme_css = ""
    else:
        theme_css = read_file(theme_css_path)

    # Load KaTeX (inline for standalone HTML)
    katex_css = read_file(KATEX_DIR / "katex.min.css")
    katex_js = read_file(KATEX_DIR / "katex.min.js")

    # Load KaTeX auto-render extension
    autorender_path = KATEX_DIR / "contrib" / "auto-render.min.js"
    katex_autorender = read_file(autorender_path) if autorender_path.exists() else ""

    # Render with Jinja2
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)))
    template = env.get_template("base.html")
    html_output = template.render(
        title=title,
        content_html=content_html,
        base_css=base_css,
        theme_css=theme_css,
        katex_css=katex_css,
        katex_js=katex_js,
        katex_autorender=katex_autorender,
        print_header=print_header,
    )

    # Write output
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_output)

    print(f"✅ HTML: {output_path} ({len(html_output):,} bytes)")


def _make_page_field(field_code: str) -> str:
    """Build the OOXML for a Word field (PAGE, NUMPAGES, etc.)."""
    return (
        f'<w:fldSimple xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        f'w:instr="{field_code}"><w:r><w:t>1</w:t></w:r></w:fldSimple>'
    )


def add_docx_header_footer(
    docx_path: Path,
    header_text: str = None,
    footer_text: str = None,
) -> None:
    """Add header and/or footer to a DOCX file using python-docx + raw XML.

    Supports special tokens in footer_text:
      {page}     — current page number (Word PAGE field)
      {numpages} — total page count (Word NUMPAGES field)

    e.g. footer_text="Page {page} of {numpages}" renders as "Page 1 of 5" in Word.
    """
    from docx import Document
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    import lxml.etree as etree

    doc = Document(str(docx_path))
    section = doc.sections[0]

    # --- Header ---
    if header_text:
        header = section.header
        # Clear existing header content
        for para in header.paragraphs:
            para.clear()
        hp = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
        hp.text = header_text
        hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in hp.runs:
            run.font.size = Pt(9)
            run.font.color.rgb = None  # Use theme default
        # Add a bottom border to the header paragraph
        pPr = hp._p.get_or_add_pPr()
        pBdr = OxmlElement('w:pBdr')
        bottom = OxmlElement('w:bottom')
        bottom.set(qn('w:val'), 'single')
        bottom.set(qn('w:sz'), '4')
        bottom.set(qn('w:space'), '1')
        bottom.set(qn('w:color'), 'auto')
        pBdr.append(bottom)
        pPr.append(pBdr)

    # --- Footer ---
    if footer_text:
        footer = section.footer
        # Clear existing footer content
        for para in footer.paragraphs:
            para.clear()
        fp = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Parse footer_text for {page} and {numpages} tokens
        # Build the paragraph with mixed text and field codes
        W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

        # Clear the paragraph completely
        fp.clear()
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Split on tokens and build runs/fields
        parts = re.split(r'(\{page\}|\{numpages\})', footer_text)
        for part in parts:
            if part == '{page}':
                # Insert PAGE field
                fld_xml = (
                    f'<w:fldSimple xmlns:w="{W_NS}" w:instr=" PAGE ">'
                    f'<w:r><w:rPr><w:sz w:val="18"/></w:rPr><w:t>1</w:t></w:r>'
                    f'</w:fldSimple>'
                )
                fld_el = etree.fromstring(fld_xml)
                fp._p.append(fld_el)
            elif part == '{numpages}':
                # Insert NUMPAGES field
                fld_xml = (
                    f'<w:fldSimple xmlns:w="{W_NS}" w:instr=" NUMPAGES ">'
                    f'<w:r><w:rPr><w:sz w:val="18"/></w:rPr><w:t>1</w:t></w:r>'
                    f'</w:fldSimple>'
                )
                fld_el = etree.fromstring(fld_xml)
                fp._p.append(fld_el)
            elif part:
                # Regular text run
                run = fp.add_run(part)
                run.font.size = Pt(9)

    doc.save(str(docx_path))
    extras = []
    if header_text:
        extras.append(f"header='{header_text}'")
    if footer_text:
        extras.append(f"footer='{footer_text}'")
    print(f"   ↳ DOCX header/footer added: {', '.join(extras)}")


def render_docx(
    md_text: str,
    output_path: Path,
    theme: str = "navy",
    reference_docx: Path = None,
    header_text: str = None,
    footer_text: str = None,
) -> None:
    """Render markdown to DOCX via pandoc with reference styling."""

    # Extract mermaid diagrams and render them
    md_text, diagrams = extract_mermaid_blocks(md_text)
    diag_results = render_diagrams(diagrams, theme, output_path)
    md_text = inject_diagrams_docx(md_text, diagrams, diag_results)

    # Inject icons from the icon library (convert to PNG for DOCX)
    md_text = inject_icons_docx(md_text, output_path)

    # Write markdown to a temp file (pandoc needs a file)
    tmp_md = output_path.with_suffix(".tmp.md")
    with open(tmp_md, "w", encoding="utf-8") as f:
        f.write(md_text)

    # Build pandoc command
    cmd = [
        "pandoc",
        str(tmp_md),
        "-o", str(output_path),
        "--mathml",  # MathML for Word equation support
        "--standalone",
    ]

    # Add reference docx if available
    if reference_docx and reference_docx.exists():
        cmd.extend(["--reference-doc", str(reference_docx)])
    else:
        # Try theme-specific reference
        ref_path = REFERENCE_DIR / f"reference-{theme}.docx"
        if ref_path.exists():
            cmd.extend(["--reference-doc", str(ref_path)])
        else:
            print(f"Note: No reference docx for theme '{theme}', using pandoc defaults.")

    # Run pandoc
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        # Add header/footer if requested
        if header_text or footer_text:
            add_docx_header_footer(output_path, header_text, footer_text)
        print(f"✅ DOCX: {output_path} ({output_path.stat().st_size:,} bytes)")
    except subprocess.CalledProcessError as e:
        print(f"❌ Pandoc error: {e.stderr}", file=sys.stderr)
        raise
    finally:
        # Clean up temp file
        tmp_md.unlink(missing_ok=True)


def _resolve_input_files(input_arg: str) -> list:
    """Resolve input argument to a list of markdown files.

    Supports:
      - Single file path
      - Directory path (all .md files, recursively)
      - Glob pattern (*.md, **/*.md)
    """
    import glob as globmod

    p = Path(input_arg)

    # Single file
    if p.is_file():
        return [p.resolve()]

    # Directory — find all .md files recursively
    if p.is_dir():
        files = sorted(p.rglob("*.md"))
        return [f.resolve() for f in files]

    # Glob pattern
    matches = sorted(globmod.glob(input_arg, recursive=True))
    files = [Path(m).resolve() for m in matches if m.endswith(".md") and Path(m).is_file()]
    return files


def _render_single(
    input_path: Path,
    md_text: str,
    output: str,
    output_dir: Path,
    formats: list,
    args,
) -> None:
    """Render a single markdown file to requested formats."""
    is_batch = output_dir is not None

    for fmt in formats:
        if is_batch:
            # In batch mode, output goes to output_dir with same stem
            out_path = output_dir / input_path.stem
        else:
            out_path = Path(output)

        if fmt == "html":
            if not out_path.suffix:
                out_path = out_path.with_suffix(".html")
            if is_batch:
                out_path = output_dir / f"{input_path.stem}.html"
            render_html(
                md_text,
                out_path,
                theme=args.theme,
                title=args.title,
                print_header=args.print_header,
            )

        elif fmt == "docx":
            if not out_path.suffix:
                out_path = out_path.with_suffix(".docx")
            if is_batch:
                out_path = output_dir / f"{input_path.stem}.docx"

            ref_docx = Path(args.reference_docx) if args.reference_docx else None
            render_docx(
                md_text, out_path,
                theme=args.theme,
                reference_docx=ref_docx,
                header_text=args.docx_header,
                footer_text=args.docx_footer,
            )

        else:
            print(f"Warning: Unknown format '{fmt}', skipping.", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="Render Markdown to HTML/DOCX with LaTeX math support."
    )
    parser.add_argument("input", nargs="?", help="Input markdown file, directory, or glob pattern")
    parser.add_argument(
        "-o", "--output", help="Output path (single file mode, without extension for multi-format)"
    )
    parser.add_argument(
        "--output-dir", help="Output directory (batch mode: directory/glob input)"
    )
    parser.add_argument(
        "--format", default="html", help="Output format: html, docx, or html,docx (default: html)"
    )
    parser.add_argument(
        "--theme", default="navy", choices=list(THEMES.keys()) + ["custom"],
        help="Theme name (default: navy)"
    )
    parser.add_argument("--title", help="Document title (default: first H1 in markdown)")
    parser.add_argument("--print-header", help="Header text for print mode (HTML)")
    parser.add_argument("--reference-docx", help="Custom reference docx for pandoc")
    parser.add_argument(
        "--docx-header", help="Header text for DOCX (e.g. author name). "
        "Use {title} for document title."
    )
    parser.add_argument(
        "--docx-footer", help="Footer text for DOCX. "
        "Use {page} for page number, {numpages} for total pages. "
        'e.g. "Page {page} of {numpages}"'
    )

    args = parser.parse_args()

    if not args.input:
        parser.error("Input file, directory, or glob pattern is required.")

    # Resolve input files
    input_files = _resolve_input_files(args.input)

    if not input_files:
        print(f"Error: No markdown files found matching '{args.input}'", file=sys.stderr)
        sys.exit(1)

    # Determine batch vs single mode
    is_batch = len(input_files) > 1 or Path(args.input).is_dir()

    if is_batch:
        if not args.output_dir:
            print("Error: --output-dir is required for batch mode (multiple files or directory).",
                  file=sys.stderr)
            sys.exit(1)
        output_dir = Path(args.output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        output = None
    else:
        if not args.output:
            print("Error: -o/--output is required for single file mode.", file=sys.stderr)
            sys.exit(1)
        output_dir = None
        output = args.output

    # Determine formats
    formats = [f.strip() for f in args.format.split(",")]

    # Process files
    total = len(input_files)
    for i, input_path in enumerate(input_files, 1):
        if is_batch:
            print(f"\n[{i}/{total}] {input_path.name}")

        md_text = read_file(input_path)
        _render_single(input_path, md_text, output, output_dir, formats, args)

    if is_batch:
        print(f"\n✅ Batch complete: {total} file(s) → {output_dir}/")


if __name__ == "__main__":
    main()