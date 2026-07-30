#!/usr/bin/env python3
"""
md-renderer v4.0: Markdown → HTML / DOCX with document-type profiles.

Usage:
  python3 render.py input.md -o output --theme navy
  python3 render.py input.md -o output --doctype report --format html,docx
  python3 render.py input.md -o output --config my-config.yaml
  python3 render.py ./docs --output-dir ./build --doctype report --format html

Features:
  - Document types: letter, memo, report, case-study, financial-projection,
    math-paper, acm-paper, spreadsheet, presentation
  - YAML config files for reusable configurations
  - $...$ inline math, $$...$$ block math (KaTeX for HTML, OMML for DOCX)
  - Mermaid diagram rendering (SVG for HTML, PNG for DOCX)
  - Icon library {{icon:name}} (173 Tabler icons)
  - Themes: navy, mist, sage, lavender, coral, or custom CSS
  - Standalone HTML with inlined CSS/JS (no external dependencies)
  - DOCX via pandoc with reference docx for styling
  - Security: SVG sanitization, path traversal prevention, file size limits

Security (VAPT v4.0):
  - sanitize_svg(): strips <script>, on* handlers, <foreignObject> from SVGs
  - validate_identifier(): blocks path traversal in icon lookups
  - sanitize_text(): strips control chars from header/footer text
  - File size limit (configurable, default 10MB)
  - utf-8-sig encoding for BOM handling
  - Resolved tool paths via shutil.which()
"""

import argparse
import os
import re
import sys
import subprocess
import tempfile
import shutil
import hashlib
from pathlib import Path
from datetime import date

# Third-party
import yaml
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
PROFILES_DIR = SCRIPT_DIR / "profiles"
CONFIG_DEFAULT = SCRIPT_DIR / "config.default.yaml"

# ===== Security: resolve tool paths once =====
NODE_BIN = shutil.which("node")
PANDOC_BIN = shutil.which("pandoc")
RSVG_BIN = shutil.which("rsvg-convert")

# ===== Theme mapping =====
THEMES = {
    "navy": "navy.css",
    "mist": "mist.css",
    "sage": "sage.css",
    "lavender": "lavender.css",
    "coral": "coral.css",
}

# ===== Document types =====
DOCTYPES = {
    "letter", "memo", "report", "case-study", "financial-projection",
    "math-paper", "acm-paper", "spreadsheet", "presentation",
}

# Doctype → CSS file mapping
DOCTYPE_CSS = {
    "letter": "doctype-letter.css",
    "memo": "doctype-memo.css",
    "report": "doctype-report.css",
    "case-study": "doctype-case-study.css",
    "financial-projection": "doctype-financial-projection.css",
    "math-paper": "doctype-math-paper.css",
    "acm-paper": "doctype-acm-paper.css",
    "spreadsheet": "doctype-spreadsheet.css",
    "presentation": "doctype-presentation.css",
}

# ===== Markdown extensions =====
MD_EXTENSIONS = [
    "tables",
    "fenced_code",
    "codehilite",
    "toc",
    "nl2br",
    "sane_lists",
    "pymdownx.arithmatex",
    "pymdownx.tasklist",
    "pymdownx.tilde",
    "pymdownx.mark",
    "pymdownx.keys",
]

MD_EXTENSION_CONFIGS = {
    "pymdownx.arithmatex": {"generic": True},
    "codehilite": {"css_class": "highlight", "guess_lang": True},
    "toc": {"toc_depth": "2-4"},
}


# ======================================================================
# SECURITY FUNCTIONS (VAPT fixes)
# ======================================================================

def sanitize_svg(svg: str) -> str:
    """Strip dangerous elements and attributes from SVG content.

    Removes:
      - <script> tags and their content
      - on* event handler attributes (onclick, onload, etc.)
      - <foreignObject> elements (can embed arbitrary HTML)
      - javascript: URLs in href/xlink:href attributes
    """
    if not svg:
        return svg

    # Remove <script>...</script> blocks
    svg = re.sub(r'<script\b[^>]*>.*?</script\s*>', '', svg, flags=re.DOTALL | re.IGNORECASE)

    # Remove <foreignObject>...</foreignObject> blocks
    svg = re.sub(r'<foreignObject\b[^>]*>.*?</foreignObject\s*>', '',
                 svg, flags=re.DOTALL | re.IGNORECASE)

    # Remove event handler attributes (on*)
    svg = re.sub(r'\s+on\w+\s*=\s*"[^"]*"', '', svg, flags=re.IGNORECASE)
    svg = re.sub(r"\s+on\w+\s*=\s*'[^']*'", '', svg, flags=re.IGNORECASE)
    svg = re.sub(r'\s+on\w+\s*=\s*[^\s>]+', '', svg, flags=re.IGNORECASE)

    # Remove javascript: URLs
    svg = re.sub(r'href\s*=\s*["\']javascript:[^"\']*["\']', 'href="#"', svg, flags=re.IGNORECASE)
    svg = re.sub(r'xlink:href\s*=\s*["\']javascript:[^"\']*["\']', 'xlink:href="#"',
                 svg, flags=re.IGNORECASE)

    # Remove data: URLs that could contain script
    svg = re.sub(r'href\s*=\s*["\']data:[^"\']*["\']', 'href="#"', svg, flags=re.IGNORECASE)
    svg = re.sub(r'xlink:href\s*=\s*["\']data:[^"\']*["\']', 'xlink:href="#"',
                 svg, flags=re.IGNORECASE)

    return svg


