# md-renderer

Converts Markdown (with LaTeX `$...$` / `$$...$$` math) into aesthetically formatted HTML and DOCX documents.

## Why

We generate a lot of documents — model answers, reports, case studies, resumes. Writing math with Unicode characters (², ρ, →) is a hack that breaks in LaTeX pipelines. Using proper Markdown math syntax (`$...$` inline, `$$...$$` block) is the right way, and we want a reusable tool that renders it beautifully without burning LLM tokens on styling each time.

## Goals

1. **Markdown → HTML**: Beautiful standalone HTML pages with MathML/KaTeX rendering, themed styling, responsive layout
2. **Markdown → DOCX**: Pandoc-based conversion with a reference docx for house style (navy headings, table colours, page setup)
3. **No server needed**: Pure CLI tool, runs locally, fast
4. **Themes**: At least the Navy/Gold house style and Ocean Mist aesthetic, switchable via flag
5. **Math support**: `$...$` inline and `$$...$$` block equations rendered via KaTeX (HTML) or OMML (DOCX via pandoc)

## Tech Stack

- **Python** for the CLI wrapper and HTML generation (Jinja2 templates)
- **KaTeX** for math rendering in HTML (self-contained, no external requests)
- **Pandoc** for Markdown → DOCX (with reference docx for styling)
- **Pygments** for code highlighting (optional)

## Usage (planned)

```bash
# HTML output
python3 render.py input.md -o output.html --theme navy

# DOCX output  
python3 render.py input.md -o output.docx --theme navy

# Both
python3 render.py input.md -o output --theme navy --format html,docx
```

## Project Structure

```
md-renderer/
├── README.md
├── render.py              # Main CLI entry point
├── templates/
│   ├── base.html          # Base HTML template with KaTeX, theme CSS
│   ├── navy.html          # Navy/Gold theme
│   └── mist.html          # Ocean Mist theme
├── styles/
│   ├── navy.css           # Navy theme CSS
│   ├── mist.css           # Ocean Mist theme CSS
│   └── base.css           # Shared base CSS
├── reference/
│   └── reference.docx     # Pandoc reference docx for house style
└── assets/
    └── katex/             # Bundled KaTeX CSS + JS (offline)
```