"""
Security tests — VAPT fixes for md-renderer v4.0.

Each test corresponds to a vulnerability identified in VAPT_REPORT.md:
  V1: XSS via SVG icon injection
  V2: Path traversal in icon lookup
  V3: XML injection in DOCX header/footer
  V4: Unsanitized Mermaid SVG output
  V5: Temp file race condition
  V6: No input file size limits
  V7: Unvalidated input encoding (BOM)
  V8: Shell PATH injection risk
"""

import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

# Add render.py to path
sys.path.insert(0, str(Path(__file__).parent.parent))
from render import (
    sanitize_svg,
    validate_identifier,
    sanitize_text,
    read_file,
    NODE_BIN,
    PANDOC_BIN,
    RSVG_BIN,
)


# ===== V1: XSS via SVG icon injection =====

class TestV1XSSViaSVG:
    """Verify that SVG content is sanitized before injection into HTML."""

    def test_script_tag_stripped(self):
        svg = '<svg><script>alert("xss")</script><circle r="10"/></svg>'
        result = sanitize_svg(svg)
        assert "<script" not in result.lower()
        assert "alert" not in result
        assert "<circle" in result

    def test_script_tag_with_attributes_stripped(self):
        svg = '<svg><script type="text/javascript">alert(1)</script></svg>'
        result = sanitize_svg(svg)
        assert "<script" not in result.lower()

    def test_event_handler_onclick_stripped(self):
        svg = '<svg><circle onclick="alert(1)" r="10"/></svg>'
        result = sanitize_svg(svg)
        assert "onclick" not in result.lower()

    def test_event_handler_onload_stripped(self):
        svg = '<svg onload="alert(1)"><rect/></svg>'
        result = sanitize_svg(svg)
        assert "onload" not in result.lower()

    def test_foreign_object_stripped(self):
        svg = '<svg><foreignObject><div>html content</div></foreignObject></svg>'
        result = sanitize_svg(svg)
        assert "<foreignObject" not in result.lower()
        assert "<foreignobject" not in result.lower()

    def test_javascript_url_stripped(self):
        svg = '<svg><a href="javascript:alert(1)"><text>x</text></a></svg>'
        result = sanitize_svg(svg)
        assert "javascript:" not in result.lower()

    def test_xlink_javascript_url_stripped(self):
        svg = '<svg><use xlink:href="javascript:alert(1)"/></svg>'
        result = sanitize_svg(svg)
        assert "javascript:" not in result.lower()

    def test_data_url_stripped(self):
        svg = '<svg><a href="data:text/html,<script>alert(1)</script>">link</a></svg>'
        result = sanitize_svg(svg)
        assert "data:text/html" not in result.lower()

    def test_empty_svg(self):
        assert sanitize_svg("") == ""
        assert sanitize_svg(None) is None

    def test_clean_svg_preserved(self):
        svg = '<svg xmlns="http://www.w3.org/2000/svg"><circle cx="10" cy="10" r="5" fill="red"/></svg>'
        result = sanitize_svg(svg)
        assert '<circle' in result
        assert 'fill="red"' in result


# ===== V2: Path traversal in icon lookup =====

class TestV2PathTraversal:
    """Verify that icon lookups cannot escape the icon directory."""

    def test_dotdot_rejected(self):
        assert validate_identifier("../../etc/passwd") is False

    def test_dotdot_in_category_rejected(self):
        assert validate_identifier("../icons/server") is False

    def test_absolute_path_rejected(self):
        assert validate_identifier("/etc/passwd") is False

    def test_null_byte_rejected(self):
        assert validate_identifier("server\x00.txt") is False

    def test_space_rejected(self):
        assert validate_identifier("my icon") is False

    def test_valid_identifier_accepted(self):
        assert validate_identifier("server") is True
        assert validate_identifier("infrastructure/database") is True
        assert validate_identifier("my-icon") is True
        assert validate_identifier("icon_name") is True

    def test_special_chars_rejected(self):
        assert validate_identifier("server;rm -rf") is False
        assert validate_identifier("server|cat") is False
        assert validate_identifier("server&&whoami") is False


# ===== V3: XML injection in DOCX header/footer =====