def validate_identifier(name: str) -> bool:
    """Validate that an identifier is safe for filesystem path construction.

    Rejects: path traversal (..), absolute paths, null bytes, spaces, special chars.
    Accepts: alphanumeric, hyphens, underscores, forward slash (for category/name).
    """
    if not name:
        return False
    if '\x00' in name:
        return False
    if '..' in name:
        return False
    if name.startswith('/'):
        return False
    # Allow category/iconname pattern: letters, digits, hyphens, underscores, slashes
    if not re.match(r'^[a-zA-Z0-9/_\-]+$', name):
        return False
    return True


def sanitize_text(text: str, max_length: int = 500) -> str:
    """Strip control characters and limit length for safe text insertion.

    Used for header/footer text that goes into DOCX XML.
    """
    if not text:
        return text
    # Strip control characters (except tab, newline)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    # Limit length
    if len(text) > max_length:
        text = text[:max_length]
    return text


def read_file(path: Path, max_size_mb: int = 10) -> str:
    """Read a file with size limit and BOM handling."""
    file_size = path.stat().st_size
    max_bytes = max_size_mb * 1024 * 1024
    if file_size > max_bytes:
        raise ValueError(
            f"File too large: {path} ({file_size:,} bytes > {max_size_mb}MB limit)"
        )
    with open(path, "r", encoding="utf-8-sig") as f:
        return f.read()


# ======================================================================
# YAML FRONTMATTER PARSING
# ======================================================================

def parse_frontmatter(md_text: str) -> tuple:
    """Extract YAML frontmatter from markdown.

    Returns (frontmatter_dict, body_text).
    Frontmatter is delimited by --- at the start of the file.
    """
    frontmatter = {}
    body = md_text

    # Match --- at start, then YAML, then --- closing
    fm_pattern = r'^---\s*\n(.*?)\n---\s*\n'
    match = re.match(fm_pattern, md_text, re.DOTALL)
    if match:
        try:
            frontmatter = yaml.safe_load(match.group(1)) or {}
            if not isinstance(frontmatter, dict):
                frontmatter = {}
            body = md_text[match.end():]
        except yaml.YAMLError:
            # If YAML parsing fails, treat as regular markdown
            pass

    return frontmatter, body


# ======================================================================
# CONFIG SYSTEM
# ======================================================================

def load_config(config_path: Path = None) -> dict:
    """Load configuration from YAML file, merged with defaults."""
    # Load defaults
    defaults = {}
    if CONFIG_DEFAULT.exists():
        with open(CONFIG_DEFAULT, "r") as f:
            defaults = yaml.safe_load(f) or {}

    # Load user config
    user_config = {}
    if config_path and Path(config_path).exists():
        with open(config_path, "r") as f:
            user_config = yaml.safe_load(f) or {}

    # Merge: user overrides defaults
    merged = {**defaults, **user_config}
    return merged


def load_doctype_profile(doctype: str) -> dict:
    """Load a document type profile from profiles/ directory."""
    if not doctype:
        return {}
    profile_path = PROFILES_DIR / f"{doctype}.yaml"
    if not profile_path.exists():
        return {}
    with open(profile_path, "r") as f:
        return yaml.safe_load(f) or {}


def build_config(args) -> dict:
    """Build final config from: defaults → profile → config file → CLI args.

    Priority (highest wins): CLI args > config file > doctype profile > defaults
    """
    config = {}

    # 1. Load doctype profile if specified
    if hasattr(args, 'doctype') and args.doctype:
        config.update(load_doctype_profile(args.doctype))

    # 2. Load config file if specified
    if hasattr(args, 'config') and args.config:
        file_config = load_config(Path(args.config))
        config.update(file_config)
        # If config file specifies a doctype we haven't loaded yet
        if 'doctype' in file_config and not (hasattr(args, 'doctype') and args.doctype):
            config.update(load_doctype_profile(file_config['doctype']))

    # 3. CLI args override everything
    cli_fields = [
        'input', 'output', 'output_dir', 'format', 'theme', 'title',
        'print_header', 'reference_docx', 'docx_header', 'docx_footer',
        'doctype', 'author', 'date', 'lang', 'body_font', 'heading_font',
        'body_size', 'body_line_height', 'page_size', 'page_margin',
        'page_max_width', 'page_bg', 'css', 'no_katex', 'no_mermaid',
        'no_icons', 'toc', 'toc_depth', 'number_sections', 'config',
        'max_file_size_mb',
    ]
    for field in cli_fields:
        val = getattr(args, field, None)
        if val is not None:
            config[field] = val

    # Ensure required defaults
    config.setdefault('format', 'html')
    config.setdefault('theme', 'navy')
    config.setdefault('lang', 'en-GB')
    config.setdefault('max_file_size_mb', 10)

    return config


