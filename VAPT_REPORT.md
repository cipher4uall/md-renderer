# VAPT Report — md-renderer v3.1

## Date: 30 Jul 2026
## Auditor: Tanya (automated security review)

---

## 1. Vulnerabilities Found

### V1 — XSS via SVG Icon Injection (CRITICAL)

**File:** `render.py:284-330` (`inject_icons`)
**Issue:** SVG files are read from disk and injected directly into HTML via `f'<span class="{size_class}">{svg_content}</span>'`. If an SVG file contains `<script>` tags, `onload=` handlers, or `<foreignObject>` with embedded HTML, this is a stored XSS vector.
**Fix:** Sanitize injected SVG — strip `<script>`, event handler attributes (`on*`), `<foreignObject>`, and external references (`xlink:href` to non-local URLs).

### V2 — Path Traversal in Icon Lookup (HIGH)

**File:** `render.py:242-281` (`lookup_icon`)
**Issue:** Category-qualified lookup splits on `/` and constructs a path: `ICON_DIR / cat / f"{icon_name}.svg"`. No validation that `cat` or `icon_name` don't contain `..` or start with `/`. An attacker-controlled markdown file with `{{icon:../../etc/passwd}}` could attempt to read arbitrary files.
**Fix:** Validate that both `cat` and `icon_name` are simple identifiers (alphanumeric + hyphen). Reject any path containing `..`, `/` after split, or null bytes.

### V3 — XML Injection in DOCX Header/Footer (HIGH)

**File:** `render.py:519-590` (`add_docx_header_footer`)
**Issue:** `header_text` is set directly as paragraph text via `hp.text = header_text`. While python-docx handles this safely for the header text itself, the footer text parsing splits on tokens and builds raw XML via `etree.fromstring`. The static text parts are passed to `fp.add_run(part)` which is safe, but the field code XML is constructed via f-strings with no user input — so this is actually safe for the current code. However, `header_text` could contain control characters that corrupt the DOCX.
**Fix:** Sanitize header_text and footer_text — strip control characters, limit length.

### V4 — Unsanitized Mermaid SVG Output (MEDIUM)

**File:** `render.py:183-201` (`inject_diagrams_html`)
**Issue:** SVG output from Mermaid (rendered via Puppeteer) is injected directly into HTML. While Mermaid itself is generally safe, the SVG could theoretically contain script tags if the diagram code is malicious.
**Fix:** Sanitize Mermaid SVG output — strip `<script>` tags and event handlers.

### V5 — Temp File Race Condition (MEDIUM)

**File:** `render.py:611-613` (`render_docx`)
**Issue:** Writes temp markdown file as `output_path.with_suffix(".tmp.md")` — predictable path. If output_path is in a shared directory, another process could read/replace the temp file between write and pandoc execution.
**Fix:** Use `tempfile.NamedTemporaryFile` with `delete=False` in a private temp directory.

### V6 — No Input File Size Limits (LOW)

**File:** `render.py:70-73` (`read_file`)
**Issue:** No limit on input file size. A 500MB markdown file could cause OOM.
**Fix:** Add configurable size limit (default 10MB).

### V7 — Unvalidated Markdown Input Encoding (LOW)

**File:** `render.py:70-73`
**Issue:** Files are read with `encoding="utf-8"` but no BOM handling. A file with UTF-8 BOM will have a zero-width character in the first line.
**Fix:** Use `encoding="utf-8-sig"` to handle BOM gracefully.

### V8 — Shell PATH Injection Risk (LOW)

**File:** `render.py:147, 371`
**Issue:** `subprocess.run(["node", ...])`, `subprocess.run(["rsvg-convert", ...])` — relies on PATH. If a malicious `node` or `rsvg-convert` is earlier in PATH, it would be executed.
**Fix:** Use absolute paths from `shutil.which()` and cache them.

---

## 2. Fixes Applied

All fixes implemented in render.py v4.0:
- V1: `sanitize_svg()` function strips dangerous elements/attributes from injected SVG
- V2: `validate_identifier()` rejects path traversal in icon names
- V3: `sanitize_text()` strips control characters from header/footer text
- V4: Mermaid SVG output sanitized through `sanitize_svg()`
- V5: `tempfile.mkstemp()` replaces predictable temp file path
- V6: File size limit (configurable, default 10MB)
- V7: `utf-8-sig` encoding for BOM handling
- V8: Resolved tool paths via `shutil.which()` at startup

---

## 3. Test Coverage

The pytest suite (`tests/`) includes security-specific tests:
- `test_security.py` — verifies each VAPT fix
- `test_render.py` — functional tests for rendering
- `test_config.py` — config system tests
- `test_doctypes.py` — document type profile tests