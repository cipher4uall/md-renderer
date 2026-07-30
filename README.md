# md-renderer

Converts Markdown (with LaTeX `$...$` / `$$...$$` math) into aesthetically formatted HTML and DOCX documents.

## Why

We generate a lot of documents — model answers, reports, case studies, resumes, letters, memos, financial projections, math papers. Writing math with Unicode characters is a hack that breaks in LaTeX pipelines. Using proper Markdown math syntax (`$...$` inline, `$$...$$` block) is the right way, and we want a reusable tool that renders it beautifully without burning LLM tokens on styling each time.

## v4.0 Features

### Document Types

Nine document type profiles, each with tailored CSS and HTML structure:

| Doctype | Description | Key Features |
|---------|-------------|--------------|
| `letter` | Formal business letter | Sender/recipient blocks, subject line, signature |
| `memo` | Internal memorandum | MEMORANDUM header, To/From/Subject table |
| `report` | Formal report | Cover page, TOC, section numbering |
| `case-study` | IIFT MBA case study | Course/author metadata header |
| `financial-projection` | Financial projections | Landscape, dense tables, wide format |
| `math-paper` | Mathematical paper | Abstract block, theorem environments, heavy LaTeX |
| `acm-paper` | ACM research paper | Two-column layout, compact typography |
| `spreadsheet` | Tabular data display | Landscape, sticky headers, dense rows |
| `presentation` | Slide-style HTML | Full-viewport slides, title slide, page breaks |

### Configuration System

Three layers of configuration, each overriding the previous:

1. **Doctype profile** (`profiles/<doctype>.yaml`) — presets for each document type
2. **Config file** (`--config my-config.yaml`) — reusable project-level settings
3. **CLI arguments** — per-invocation overrides

Plus **YAML frontmatter** in each markdown file for document-specific metadata.

### Security (VAPT v4.0)

- SVG sanitization: strips `<script>`, event handlers, `<foreignObject>`, `javascript:` URLs
- Path traversal prevention in icon lookups
- Control character sanitization for DOCX header/footer text
- Secure temp file creation (mkstemp, not predictable paths)
- Configurable file size limits (default 10MB)
- UTF-8 BOM handling
- Resolved tool paths (shutil.which, not PATH-dependent)

See `VAPT_REPORT.md` for the full audit.

## Usage

### Basic

```bash
# Single file, default theme
python3 render.py input.md -o output.html

# Both HTML and DOCX
python3 render.py input.md -o output --format html,docx

# Specific theme (navy, mist, sage, lavender, coral)
python3 render.py input.md -o output --theme sage
```

### Document Types

```bash
# Formal report with cover page and TOC
python3 render.py report.md -o output --doctype report --format html,docx

# Business letter
python3 render.py letter.md -o output --doctype letter --format html,docx

# Two-column ACM paper
python3 render.py paper.md -o output --doctype acm-paper

# Slide presentation (HTML only)
python3 render.py slides.md -o output --doctype presentation --format html

# Financial projections (landscape)
python3 render.py finances.md -o output --doctype financial-projection
```

### YAML Frontmatter

Document metadata in the markdown file itself:

```markdown
---
doctype: letter
title: Letter of Recommendation
sender_name: Shantanu Ghatak
sender_addr: |
  123 Squadron Lane
  New Delhi
recipient_name: Admissions Committee
subject_line: Recommendation for Capt Ryan Ghatak
salutation: Dear Committee Members,
closing: Sincerely,
signature_name: Shantanu Ghatak
signature_title: Director, Aerospace Engineering
---

Body of the letter goes here...
```

### Config Files

```bash
# Use a YAML config file for reusable settings
python3 render.py input.md -o output --config my-config.yaml
```

Example config (`my-config.yaml`):
```yaml
theme: sage
doctype: report
toc: true
number_sections: true
docx_header: "Shantanu Ghatak"
docx_footer: "Page {page} of {numpages}"
body_size: 12pt
page_margin: "2.5cm"
```

### Batch Processing

```bash
# Directory of markdown files
python3 render.py ./docs --output-dir ./build --format html,docx

# Glob pattern
python3 render.py "**/*.md" --output-dir ./build --theme coral
```

### Custom CSS

```bash
# Additional CSS from file
python3 render.py input.md -o output --css custom-styles.css

# Inline CSS string
python3 render.py input.md -o output --css "body { background: #f5f5f5; }"
```