# ======================================================================
# MERMAID DIAGRAM SUPPORT
# ======================================================================

def extract_mermaid_blocks(md_text: str) -> tuple:
    """Extract ```mermaid code blocks from markdown.

    Returns (modified_md_text, diagrams) where:
      - modified_md_text has mermaid blocks replaced with placeholder tokens
      - diagrams is a list of {"id", "code", "placeholder"} dicts
    """
    diagrams = []
    counter = [0]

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
        print("Warning: render_diagrams.js not found, skipping diagram rendering.",
              file=sys.stderr)
        return {}

    if not NODE_BIN:
        print("Warning: Node.js not found, skipping diagram rendering.", file=sys.stderr)
        return {}

    import json

    diag_dir = output_dir.parent / f".{output_dir.stem}_diagrams"
    diag_dir.mkdir(parents=True, exist_ok=True)

    node_input = {
        "diagrams": [
            {"id": d["id"], "code": d["code"], "format": "svg+png"}
            for d in diagrams
        ],
        "outputDir": str(diag_dir),
        "theme": theme,
    }

    input_file = diag_dir / "_input.json"
    with open(input_file, "w") as f:
        json.dump(node_input, f)

    try:
        result = subprocess.run(
            [NODE_BIN, str(DIAGRAM_RENDERER)],
            stdin=open(input_file, "r"),
            capture_output=True,
            text=True,
            timeout=60,
        )

        if result.returncode != 0:
            print(f"Warning: Diagram renderer error: {result.stderr[:200]}",
                  file=sys.stderr)
            return {}

        data = json.loads(result.stdout)
        results = {}
        for r in data.get("results", []):
            # Sanitize SVG output (VAPT V4)
            svg = r.get("svg")
            if svg:
                svg = sanitize_svg(svg)
            results[r["id"]] = {
                "svg": svg,
                "png_path": r.get("pngPath"),
                "error": r.get("error"),
            }
            if r.get("error"):
                print(f"  ⚠ Diagram {r['id']}: {r['error'][:100]}", file=sys.stderr)

        successful = sum(1 for r in results.values() if not r["error"])
        print(f"   ↳ Rendered {successful}/{len(diagrams)} diagrams via Node.js + Mermaid.js")

        return results

    except subprocess.TimeoutExpired:
        print("Warning: Diagram rendering timed out (60s), skipping diagrams.",
              file=sys.stderr)
        return {}
    except Exception as e:
        print(f"Warning: Diagram rendering failed: {e}", file=sys.stderr)
        return {}


def inject_diagrams_html(md_text: str, diagrams: list, diag_results: dict) -> str:
    """Replace diagram placeholders with sanitized SVG."""
    for d in diagrams:
        result = diag_results.get(d["id"])
        if result and result.get("svg"):
            svg = result["svg"]  # Already sanitized in render_diagrams
            replacement = f'<div class="mermaid-diagram">{svg}</div>'
            md_text = md_text.replace(d["placeholder"], replacement)
        else:
            md_text = md_text.replace(
                d["placeholder"],
                f"```mermaid\n{d['code']}\n```"
            )
    return md_text


def inject_diagrams_docx(md_text: str, diagrams: list, diag_results: dict) -> str:
    """Replace diagram placeholders with PNG image references for DOCX."""
    for d in diagrams:
        result = diag_results.get(d["id"])
        if result and result.get("png_path"):
            png_path = result["png_path"]
            md_text = md_text.replace(d["placeholder"], f"![Diagram]({png_path})")
        else:
            md_text = md_text.replace(
                d["placeholder"],
                f"```\n{d['code']}\n```"
            )
    return md_text


