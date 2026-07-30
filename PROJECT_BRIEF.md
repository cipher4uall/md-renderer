# md-renderer — Project Brief

## Status: v4.0 — Config System + Document Types + VAPT Security (30 Jul 2026)

### What exists

- `render.py` — CLI tool v4.0 with config system, 9 document types, security fixes
- `render_diagrams.js` — Node.js Puppeteer + Mermaid.js renderer (SVG + PNG)
- `templates/base.html` — Jinja2 template with all doctype conditional blocks
- `styles/base.css` — Shared layout, tables, figures, diagrams, print styles
- `styles/navy.css` — Navy/Gold house style (#1F3864 / #C09B37)
- `styles/mist.css` — Ocean Mist theme
- `styles/sage.css` — Sage (muted green, earthy)
- `styles/lavender.css` — Lavender (soft purple, elegant)
- `styles/coral.css` — Coral (warm, vibrant)
- `styles/doctype-*.css` — 9 doctype-specific CSS files
- `profiles/*.yaml` — 9 doctype profile files
- `config.default.yaml` — Default configuration schema
- `reference/reference-navy.docx` — Pandoc reference docx (A4, Calibri, navy headings)
- `assets/katex/` — Bundled KaTeX v0.16.11 (offline, no external deps)
- `assets/icons/` — 173 Tabler Icons (MIT) in 8 categories, with JSON index
- `tests/` — 157 pytest tests (security, functional, doctype)
- `VAPT_REPORT.md` — Security audit with 8 findings, all fixed

### Document Types (NEW in v4.0)

| Doctype | Use Case | Key Feature |
|---------|----------|-------------|
| letter | Business letters | Sender/recipient blocks, signature |
| memo | Internal memos | MEMORANDUM header, metadata table |
| report | Formal reports | Cover page, TOC, section numbering |
| case-study | IIFT MBA case studies | Course/author metadata |
| financial-projection | Financial tables | Landscape, dense table styling |
| math-paper | Math/physics papers | Abstract block, theorem envs |
| acm-paper | ACM research papers | Two-column layout |
| spreadsheet | Tabular data | Landscape, sticky headers |
| presentation | Slide decks | Full-viewport slides |

### Config System (NEW in v4.0)

Priority: CLI args > config file > doctype profile > YAML frontmatter > defaults

- `--config my.yaml` — YAML config file
- `--doctype <type>` — loads profiles/<type>.yaml
- YAML frontmatter in markdown files for per-document metadata
- `config.default.yaml` — baseline defaults
- CLI flags override everything

### Security / VAPT (NEW in v4.0)

8 vulnerabilities found and fixed:
- V1: XSS via SVG icon injection → sanitize_svg()
- V2: Path traversal in icon lookup → validate_identifier()
- V3: XML injection in DOCX header/footer → sanitize_text()
- V4: Unsanitized Mermaid SVG → sanitize_svg() on diagram output
- V5: Temp file race condition → tempfile.mkstemp()
- V6: No file size limits → configurable max_file_size_mb
- V7: BOM not handled → utf-8-sig encoding
- V8: Shell PATH dependency → shutil.which() at startup

See VAPT_REPORT.md for full details.

### Testing (NEW in v4.0)

157 tests, all passing:
- `tests/test_security.py` — 33 tests covering all VAPT fixes
- `tests/test_render.py` — 56 functional + integration tests
- `tests/test_doctypes.py` — 68 doctype profile + CSS + HTML structure tests

```bash
python3 -m pytest tests/ -v
```

### Features

#### HTML Output
- Standalone HTML with inlined CSS/JS (no external dependencies)
- KaTeX auto-render for `$...$` inline and `$$...$$` block math
- 5 themes via CSS custom properties
- 9 document types with structured HTML
- Figure captions: block-level images with alt text → <figure><figcaption>
- Mermaid diagrams: inline SVG wrapped in .mermaid-diagram div
- Icon library: {{icon:name}} → sanitized inline SVG
- Print stylesheet: @page A4 margins, page-break rules, ink-saving table styles
- Two-column layout for ACM papers
- Slide mode for presentations

#### DOCX Output
- Pandoc with --mathml for native Word OMML equations
- Reference docx for styling (navy theme available)
- Header/footer injection via python-docx
  - --docx-header "Author Name" (centered, 9pt, bottom border)
  - --docx-footer "Page {page} of {numpages}" (Word PAGE/NUMPAGES fields)
  - {title} token resolves to document title
- Mermaid diagrams embedded as PNG images
- Icons converted to PNG via rsvg-convert
- TOC and section numbering via pandoc flags

#### Batch Processing
- Input: single file, directory (recursive .md), or glob pattern
- --output-dir for batch mode, -o for single file mode
- Progress output: [1/3] filename.md
- Multi-format: --format html,docx renders both per file

#### Icon Library
- 173 Tabler Icons (MIT-licensed) bundled as SVG in 8 categories
- {{icon:name}} syntax → inline SVG (HTML) or PNG (DOCX)
- Semantic color classes: success, danger, warning, info, muted
- Size modifiers: small (0.8em), default (1.2em), large (2em)
- SVG sanitized before injection (VAPT V1)

### CLI Usage
```bash
# Basic
python3 render.py input.md -o output --theme navy --format html,docx

# Document type
python3 render.py input.md -o output --doctype report --format html,docx

# Config file
python3 render.py input.md -o output --config my-config.yaml

# With frontmatter
python3 render.py letter.md -o output --format html,docx
  (frontmatter in letter.md specifies doctype, sender, recipient, etc.)

# Batch
python3 render.py ./docs --output-dir ./build --doctype report --format html,docx

# All themes: navy, mist, sage, lavender, coral
# All doctypes: letter, memo, report, case-study, financial-projection,
#               math-paper, acm-paper, spreadsheet, presentation
```

### Dependencies
- Python: markdown, jinja2, pymdownx, python-docx, pyyaml
- Node.js: puppeteer (for diagram rendering)
- External: pandoc (for DOCX generation), rsvg-convert (for DOCX icons)
- Bundled: KaTeX v0.16.11 (offline), 173 Tabler Icons (MIT)
- CDN (diagrams only): Mermaid.js v11 (loaded in headless browser at render time)

### Key decisions
- Config priority: CLI > config file > doctype profile > frontmatter > defaults
- Diagrams: JS rendering via Puppeteer > Python Mermaid wrappers (crisper SVG)
- Math notation: $...$ inline, $$...$$ block (NOT Unicode chars)
- HTML: KaTeX auto-render with inlined CSS/JS for standalone files
- DOCX: pandoc with --mathml for native Word equation objects
- Themes via CSS custom properties (--heading-color, --accent-color, etc.)
- Security: SVG sanitization, path traversal prevention, file size limits
- User preference: British English, HTML preferred over PDF for styled deliverables
- IAF AE(M) answer files: DO NOT re-process. Delivered as-is.

### Related
- IAF AE(M) model answers: ~/Desktop/varun_mtech/ (13 docx files, 2013-2025)
- Beautifier scripts: V3/00_Automation/scripts/beautify_docx.py
- docx-shantanu skill has house style details
- Vault: V3/00_Automation/md-renderer.md