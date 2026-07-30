"""
Functional tests for md-renderer v4.0.

Tests core rendering: HTML, DOCX, math, tables, diagrams, icons,
figure captions, frontmatter, config files, and CLI argument handling.
"""

import os
import sys
import re
import tempfile
import subprocess
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from render import (
    parse_frontmatter,
    markdown_to_html,
    extract_mermaid_blocks,
    inject_diagrams_html,
    inject_diagrams_docx,
    inject_icons,
    number_sections_v2,
    split_slides,
    render_html,
    render_docx,
    load_config,
    load_doctype_profile,
    build_config,
    DOCTYPES,
    THEMES,
)

RENDER_PY = Path(__file__).parent.parent / "render.py"
TEST_DIR = Path(__file__).parent.parent


# ===== Frontmatter =====

class TestFrontmatter:
    def test_basic_frontmatter(self):
        md = "---\ntitle: Test\ndoctype: memo\n---\n# Body\n\nContent"
        fm, body = parse_frontmatter(md)
        assert fm["title"] == "Test"
        assert fm["doctype"] == "memo"
        assert body.strip() == "# Body\n\nContent"

    def test_no_frontmatter(self):
        md = "# Just a heading\n\nNo frontmatter here"
        fm, body = parse_frontmatter(md)
        assert fm == {}
        assert body == md

    def test_multiline_frontmatter(self):
        md = "---\ntitle: Test\nauthor: Someone\ntags:\n  - one\n  - two\n---\n# Body"
        fm, body = parse_frontmatter(md)
        assert fm["title"] == "Test"
        assert fm["author"] == "Someone"
        assert fm["tags"] == ["one", "two"]

    def test_invalid_yaml_treated_as_body(self):
        md = "---\ntitle: [unclosed\n---\n# Body"
        fm, body = parse_frontmatter(md)
        # Should not crash, either empty fm or partial
        assert isinstance(fm, dict)
        assert "# Body" in body


# ===== Markdown to HTML =====

class TestMarkdownToHTML:
    def test_basic_markdown(self):
        html = markdown_to_html("# Title\n\nParagraph")
        assert "<h1" in html
        assert "Title" in html
        assert "<p>" in html

    def test_table(self):
        md = "| A | B |\n|---|---|\n| 1 | 2 |"
        html = markdown_to_html(md)
        assert "<table" in html
        assert "<td>1</td>" in html or "<td>1</td>" in html

    def test_code_block(self):
        md = "```\ncode here\n```"
        html = markdown_to_html(md)
        assert "<pre" in html or "<code" in html

    def test_inline_math(self):
        md = r"Inline $E=mc^2$ here"
        html = markdown_to_html(md)
        # Arithmatex with generic=True outputs \(...\) for KaTeX
        assert "\\(" in html or "$" in html
        assert "E=mc" in html

    def test_block_math(self):
        md = r"$$E = mc^2$$"
        html = markdown_to_html(md)
        # Arithmatex with generic=True outputs \[...\] for KaTeX
        assert "\\[" in html or "$$" in html

    def test_figure_caption(self):
        html = markdown_to_html('![Caption text](image.png)')
        assert "<figure>" in html
        assert "<figcaption>Caption text</figcaption>" in html

    def test_decorative_image_no_caption(self):
        html = markdown_to_html('![](image.png)')
        # No alt text, should not get figure wrapper
        assert "<figcaption>" not in html

    def test_strikethrough(self):
        html = markdown_to_html("~~deleted~~")
        assert "<del>" in html or "<strike>" in html


# ===== Mermaid diagrams =====