# ======================================================================
# ICON LIBRARY SUPPORT
# ======================================================================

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
    """Look up an icon by name. Validates against path traversal (VAPT V2)."""
    if not validate_identifier(name):
        return None

    index = load_icon_index()
    if not index:
        return {}

    # Category-qualified lookup: "infrastructure/server"
    if "/" in name:
        parts = name.split("/", 1)
        cat, icon_name = parts[0], parts[1]
        # Re-validate each part
        if not validate_identifier(cat) or not validate_identifier(icon_name):
            return None
        svg_path = ICON_DIR / cat / f"{icon_name}.svg"
        # Ensure resolved path is still within ICON_DIR
        try:
            svg_path.resolve().relative_to(ICON_DIR.resolve())
        except ValueError:
            return None
        if svg_path.exists():
            return svg_path
        return None

    # Exact name match across all categories
    for cat_name, icons in index.get("categories", {}).items():
        for icon in icons:
            if icon["name"] == name:
                svg_path = ICON_DIR / icon["file"]
                try:
                    svg_path.resolve().relative_to(ICON_DIR.resolve())
                except ValueError:
                    continue
                if svg_path.exists():
                    return svg_path

    # Tag search (fallback)
    name_lower = name.lower()
    for cat_name, icons in index.get("categories", {}).items():
        for icon in icons:
            if name_lower in [t.lower() for t in icon.get("tags", [])]:
                svg_path = ICON_DIR / icon["file"]
                try:
                    svg_path.resolve().relative_to(ICON_DIR.resolve())
                except ValueError:
                    continue
                if svg_path.exists():
                    return svg_path

    return None


def inject_icons(md_text: str) -> str:
    """Replace {{icon:name}} tokens with sanitized inline SVG (VAPT V1)."""
    def replace_icon(match):
        icon_spec = match.group(1)
        parts = icon_spec.split("|")
        icon_name = parts[0].strip()
        modifier = parts[1].strip() if len(parts) > 1 else None

        svg_path = lookup_icon(icon_name)
        if not svg_path:
            return match.group(0)

        svg_content = svg_path.read_text(encoding="utf-8")
        # Sanitize SVG (VAPT V1)
        svg_content = sanitize_svg(svg_content)

        size_class = "icon-inline"
        if modifier == "large":
            size_class = "icon-large"
        elif modifier == "small":
            size_class = "icon-small"
        elif modifier in ("success", "danger", "warning", "info", "muted"):
            size_class = f"icon-inline icon-{modifier}"
        elif modifier:
            size_class = f"icon-inline icon-{modifier}"

        return f'<span class="{size_class}">{svg_content}</span>'

    pattern = r'\{\{icon:([^}]+)\}\}'
    return re.sub(pattern, replace_icon, md_text)