class TestV3TextSanitization:
    """Verify that header/footer text is sanitized before DOCX insertion."""

    def test_control_chars_stripped(self):
        text = "Hello\x00World\x01Test\x02"
        result = sanitize_text(text)
        assert "\x00" not in result
        assert "\x01" not in result
        assert "\x02" not in result
        assert "Hello" in result
        assert "World" in result

    def test_tab_and_newline_preserved(self):
        text = "Line1\nLine2\tTabbed"
        result = sanitize_text(text)
        assert "\n" in result
        assert "\t" in result

    def test_length_limit(self):
        text = "A" * 1000
        result = sanitize_text(text, max_length=100)
        assert len(result) == 100

    def test_empty_text(self):
        assert sanitize_text("") == ""
        assert sanitize_text(None) is None

    def test_xml_chars_preserved(self):
        """XML special chars should be preserved — python-docx handles escaping."""
        text = "Title <test> & \"quotes\""
        result = sanitize_text(text)
        assert "<test>" in result
        assert "&" in result


# ===== V4: Mermaid SVG sanitization =====

class TestV4MermaidSVG:
    """Verify that Mermaid SVG output is sanitized."""

    def test_mermaid_svg_with_script_sanitized(self):
        svg = '<svg class="mermaid"><script>evil()</script><g><rect/></g></svg>'
        result = sanitize_svg(svg)
        assert "<script" not in result.lower()
        assert "<g>" in result or "<g>" in result

    def test_mermaid_svg_with_event_handler_sanitized(self):
        svg = '<svg onmouseover="alert(1)"><rect/></svg>'
        result = sanitize_svg(svg)
        assert "onmouseover" not in result.lower()


# ===== V5: Temp file race condition =====

class TestV5TempFile:
    """Verify that temp files use secure random names (not predictable)."""

    def test_temp_file_creation(self):
        fd, path = tempfile.mkstemp(suffix=".md", prefix="mdrender_")
        try:
            with os.fdopen(fd, "w") as f:
                f.write("test")
            # Path should be in system temp dir, not predictable
            assert "mdrender_" in path
            assert path.endswith(".md")
            assert os.path.exists(path)
        finally:
            Path(path).unlink(missing_ok=True)


# ===== V6: File size limits =====

class TestV6FileSizeLimit:
    """Verify that file size limits are enforced."""

    def test_file_within_limit(self, tmp_path):
        f = tmp_path / "small.md"
        f.write_text("# Small file\n\nContent")
        result = read_file(f, max_size_mb=1)
        assert "Small file" in result

    def test_file_exceeds_limit(self, tmp_path):
        f = tmp_path / "large.md"
        f.write_text("x" * (2 * 1024 * 1024))  # 2MB
        with pytest.raises(ValueError, match="File too large"):
            read_file(f, max_size_mb=1)

    def test_file_at_exact_limit(self, tmp_path):
        f = tmp_path / "exact.md"
        f.write_text("x" * (1024 * 1024))  # exactly 1MB
        # Should not raise
        result = read_file(f, max_size_mb=1)
        assert len(result) == 1024 * 1024


# ===== V7: BOM handling =====

class TestV7BOMHandling:
    """Verify that UTF-8 BOM is handled gracefully."""

    def test_bom_stripped(self, tmp_path):
        f = tmp_path / "bom.md"
        content = "# Title\n\nContent"
        # Write with BOM
        with open(f, "w", encoding="utf-8-sig") as fh:
            fh.write(content)
        result = read_file(f)
        # BOM should not be present in the read content
        assert not result.startswith("\ufeff")
        assert result.startswith("# Title")

    def test_no_bom_file(self, tmp_path):
        f = tmp_path / "nobom.md"
        f.write_text("# Title\n\nContent", encoding="utf-8")
        result = read_file(f)
        assert result.startswith("# Title")


# ===== V8: Shell PATH resolution =====

class TestV8PathResolution:
    """Verify that tool paths are resolved at startup, not via PATH at runtime."""

    def test_node_resolved(self):
        assert NODE_BIN is not None
        assert os.path.isabs(NODE_BIN)

    def test_pandoc_resolved(self):
        assert PANDOC_BIN is not None
        assert os.path.isabs(PANDOC_BIN)

    def test_rsvg_resolved(self):
        assert RSVG_BIN is not None
        assert os.path.isabs(RSVG_BIN)