### DOCX Header/Footer

```bash
python3 render.py input.md -o output --format docx \
  --docx-header "Shantanu Ghatak" \
  --docx-footer "Page {page} of {numpages}"
```

Tokens: `{page}`, `{numpages}`, `{title}`

### Feature Toggles

```bash
--no-katex      # Disable LaTeX math rendering
--no-mermaid    # Disable diagram rendering
--no-icons      # Disable icon library
--toc           # Generate table of contents
--number-sections  # Auto-number section headings
```

## Markdown Syntax

### Math (LaTeX)
```
Inline: $E = mc^2$
Block: $$L = C_L \cdot \frac{1}{2} \rho V^2 S$$
```

### Diagrams (Mermaid)
````markdown
```mermaid
graph TD
    A[Start] --> B{Decision}
    B -->|Yes| C[Action]
    B -->|No| D[Alternative]
```
````

### Figures
```
![Caption text](image.png)
```
Wraps in `<figure>` with `<figcaption>` (block-level only, alt text required).

### Icons
```
{{icon:server}}           Inline icon
{{icon:cloud|large}}      Large icon
{{icon:check|success}}    Green checkmark
{{icon:infrastructure/database}}  Category-qualified
```
173 Tabler Icons (MIT-licensed) bundled.

### Page Break (HTML print)
```html
<div class="page-break"></div>
```

### YAML Frontmatter
```yaml
---
title: Document Title
doctype: report
author: Author Name
date: 30 July 2026
---
```

## Architecture

```
Markdown source
    │
    ├── YAML frontmatter ──→ Config (metadata, doctype, title, author)
    │
    ├── ```mermaid blocks ──→ Node.js + Puppeteer + Mermaid.js
    │                            ├── SVG (for HTML: inline, crisp, scalable)
    │                            └── PNG (for DOCX: embedded image, 2x DPI)
    │
    ├── $...$ math ──→ KaTeX (HTML) / MathML (DOCX)
    │
    ├── {{icon:name}} ──→ Sanitized inline SVG (HTML) / PNG (DOCX)
    │
    ├── ![](img) figures ──→ <figure><figcaption>
    │
    └── Regular markdown ──→ Python markdown lib (tables, code, etc.)
```

### Config Priority (highest wins)
1. CLI arguments
2. Config file (`--config`)
3. Doctype profile (`--doctype`)
4. YAML frontmatter
5. Default config (`config.default.yaml`)

## Dependencies

- **Python**: markdown, jinja2, pymdownx, python-docx, pyyaml
- **Node.js**: puppeteer (for diagram rendering)
- **External**: pandoc (for DOCX generation), rsvg-convert (for DOCX icons)
- **Bundled**: KaTeX v0.16.11 (offline), 173 Tabler Icons (MIT)
- **CDN** (diagrams only): Mermaid.js v11 (loaded in headless browser at render time)

## Testing

```bash
# Run all tests
python3 -m pytest tests/ -v

# Security tests only
python3 -m pytest tests/test_security.py -v

# Document type tests
python3 -m pytest tests/test_doctypes.py -v
```

157 tests covering: security (VAPT), rendering, config, CLI, all 9 document types.

## Project Structure

```
md-renderer/
├── render.py              # Main CLI entry point (v4.0)
├── render_diagrams.js     # Node.js Mermaid renderer
├── config.default.yaml    # Default configuration
├── pytest.ini             # Test configuration
├── VAPT_REPORT.md         # Security audit report
├── templates/
│   └── base.html          # Jinja2 template (all doctypes)
├── styles/
│   ├── base.css           # Shared base CSS
│   ├── navy.css           # Navy/Gold theme
│   ├── mist.css           # Ocean Mist theme
│   ├── sage.css           # Sage theme
│   ├── lavender.css       # Lavender theme
│   ├── coral.css          # Coral theme
│   └── doctype-*.css      # Per-doctype CSS (9 files)
├── profiles/
│   └── *.yaml             # Doctype profiles (9 files)
├── reference/
│   └── reference-navy.docx  # Pandoc reference docx
├── assets/
│   ├── katex/             # Bundled KaTeX v0.16.11
│   └── icons/             # 173 Tabler Icons
├── tests/
│   ├── conftest.py
│   ├── test_security.py   # VAPT security tests
│   ├── test_render.py     # Functional tests
│   └── test_doctypes.py   # Document type tests
└── test_*.md              # Test markdown files
```