def inject_icons_docx(md_text: str, output_path: Path) -> str:
    """Replace {{icon:name}} tokens with PNG images for DOCX embedding."""
    icon_png_dir = output_path.parent / f".{output_path.stem}_icons"
    icon_png_dir.mkdir(parents=True, exist_ok=True)

    def replace_icon_docx(match):
        icon_spec = match.group(1)
        parts = icon_spec.split("|")
        icon_name = parts[0].strip()
        modifier = parts[1].strip() if len(parts) > 1 else None

        svg_path = lookup_icon(icon_name)
        if not svg_path:
            return match.group(0)

        if modifier == "large":
            px_size = 48
        elif modifier == "small":
            px_size = 16
        else:
            px_size = 24

        hash_key = hashlib.md5(f"{icon_name}_{px_size}".encode()).hexdigest()[:8]
        png_path = icon_png_dir / f"icon_{icon_name}_{hash_key}.png"

        if not png_path.exists():
            if not RSVG_BIN:
                return match.group(0)
            try:
                subprocess.run(
                    [RSVG_BIN, "-w", str(px_size * 2), "-h", str(px_size * 2),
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


# ======================================================================
# MARKDOWN PROCESSING
# ======================================================================

def markdown_to_html(md_text: str, config: dict = None) -> str:
    """Convert markdown to HTML with math and table support."""
    config = config or {}

    # Build extensions list based on config
    extensions = list(MD_EXTENSIONS)
    extension_configs = dict(MD_EXTENSION_CONFIGS)

    # TOC depth from config
    toc_depth = config.get("toc_depth", 3)
    extension_configs["toc"] = {"toc_depth": f"2-{toc_depth + 1}"}

    md = markdown.Markdown(
        extensions=extensions,
        extension_configs=extension_configs,
    )
    html = md.convert(md_text)

    # Arithmatex with generic=True outputs:
    #   inline:  <span class="arithmatex">\(...\)</span>
    #   block:   <div class="arithmatex">\[...\]</div>
    # KaTeX auto-render handles both \(...\) and \[...\] delimiters,
    # so we just unwrap the arithmatex wrapper for cleaner HTML.
    html = re.sub(
        r'<span class="arithmatex">(\\\(.*?\\\))</span>',
        r'\1',
        html,
    )
    html = re.sub(
        r'<div class="arithmatex">(\\\[.*?\\\])</div>',
        r'\1',
        html,
    )

    # Wrap standalone images in <figure> with <figcaption>
    html = re.sub(
        r'<p>(<img alt="([^"]+)" src="([^"]+)"(?:\s+[^>]*)?/>)</p>',
        r'<figure>\1<figcaption>\2</figcaption></figure>',
        html,
    )

    return html


def number_sections(md_text: str) -> str:
    """Auto-number ## and ### headings (not # which is the document title)."""
    counters = [0, 0, 0, 0]  # h2, h3, h4, h5

    def number_heading(match):
        level = int(match.group(1))
        title = match.group(2).strip()
        if level == 1:
            return match.group(0)  # Don't number H1

        idx = level - 2
        if idx < 0 or idx >= len(counters):
            return match.group(0)

        counters[idx] += 1
        # Reset deeper counters
        for i in range(idx + 1, len(counters)):
            counters[i] = 0

        number = ".".join(str(counters[i]) for i in range(idx + 1) if counters[i] > 0 or i == 0)
        # Simpler: just join up to current level
        parts = []
        for i in range(idx + 1):
            parts.append(str(counters[i]))
        number = ".".join(parts)

        return f"{'#' * level} {number}. {title}"

    return re.sub(r'^(#{2,4})\s+(.+)$', lambda m: number_heading(
        re.match(r'#({1})\s+(.+)', m.group(0).lstrip('#') and m.group(0) or m.group(0)),
        md_text,
    ), md_text, flags=re.MULTILINE)


def number_sections_v2(md_text: str) -> str:
    """Auto-number ## and ### headings. Cleaner implementation."""
    counters = [0, 0, 0]  # for h2, h3, h4

    lines = md_text.split('\n')
    result = []
    in_code_block = False

    for line in lines:
        # Track code blocks — don't number inside them
        stripped = line.strip()
        if stripped.startswith('```'):
            in_code_block = not in_code_block

        if in_code_block:
            result.append(line)
            continue

        # Match headings h2-h4
        match = re.match(r'^(#{2,4})\s+(.+)$', line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()

            # Check if already numbered (e.g. "1.2 Title")
            if re.match(r'^\d+(\.\d+)*\.\s', title):
                result.append(line)
                continue

            idx = level - 2
            counters[idx] += 1
            for i in range(idx + 1, len(counters)):
                counters[i] = 0

            parts = [str(counters[i]) for i in range(idx + 1)]
            number = ".".join(parts)

            result.append(f"{'#' * level} {number}. {title}")
        else:
            result.append(line)

    return '\n'.join(result)


def split_slides(md_text: str) -> str:
    """Convert markdown for presentation: each H1/H2 becomes a slide boundary.

    Wraps content in <div class="slide"> blocks.
    First H1 becomes title-slide.
    """
    lines = md_text.split('\n')
    result = []
    in_slide = False
    slide_num = 0
    in_code_block = False

    for i, line in enumerate(lines):
        stripped = line.strip()

        # Track code blocks
        if stripped.startswith('```'):
            in_code_block = not in_code_block

        # Only split on H1/H2 outside code blocks
        if not in_code_block and re.match(r'^#{1,2}\s+', stripped):
            if in_slide:
                result.append('</div>')
                in_slide = False

            slide_num += 1
            if slide_num == 1 and re.match(r'^#\s+', stripped):
                result.append('<div class="slide title-slide">')
            else:
                result.append(f'<div class="slide">')
            result.append(f'<div class="slide-number">{slide_num}</div>')
            in_slide = True

        result.append(line)

    if in_slide:
        result.append('</div>')

    return '\n'.join(result)


# ======================================================================
# RENDER: HTML
# ======================================================================

def render_html(
    md_text: str,
    output_path: Path,
    config: dict,
    frontmatter: dict,
) -> None:
    """Render markdown to a standalone HTML file with inlined CSS and KaTeX."""
    theme = config.get("theme", "navy")
    no_katex = config.get("no_katex", False)
    no_mermaid = config.get("no_mermaid", False)
    no_icons = config.get("no_icons", False)
    doctype = config.get("doctype")

    # Extract title
    title = config.get("title") or frontmatter.get("title")
    if not title:
        h1_match = re.search(r"^#\s+(.+)$", md_text, re.MULTILINE)
        title = h1_match.group(1).strip() if h1_match else "Document"

    # Section numbering
    if config.get("number_sections"):
        md_text = number_sections_v2(md_text)

    # Diagram extraction and rendering
    if not no_mermaid:
        md_text, diagrams = extract_mermaid_blocks(md_text)
        diag_results = render_diagrams(diagrams, theme, output_path)
        md_text = inject_diagrams_html(md_text, diagrams, diag_results)
    else:
        diag_results = {}

    # Icon injection
    if not no_icons:
        md_text = inject_icons(md_text)

    # Presentation slide mode
    if doctype == "presentation" or config.get("slide_mode"):
        md_text = split_slides(md_text)

    # Convert markdown to HTML
    content_html = markdown_to_html(md_text, config)

    # Load CSS
    base_css = read_file(STYLES_DIR / "base.css")

    # Theme CSS
    theme_css = ""
    theme_css_name = THEMES.get(theme, f"{theme}.css")
    theme_css_path = STYLES_DIR / theme_css_name
    if theme_css_path.exists():
        theme_css = read_file(theme_css_path)
    elif theme not in THEMES:
        # Try as custom CSS file path
        custom_path = Path(theme)
        if custom_path.exists():
            theme_css = read_file(custom_path)

    # Doctype CSS
    doctype_css = ""
    if doctype and doctype in DOCTYPE_CSS:
        dt_css_path = STYLES_DIR / DOCTYPE_CSS[doctype]
        if dt_css_path.exists():
            doctype_css = read_file(dt_css_path)

    # Custom CSS from config
    custom_css = ""
    css_cfg = config.get("css")
    if css_cfg:
        css_path = Path(css_cfg)
        if css_path.exists():
            custom_css = read_file(css_path)
        else:
            custom_css = str(css_cfg)  # treat as inline CSS string

    # Load KaTeX
    katex_css = katex_js = katex_autorender = ""
    if not no_katex:
        katex_css = read_file(KATEX_DIR / "katex.min.css")
        katex_js = read_file(KATEX_DIR / "katex.min.js")
        ar_path = KATEX_DIR / "contrib" / "auto-render.min.js"
        katex_autorender = read_file(ar_path) if ar_path.exists() else ""

    # Merge frontmatter with config for template variables
    template_vars = {**config}
    template_vars.update(frontmatter)
    template_vars.update({
        "title": title,
        "content_html": content_html,
        "base_css": base_css,
        "theme_css": theme_css,
        "doctype_css": doctype_css,
        "custom_css": custom_css,
        "katex_css": katex_css,
        "katex_js": katex_js,
        "katex_autorender": katex_autorender,
        "no_katex": no_katex,
        "doctype": doctype,
        "lang": config.get("lang", "en-GB"),
        "page_size": config.get("page_size", "A4"),
        "page_landscape": config.get("page_landscape", False),
        "body_font": config.get("body_font"),
        "heading_font": config.get("heading_font"),
        "body_size": config.get("body_size"),
        "body_line_height": config.get("body_line_height"),
        "page_max_width": config.get("page_max_width"),
        "page_margin": config.get("page_margin"),
        "page_bg": config.get("page_bg"),
        "print_header": config.get("print_header"),
    })

    # Render with Jinja2
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)
    template = env.get_template("base.html")
    html_output = template.render(**template_vars)

    # Write output
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_output)

    print(f"✅ HTML: {output_path} ({len(html_output):,} bytes)")


# ======================================================================
# RENDER: DOCX
# ======================================================================

def _make_page_field(field_code: str) -> str:
    """Build the OOXML for a Word field (PAGE, NUMPAGES, etc.)."""
    W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    return (
        f'<w:fldSimple xmlns:w="{W_NS}" w:instr="{field_code}">'
        f'<w:r><w:t>1</w:t></w:r></w:fldSimple>'
    )


def add_docx_header_footer(
    docx_path: Path,
    header_text: str = None,
    footer_text: str = None,
) -> None:
    """Add header and/or footer to a DOCX file."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    import lxml.etree as etree

    # Sanitize text (VAPT V3)
    if header_text:
        header_text = sanitize_text(header_text)
    if footer_text:
        footer_text = sanitize_text(footer_text)

    doc = Document(str(docx_path))
    section = doc.sections[0]

    if header_text:
        header = section.header
        for para in header.paragraphs:
            para.clear()
        hp = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
        hp.text = header_text
        hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in hp.runs:
            run.font.size = Pt(9)
            run.font.color.rgb = None
        pPr = hp._p.get_or_add_pPr()
        pBdr = OxmlElement('w:pBdr')
        bottom = OxmlElement('w:bottom')
        bottom.set(qn('w:val'), 'single')
        bottom.set(qn('w:sz'), '4')
        bottom.set(qn('w:space'), '1')
        bottom.set(qn('w:color'), 'auto')
        pBdr.append(bottom)
        pPr.append(pBdr)

    if footer_text:
        footer = section.footer
        for para in footer.paragraphs:
            para.clear()
        fp = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        fp.clear()
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER

        W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
        parts = re.split(r'(\{page\}|\{numpages\}|\{title\})', footer_text)
        for part in parts:
            if part == '{page}':
                fld_xml = (
                    f'<w:fldSimple xmlns:w="{W_NS}" w:instr=" PAGE ">'
                    f'<w:r><w:rPr><w:sz w:val="18"/></w:rPr><w:t>1</w:t></w:r>'
                    f'</w:fldSimple>'
                )
                fp._p.append(etree.fromstring(fld_xml))
            elif part == '{numpages}':
                fld_xml = (
                    f'<w:fldSimple xmlns:w="{W_NS}" w:instr=" NUMPAGES ">'
                    f'<w:r><w:rPr><w:sz w:val="18"/></w:rPr><w:t>1</w:t></w:r>'
                    f'</w:fldSimple>'
                )
                fp._p.append(etree.fromstring(fld_xml))
            elif part == '{title}':
                # Replace with document title (from first paragraph)
                title_text = doc.paragraphs[0].text if doc.paragraphs else "Document"
                run = fp.add_run(sanitize_text(title_text))
                run.font.size = Pt(9)
            elif part:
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
    config: dict,
    frontmatter: dict,
) -> None:
    """Render markdown to DOCX via pandoc with reference styling."""
    theme = config.get("theme", "navy")
    no_mermaid = config.get("no_mermaid", False)
    no_icons = config.get("no_icons", False)

    # Section numbering
    if config.get("number_sections"):
        md_text = number_sections_v2(md_text)

    # Diagram support
    if not no_mermaid:
        md_text, diagrams = extract_mermaid_blocks(md_text)
        diag_results = render_diagrams(diagrams, theme, output_path)
        md_text = inject_diagrams_docx(md_text, diagrams, diag_results)
    else:
        diag_results = {}

    # Icon support
    if not no_icons:
        md_text = inject_icons_docx(md_text, output_path)

    # Write markdown to a secure temp file (VAPT V5)
    fd, tmp_path = tempfile.mkstemp(suffix=".md", prefix="mdrender_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(md_text)

        if not PANDOC_BIN:
            print("❌ Pandoc not found. Install: brew install pandoc", file=sys.stderr)
            sys.exit(1)

        cmd = [
            PANDOC_BIN,
            tmp_path,
            "-o", str(output_path),
            "--mathml",
            "--standalone",
        ]

        # Reference docx
        ref_docx = config.get("reference_docx")
        if ref_docx and Path(ref_docx).exists():
            cmd.extend(["--reference-doc", str(ref_docx)])
        else:
            ref_path = REFERENCE_DIR / f"reference-{theme}.docx"
            if ref_path.exists():
                cmd.extend(["--reference-doc", str(ref_path)])

        # TOC
        if config.get("toc"):
            cmd.extend(["--toc", f"--toc-depth={config.get('toc_depth', 3)}"])

        # Number sections
        if config.get("number_sections"):
            cmd.append("--number-sections")

        try:
            subprocess.run(cmd, capture_output=True, text=True, check=True)

            # Header/footer
            header_text = config.get("docx_header")
            footer_text = config.get("docx_footer")
            if header_text or footer_text:
                # Resolve {title} in header
                title = config.get("title") or frontmatter.get("title") or "Document"
                if header_text:
                    header_text = header_text.replace("{title}", title)
                if footer_text:
                    footer_text = footer_text.replace("{title}", title)
                add_docx_header_footer(output_path, header_text, footer_text)

            print(f"✅ DOCX: {output_path} ({output_path.stat().st_size:,} bytes)")
        except subprocess.CalledProcessError as e:
            print(f"❌ Pandoc error: {e.stderr}", file=sys.stderr)
            raise
    finally:
        Path(tmp_path).unlink(missing_ok=True)


# ======================================================================
# INPUT RESOLUTION
# ======================================================================

def _resolve_input_files(input_arg: str) -> list:
    """Resolve input argument to a list of markdown files."""
    import glob as globmod

    p = Path(input_arg)

    if p.is_file():
        return [p.resolve()]

    if p.is_dir():
        files = sorted(p.rglob("*.md"))
        return [f.resolve() for f in files]

    matches = sorted(globmod.glob(input_arg, recursive=True))
    files = [Path(m).resolve() for m in matches if m.endswith(".md") and Path(m).is_file()]
    return files


def _render_single(
    input_path: Path,
    md_text: str,
    output: str,
    output_dir: Path,
    formats: list,
    config: dict,
    frontmatter: dict,
) -> None:
    """Render a single markdown file to requested formats."""
    is_batch = output_dir is not None
    # Merge frontmatter into config for this file
    file_config = dict(config)
    file_config.update(frontmatter)

    for fmt in formats:
        if is_batch:
            out_path = output_dir / input_path.stem
        else:
            out_path = Path(output)

        if fmt == "html":
            if not out_path.suffix:
                out_path = out_path.with_suffix(".html")
            if is_batch:
                out_path = output_dir / f"{input_path.stem}.html"
            render_html(md_text, out_path, file_config, frontmatter)

        elif fmt == "docx":
            if not out_path.suffix:
                out_path = out_path.with_suffix(".docx")
            if is_batch:
                out_path = output_dir / f"{input_path.stem}.docx"
            render_docx(md_text, out_path, file_config, frontmatter)

        else:
            print(f"Warning: Unknown format '{fmt}', skipping.", file=sys.stderr)


# ======================================================================
# CLI
# ======================================================================

def build_argparser():
    parser = argparse.ArgumentParser(
        description="md-renderer v4.0: Render Markdown to HTML/DOCX with document-type profiles."
    )

    # Input/Output
    parser.add_argument("input", nargs="?",
                        help="Input markdown file, directory, or glob pattern")
    parser.add_argument("-o", "--output", help="Output path (single file mode)")
    parser.add_argument("--output-dir", help="Output directory (batch mode)")
    parser.add_argument("--format", help="Output format: html, docx, or html,docx")
    parser.add_argument("--config", help="YAML config file path")

    # Document type
    parser.add_argument("--doctype",
                        choices=sorted(DOCTYPES),
                        help="Document type profile to use")

    # Theme
    parser.add_argument("--theme", help="Theme name or custom CSS path")

    # Document metadata
    parser.add_argument("--title", help="Document title (default: first H1)")
    parser.add_argument("--author", help="Author name")
    parser.add_argument("--date", help="Document date")
    parser.add_argument("--lang", default=None, help="HTML lang attribute (default: en-GB)")

    # Typography
    parser.add_argument("--body-font", help="CSS font-family for body text")
    parser.add_argument("--heading-font", help="CSS font-family for headings")
    parser.add_argument("--body-size", help="Body font size (e.g. 11pt)")
    parser.add_argument("--body-line-height", help="Body line height (e.g. 1.6)")

    # Page layout
    parser.add_argument("--page-size", help="Page size: A4, Letter, Legal")
    parser.add_argument("--page-margin", help="Page margin CSS")
    parser.add_argument("--page-max-width", help="Max content width for screen")
    parser.add_argument("--page-bg", help="Background color")

    # HTML options
    parser.add_argument("--print-header", help="Header text for print mode")
    parser.add_argument("--css", help="Additional CSS (path or inline string)")

    # Feature toggles
    parser.add_argument("--no-katex", action="store_true",
                        help="Disable KaTeX math rendering")
    parser.add_argument("--no-mermaid", action="store_true",
                        help="Disable Mermaid diagram rendering")
    parser.add_argument("--no-icons", action="store_true",
                        help="Disable icon library")

    # DOCX
    parser.add_argument("--reference-docx", help="Custom reference docx for pandoc")
    parser.add_argument("--docx-header",
                        help="Header text for DOCX. Use {title} for document title")
    parser.add_argument("--docx-footer",
                        help="Footer text for DOCX. Use {page}, {numpages}, {title}")

    # Processing
    parser.add_argument("--toc", action="store_true",
                        help="Generate table of contents")
    parser.add_argument("--toc-depth", type=int, help="TOC heading depth (default: 3)")
    parser.add_argument("--number-sections", action="store_true",
                        help="Auto-number section headings")

    # Security
    parser.add_argument("--max-file-size-mb", type=int,
                        help="Max input file size in MB (default: 10)")

    return parser


def main():
    parser = build_argparser()
    args = parser.parse_args()

    if not args.input:
        parser.error("Input file, directory, or glob pattern is required.")

    # Build config: defaults → profile → config file → CLI args
    config = build_config(args)

    # Resolve input files
    input_files = _resolve_input_files(args.input)

    if not input_files:
        print(f"Error: No markdown files found matching '{args.input}'", file=sys.stderr)
        sys.exit(1)

    # Batch vs single
    is_batch = len(input_files) > 1 or Path(args.input).is_dir()

    if is_batch:
        output_dir = config.get("output_dir")
        if not output_dir:
            print("Error: --output-dir is required for batch mode.", file=sys.stderr)
            sys.exit(1)
        output_dir = Path(output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
        output = None
    else:
        output = config.get("output")
        if not output:
            print("Error: -o/--output is required for single file mode.", file=sys.stderr)
            sys.exit(1)
        output_dir = None

    # Determine formats
    formats = [f.strip() for f in config.get("format", "html").split(",")]

    max_size = config.get("max_file_size_mb", 10)

    # Process files
    total = len(input_files)
    for i, input_path in enumerate(input_files, 1):
        if is_batch:
            print(f"\n[{i}/{total}] {input_path.name}")

        md_text = read_file(input_path, max_size_mb=max_size)

        # Parse frontmatter
        frontmatter, body = parse_frontmatter(md_text)
        md_text = body

        _render_single(input_path, md_text, output, output_dir, formats, config, frontmatter)

    if is_batch:
        print(f"\n✅ Batch complete: {total} file(s) → {output_dir}/")


if __name__ == "__main__":
    main()