class TestMermaidDiagrams:
    def test_extract_single(self):
        md = "```mermaid\ngraph TD\n  A-->B\n```\n\nText"
        modified, diags = extract_mermaid_blocks(md)
        assert len(diags) == 1
        assert diags[0]["id"] == "diag_0"
        assert "graph TD" in diags[0]["code"]
        assert "<!--MDIAGRAM:diag_0-->" in modified
        assert "Text" in modified

    def test_extract_multiple(self):
        md = "```mermaid\ngraph TD\n  A-->B\n```\n\nText\n\n```mermaid\nsequenceDiagram\n  A->>B\n```"
        modified, diags = extract_mermaid_blocks(md)
        assert len(diags) == 2
        assert diags[0]["id"] == "diag_0"
        assert diags[1]["id"] == "diag_1"

    def test_no_diagrams(self):
        md = "# Title\n\nNo diagrams here"
        modified, diags = extract_mermaid_blocks(md)
        assert diags == []
        assert modified == md

    def test_inject_html_fallback(self):
        md = "Text\n<!--MDIAGRAM:diag_0-->\nMore"
        diags = [{"id": "diag_0", "code": "graph TD\n  A-->B", "placeholder": "<!--MDIAGRAM:diag_0-->"}]
        result = inject_diagrams_html(md, diags, {})
        # Should fall back to code block when no SVG available
        assert "```mermaid" in result
        assert "graph TD" in result

    def test_inject_html_svg(self):
        md = "<!--MDIAGRAM:diag_0-->"
        diags = [{"id": "diag_0", "code": "graph TD", "placeholder": "<!--MDIAGRAM:diag_0-->"}]
        diag_results = {"diag_0": {"svg": "<svg>test</svg>", "png_path": None, "error": None}}
        result = inject_diagrams_html(md, diags, diag_results)
        assert '<div class="mermaid-diagram">' in result
        assert "<svg>test</svg>" in result

    def test_inject_docx_png(self):
        md = "<!--MDIAGRAM:diag_0-->"
        diags = [{"id": "diag_0", "code": "graph TD", "placeholder": "<!--MDIAGRAM:diag_0-->"}]
        diag_results = {"diag_0": {"svg": None, "png_path": "/tmp/diag.png", "error": None}}
        result = inject_diagrams_docx(md, diags, diag_results)
        assert "![Diagram](/tmp/diag.png)" in result


# ===== Icon injection =====

class TestIcons:
    def test_icon_token_not_found_left_as_is(self):
        md = "Text {{icon:nonexistent_icon_name}} more text"
        result = inject_icons(md)
        assert "{{icon:nonexistent_icon_name}}" in result

    def test_path_traversal_icon_rejected(self):
        md = "{{icon:../../etc/passwd}}"
        result = inject_icons(md)
        # Should leave the token as-is
        assert "{{icon:" in result
        assert "<svg" not in result


# ===== Section numbering =====

class TestSectionNumbering:
    def test_basic_numbering(self):
        md = "# Title\n\n## First\n\n## Second\n\n### Sub\n\n## Third"
        result = number_sections_v2(md)
        assert "## 1. First" in result
        assert "## 2. Second" in result
        assert "### 2.1. Sub" in result
        assert "## 3. Third" in result

    def test_h1_not_numbered(self):
        md = "# Title\n\n## Section"
        result = number_sections_v2(md)
        assert "# Title" in result  # unchanged
        assert "## 1. Section" in result

    def test_already_numbered_preserved(self):
        md = "## 1. Already Numbered"
        result = number_sections_v2(md)
        assert "## 1. Already Numbered" in result

    def test_code_block_not_numbered(self):
        md = "## Section\n\n```\n## Not a heading\n```\n\n## Section Two"
        result = number_sections_v2(md)
        assert "## 1. Section" in result
        assert "## 2. Section Two" in result
        assert "## Not a heading" in result  # inside code block, unchanged


# ===== Slide splitting =====

class TestSlideSplitting:
    def test_h1_creates_title_slide(self):
        md = "# Title\n\nContent"
        result = split_slides(md)
        assert 'class="slide title-slide"' in result
        assert 'class="slide-number">1<' in result

    def test_h2_creates_slide(self):
        md = "# Title\n\nContent\n\n## Slide 2\n\nMore"
        result = split_slides(md)
        assert 'class="slide title-slide"' in result
        assert 'class="slide"' in result  # second slide

    def test_closing_div(self):
        md = "# Title\n\nContent"
        result = split_slides(md)
        assert result.rstrip().endswith("</div>")

    def test_code_block_heading_not_split(self):
        md = "# Title\n\n```\n## Not a slide\n```\n\n## Slide 2"
        result = split_slides(md)
        # Should have exactly 2 slide divs, not 3
        # Count only slide container divs, not slide-number divs
        import re
        slide_count = len(re.findall(r'<div class="slide(?:\s|")', result))
        assert slide_count == 2


# ===== Config system =====

