"""
Document type profile tests for md-renderer v4.0.

Verifies that each document type profile loads correctly, applies the right
configuration, and produces output with the expected doctype-specific HTML
structure.
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from render import (
    load_doctype_profile,
    render_html,
    DOCTYPES,
    DOCTYPE_CSS,
)

TEST_DIR = Path(__file__).parent.parent


class TestProfileLoading:
    """Each profile should load and have the required fields."""

    @pytest.mark.parametrize("doctype", sorted(DOCTYPES))
    def test_profile_loads(self, doctype):
        profile = load_doctype_profile(doctype)
        assert profile != {}, f"Profile '{doctype}' failed to load"
        assert profile["doctype"] == doctype

    @pytest.mark.parametrize("doctype", sorted(DOCTYPES))
    def test_profile_has_theme(self, doctype):
        profile = load_doctype_profile(doctype)
        assert "theme" in profile
        assert profile["theme"] is not None

    @pytest.mark.parametrize("doctype", sorted(DOCTYPES))
    def test_profile_has_format(self, doctype):
        profile = load_doctype_profile(doctype)
        assert "format" in profile

    @pytest.mark.parametrize("doctype", sorted(DOCTYPES))
    def test_profile_has_body_size(self, doctype):
        profile = load_doctype_profile(doctype)
        assert "body_size" in profile
        assert profile["body_size"] is not None

    @pytest.mark.parametrize("doctype", sorted(DOCTYPES))
    def test_profile_has_page_size(self, doctype):
        profile = load_doctype_profile(doctype)
        assert "page_size" in profile


class TestDoctypeCSS:
    """Each doctype should have a corresponding CSS file."""

    @pytest.mark.parametrize("doctype", sorted(DOCTYPES))
    def test_css_file_exists(self, doctype):
        css_file = DOCTYPE_CSS.get(doctype)
        assert css_file is not None, f"No CSS mapping for '{doctype}'"
        css_path = TEST_DIR / "styles" / css_file
        assert css_path.exists(), f"CSS file {css_file} not found for '{doctype}'"

    @pytest.mark.parametrize("doctype", sorted(DOCTYPES))
    def test_css_file_non_empty(self, doctype):
        css_file = DOCTYPE_CSS.get(doctype)
        css_path = TEST_DIR / "styles" / css_file
        content = css_path.read_text()
        assert len(content) > 50, f"CSS file {css_file} suspiciously small"


class TestDoctypeHTMLOutput:
    """Each doctype should produce HTML with expected structural elements."""

    def test_letter_has_letter_header(self, tmp_path):
        md = "# Dear Sir\n\nBody of the letter."
        out = tmp_path / "letter.html"
        config = {"theme": "navy", "doctype": "letter", "no_katex": True}
        fm = {"sender_name": "Sender", "recipient_name": "Recipient",
              "subject_line": "Subject", "salutation": "Dear Sir,"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "letter-header" in content
        assert "letter-sender" in content
        assert "letter-recipient" in content
        assert "letter-subject" in content
        assert "Sender" in content
        assert "Recipient" in content

    def test_memo_has_memo_header(self, tmp_path):
        md = "# Memo\n\nBody"
        out = tmp_path / "memo.html"
        config = {"theme": "navy", "doctype": "memo"}
        fm = {"memo_to": "All", "memo_from": "Boss", "memo_subject": "Test"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "MEMORANDUM" in content
        assert "memo-header" in content
        assert "memo-meta" in content

    def test_report_has_cover_page(self, tmp_path):
        md = "# Report Title\n\n## Section\n\nContent"
        out = tmp_path / "report.html"
        config = {"theme": "navy", "doctype": "report"}
        fm = {"report_title": "Report Title", "report_author": "Author",
              "report_date": "30 Jul 2026"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "report-cover" in content
        assert "Report Title" in content
        assert "Author" in content

    def test_acm_paper_two_column(self, tmp_path):
        md = "# Paper\n\n## Intro\n\nContent"
        out = tmp_path / "acm.html"
        config = {"theme": "navy", "doctype": "acm-paper"}
        fm = {"paper_title": "Paper", "paper_author": "Author",
              "paper_abstract": "Abstract text"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "acm-paper" in content
        assert "column-count" in content
        assert "paper-abstract" in content

    def test_math_paper_has_abstract(self, tmp_path):
        md = "# Math Paper\n\n## Section\n\n$$E=mc^2$$"
        out = tmp_path / "math.html"
        config = {"theme": "mist", "doctype": "math-paper"}
        fm = {"paper_title": "Math Paper", "paper_author": "Mathematician",
              "paper_abstract": "We prove stuff."}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "paper-title-block" in content
        assert "paper-abstract" in content
        assert "We prove stuff" in content

    def test_financial_projection_landscape(self, tmp_path):
        md = "# Projections\n\n| Q1 | Q2 |\n|---|---|\n| 100 | 200 |"
        out = tmp_path / "fin.html"
        config = {"theme": "sage", "doctype": "financial-projection"}
        fm = {"proj_title": "Q3 Projections", "proj_company": "Acme Corp",
              "proj_currency": "INR"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "landscape" in content.lower()
        assert "Acme Corp" in content

    def test_spreadsheet_has_wrapper(self, tmp_path):
        md = "# Sheet\n\n| A | B |\n|---|---|\n| 1 | 2 |"
        out = tmp_path / "sheet.html"
        config = {"theme": "sage", "doctype": "spreadsheet"}
        render_html(md, out, config, {})
        content = out.read_text()
        assert "spreadsheet-wrapper" in content

    def test_presentation_has_slides(self, tmp_path):
        md = "# Title\n\nContent\n\n## Slide 2\n\nMore"
        out = tmp_path / "slides.html"
        config = {"theme": "coral", "doctype": "presentation"}
        render_html(md, out, config, {})
        content = out.read_text()
        assert 'class="slide' in content
        assert "title-slide" in content

    def test_case_study_has_header(self, tmp_path):
        md = "# Case Study: XYZ Corp\n\n## Analysis\n\nContent"
        out = tmp_path / "case.html"
        config = {"theme": "navy", "doctype": "case-study"}
        fm = {"case_course": "MBA 601", "case_author": "Student",
              "case_date": "Jul 2026"}
        render_html(md, out, config, fm)
        content = out.read_text()
        assert "case-study-header" in content
        assert "MBA 601" in content
        assert "Student" in content


class TestProfileOverrides:
    """CLI/config should override profile values."""

    def test_theme_override(self, tmp_path):
        """Profile says 'navy' but CLI says 'mist' → mist wins."""
        md = "# Test\n\nContent"
        out = tmp_path / "output.html"
        config = {"theme": "mist", "doctype": "report"}
        # report profile has theme: navy, but we pass mist
        render_html(md, out, config, {})
        content = out.read_text()
        assert "2b4a5c" in content  # mist theme primary color

    def test_no_katex_override(self, tmp_path):
        """Profile has no_katex: true for letter, but we override to false."""
        md = "# Letter\n\n$E=mc^2$"
        out = tmp_path / "letter.html"
        config = {"theme": "navy", "doctype": "letter", "no_katex": False}
        render_html(md, out, config, {})
        content = out.read_text()
        # KaTeX is inlined, so check for its content markers
        assert "renderMathInElement" in content  # KaTeX auto-render function
        assert "katex" in content.lower()  # KaTeX CSS classes present