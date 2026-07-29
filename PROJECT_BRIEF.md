# md-renderer — Project Brief

## Status: v3 — Mermaid Diagram Support Added (29 Jul 2026)

### What exists
- `render.py` — CLI tool with single-file and batch processing, diagram support
- `render_diagrams.js` — Node.js Puppeteer + Mermaid.js renderer (SVG + PNG)
- `templates/base.html` — Jinja2 template with inlined KaTeX CSS/JS
- `styles/base.css` — Shared layout, tables, figures, diagrams, print styles
- `styles/navy.css` — Navy/Gold house style (#1F3864 / #C09B37)
- `styles/mist.css` — Ocean Mist theme
- `styles/sage.css` — Sage (muted green, earthy)
- `styles/lavender.css` — Lavender (soft purple, elegant)
- `styles/coral.css` — Coral (warm, vibrant)
- `reference/reference-navy.docx` — Pandoc reference docx (A4, Calibri, navy headings)
- `assets/katex/` — Bundled KaTeX v0.16.11 (offline, no external deps)
- `test_sample.md` — Test doc with LaTeX math, tables
- `test_figures.md` — Test doc for figure captions
- `test_diagrams.md` — Test doc with Mermaid diagrams + math + tables

### Features

#### Diagram Support (NEW in v3)
- ```mermaid code blocks in markdown → automatically rendered via Node.js
- Architecture: Python extracts blocks → Node.js + Puppeteer + Mermaid.js renders → SVG + PNG
- HTML: inline SVG (crisp, scalable, no external deps)
- DOCX: embedded PNG (2x DPI for print quality)
- Theme colors injected into Mermaid (primary, secondary, line colors match CSS theme)
- Single Puppeteer session renders ALL diagrams in a document (one browser launch)
- Graceful fallback: if rendering fails, original code block shown
- Supported diagram types: flowcharts, sequence, class, state, ER, gantt, pie, etc.

#### HTML Output
- Standalone HTML with inlined CSS/JS (no external dependencies)
- KaTeX auto-render for `$...$` inline and `$$...$$` block math
- 5 themes via CSS custom properties
- Figure captions: block-level images with alt text → `<figure><figcaption>`
- Mermaid diagrams: inline SVG wrapped in `.mermaid-diagram` div
- Print stylesheet: @page A4 margins, page-break rules, ink-saving table styles
- `.page-break` utility class for manual page breaks

#### DOCX Output
- Pandoc with `--mathml` for native Word OMML equations
- Reference docx for styling (navy theme available)
- Header/footer injection via python-docx:
  - `--docx-header "Author Name"` (centered, 9pt, bottom border)
  - `--docx-footer "Page {page} of {numpages}"` (Word PAGE/NUMPAGES fields)
- Mermaid diagrams embedded as PNG images

#### Batch Processing
- Input: single file, directory (recursive .md), or glob pattern (`*.md`, `**/*.md`)
- `--output-dir` for batch mode, `-o` for single file mode
- Progress output: `[1/3] filename.md`
- Multi-format: `--format html,docx` renders both per file

### CLI Usage
```bash
# Single file
python3 render.py input.md -o output --theme navy --format html,docx

# With DOCX header/footer
python3 render.py input.md -o output --format docx \
  --docx-header "Shantanu Ghatak" \
  --docx-footer "Page {page} of {numpages}"

# Batch: directory
python3 render.py ./docs --output-dir ./build --theme sage --format html,docx

# Batch: glob
python3 render.py "**/*.md" --output-dir ./build --theme coral --format html

# All themes: navy, mist, sage, lavender, coral
```

### Markdown Syntax Reference

```
## Math (LaTeX)
Inline: $E = mc^2$
Block: $$L = C_L \cdot \frac{1}{2} \rho V^2 S$$

## Diagrams (Mermaid)
```mermaid
graph TD
    A[Start] --> B{Decision}
    B -->|Yes| C[Action]
    B -->|No| D[Alternative]
```

## Figures
![Caption text](image.png)
→ Wraps in <figure> with <figcaption> (block-level only, alt text required)

## Page break (HTML print)
<div class="page-break"></div>
```

### Architecture
```
Markdown source
    │
    ├── ```mermaid blocks ──→ Node.js + Puppeteer + Mermaid.js
    │                            ├── SVG (for HTML: inline, crisp, scalable)
    │                            └── PNG (for DOCX: embedded image, 2x DPI)
    │
    ├── $...$ math ──→ KaTeX (HTML) / MathML (DOCX)
    │
    ├── ![](img) figures ──→ <figure><figcaption>
    │
    └── Regular markdown ──→ Python markdown lib (tables, code, etc.)
```

### Dependencies
- Python: markdown, jinja2, pymdownx, python-docx
- Node.js: puppeteer (for diagram rendering)
- External: pandoc (for DOCX generation)
- Bundled: KaTeX v0.16.11 (offline)
- CDN (diagrams only): Mermaid.js v11 (loaded in headless browser at render time)

### Key decisions
- Diagrams: JS rendering via Puppeteer > Python Mermaid wrappers (crisper SVG, better layout)
- Math notation: `$...$` inline, `$$...$$` block (NOT Unicode chars)
- HTML: KaTeX auto-render with inlined CSS/JS for standalone files
- DOCX: pandoc with --mathml for native Word equation objects
- Themes via CSS custom properties (--heading-color, --accent-color, etc.)
- User preference: British English, HTML preferred over PDF for styled deliverables
- IAF AE(M) answer files: DO NOT re-process. Delivered as-is.

### Related
- IAF AE(M) model answers: ~/Desktop/varun_mtech/ (13 docx files, 2013-2025)
- Beautifier scripts: V3/00_Automation/scripts/beautify_docx.py
- docx-shantanu skill has house style details