class TestConfig:
    def test_load_doctype_profile(self):
        profile = load_doctype_profile("report")
        assert profile["doctype"] == "report"
        assert profile["toc"] is True
        assert profile["number_sections"] is True

    def test_load_nonexistent_profile(self):
        profile = load_doctype_profile("nonexistent")
        assert profile == {}

    def test_all_doctype_profiles_exist(self):
        for dt in DOCTYPES:
            profile = load_doctype_profile(dt)
            assert profile != {}, f"Profile for '{dt}' is empty"
            assert profile["doctype"] == dt

    def test_config_file_loading(self, tmp_path):
        cfg = tmp_path / "test.yaml"
        cfg.write_text("theme: sage\nformat: docx\ntitle: Test Config")
        result = load_config(cfg)
        assert result["theme"] == "sage"
        assert result["format"] == "docx"
        assert result["title"] == "Test Config"


# ===== Integration: render HTML =====

class TestRenderHTML:
    def test_basic_html_render(self, tmp_path):
        md = "# Test Document\n\n## Section\n\nParagraph with $E=mc^2$ math."
        out = tmp_path / "output.html"
        config = {"theme": "navy", "format": "html"}
        render_html(md, out, config, {})
        content = out.read_text()
        assert "<html" in content
        assert "Test Document" in content
        assert "katex" in content.lower()  # KaTeX included
        assert "E=mc" in content or "$E=mc^2$" in content

    def test_no_katex_flag(self, tmp_path):
        md = "# Test\n\nNo math here"
        out = tmp_path / "output.html"
        config = {"theme": "navy", "no_katex": True}
        render_html(md, out, config, {})
        content = out.read_text()
        assert "katex.min.js" not in content
        assert "katex.min.css" not in content

    def test_doctype_letter_html(self, tmp_path):
        md = "# Letter\n\nBody of the letter."
        out = tmp_path / "letter.html"
        config = {"theme": "navy", "doctype": "letter", "no_katex": True}
        fm = {"sender_name": "John Doe", "recipient_name": "Jane Smith",
              "subject_line": "Test Subject", "salutation": "Dear Jane,"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "letter-header" in content
        assert "John Doe" in content
        assert "Jane Smith" in content
        assert "Test Subject" in content

    def test_doctype_memo_html(self, tmp_path):
        md = "# Memo Title\n\nBody"
        out = tmp_path / "memo.html"
        config = {"theme": "navy", "doctype": "memo"}
        fm = {"memo_to": "All Staff", "memo_from": "Director",
              "memo_subject": "Test Subject"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "MEMORANDUM" in content
        assert "memo-header" in content
        assert "All Staff" in content

    def test_doctype_acm_paper_html(self, tmp_path):
        md = "# Paper Title\n\n## Introduction\n\nContent"
        out = tmp_path / "acm.html"
        config = {"theme": "navy", "doctype": "acm-paper"}
        fm = {"paper_title": "Paper Title", "paper_author": "Author Name",
              "paper_abstract": "This is the abstract."}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "acm-paper" in content
        assert "column-count" in content
        assert "Author Name" in content
        assert "Abstract" in content

    def test_doctype_presentation_html(self, tmp_path):
        md = "# Title Slide\n\nContent\n\n## Slide 2\n\nMore content"
        out = tmp_path / "slides.html"
        config = {"theme": "coral", "doctype": "presentation"}
        render_html(md, out, config, {})
        content = out.read_text()
        assert 'class="slide' in content
        assert "title-slide" in content
        assert "slide-number" in content

    def test_custom_css(self, tmp_path):
        css_file = tmp_path / "custom.css"
        css_file.write_text("body { background: hotpink; }")
        md = "# Test\n\nContent"
        out = tmp_path / "output.html"
        config = {"theme": "navy", "css": str(css_file)}
        render_html(md, out, config, {})
        content = out.read_text()
        assert "hotpink" in content

    def test_custom_css_inline(self, tmp_path):
        md = "# Test\n\nContent"
        out = tmp_path / "output.html"
        config = {"theme": "navy", "css": "body { color: purple; }"}
        render_html(md, out, config, {})
        content = out.read_text()
        assert "purple" in content

    def test_all_doctypes_render(self, tmp_path):
        """Every registered doctype should produce HTML without errors."""
        md = "# Test\n\n## Section\n\nParagraph with $x^2$ math.\n\n| A | B |\n|---|---|\n| 1 | 2 |"
        for dt in DOCTYPES:
            out = tmp_path / f"test_{dt}.html"
            config = {"theme": "navy", "doctype": dt}
            render_html(md, out, config, {})
            content = out.read_text()
            assert len(content) > 100, f"Output for {dt} too small"
            assert "<html" in content, f"No <html> in {dt} output"

    def test_all_themes_render(self, tmp_path):
        """Every registered theme should produce HTML without errors."""
        md = "# Test\n\nContent"
        for theme_name in THEMES:
            out = tmp_path / f"test_{theme_name}.html"
            config = {"theme": theme_name}
            render_html(md, out, config, {})
            content = out.read_text()
            assert len(content) > 100, f"Output for theme {theme_name} too small"


# ===== Integration: render DOCX =====

class TestRenderDOCX:
    def test_basic_docx_render(self, tmp_path):
        md = "# Test Document\n\n## Section\n\nParagraph with $E=mc^2$ math."
        out = tmp_path / "output.docx"
        config = {"theme": "navy", "format": "docx"}
        render_docx(md, out, config, {})
        assert out.exists()
        assert out.stat().st_size > 1000  # DOCX should be at least a few KB

    def test_docx_with_header_footer(self, tmp_path):
        md = "# Test\n\nContent"
        out = tmp_path / "output.docx"
        config = {
            "theme": "navy",
            "docx_header": "Author Name",
            "docx_footer": "Page {page} of {numpages}",
        }
        render_docx(md, out, config, {})
        assert out.exists()
        assert out.stat().st_size > 1000


# ===== CLI integration =====

class TestCLI:
    def test_cli_basic_html(self, tmp_path):
        md = tmp_path / "test.md"
        md.write_text("# CLI Test\n\nContent")
        out = tmp_path / "output.html"
        result = subprocess.run(
            [sys.executable, str(RENDER_PY), str(md), "-o", str(out),
             "--theme", "navy", "--format", "html"],
            capture_output=True, text=True,
        )
        assert result.returncode == 0
        assert out.exists()
        assert "CLI Test" in out.read_text()

    def test_cli_doctype(self, tmp_path):
        md = tmp_path / "test.md"
        md.write_text("# Report\n\n## Section\n\nContent")
        out = tmp_path / "report.html"
        result = subprocess.run(
            [sys.executable, str(RENDER_PY), str(md), "-o", str(out),
             "--doctype", "report", "--format", "html"],
            capture_output=True, text=True,
        )
        assert result.returncode == 0
        assert out.exists()
        content = out.read_text()
        assert "report-cover" in content or "report" in content.lower()

    def test_cli_config_file(self, tmp_path):
        md = tmp_path / "test.md"
        md.write_text("# Config Test\n\nContent")
        cfg = tmp_path / "config.yaml"
        cfg.write_text("theme: sage\nformat: html")
        out = tmp_path / "output.html"
        result = subprocess.run(
            [sys.executable, str(RENDER_PY), str(md), "-o", str(out),
             "--config", str(cfg)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0
        assert out.exists()
        content = out.read_text()
        assert "sage" in content.lower() or "--sage" in content.lower() or \
               "4a6b4a" in content  # sage theme color

    def test_cli_frontmatter(self, tmp_path):
        md = tmp_path / "test.md"
        md.write_text(
            "---\ntitle: Frontmatter Test\ndoctype: memo\n"
            "memo_to: Recipient\nmemo_from: Sender\nmemo_subject: Subject\n---\n"
            "# Memo Body\n\nContent"
        )
        out = tmp_path / "output.html"
        result = subprocess.run(
            [sys.executable, str(RENDER_PY), str(md), "-o", str(out),
             "--format", "html"],
            capture_output=True, text=True,
        )
        assert result.returncode == 0
        content = out.read_text()
        assert "MEMORANDUM" in content
        assert "Recipient" in content
        assert "Subject" in content

    def test_cli_no_input_error(self):
        result = subprocess.run(
            [sys.executable, str(RENDER_PY)],
            capture_output=True, text=True,
        )
        assert result.returncode != 0

    def test_cli_batch_mode(self, tmp_path):
        md1 = tmp_path / "file1.md"
        md2 = tmp_path / "file2.md"
        md1.write_text("# File 1\n\nContent 1")
        md2.write_text("# File 2\n\nContent 2")
        out_dir = tmp_path / "batch_output"
        result = subprocess.run(
            [sys.executable, str(RENDER_PY), str(tmp_path),
             "--output-dir", str(out_dir), "--format", "html"],
            capture_output=True, text=True,
        )
        assert result.returncode == 0
        assert (out_dir / "file1.html").exists()
        assert (out_dir / "file2.html").exists()