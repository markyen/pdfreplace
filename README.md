# pdfreplace

`pdfreplace` replaces text in digitally-generated PDFs using PyMuPDF. It searches for matching text, redacts the original content, and inserts replacement text back into the same box while trying to preserve the original font size and font choice.

## Project Layout

```text
pdfreplace/
├── pyproject.toml
├── requirements.txt
├── replace_pdf_text.py
├── src/pdfreplace/
│   ├── cli.py
│   ├── fonts.py
│   ├── replacer.py
│   └── __main__.py
```

## Quick Start

1. Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Install the local package in editable mode so `python -m pdfreplace` and the `pdfreplace` console script work:

```bash
pip install -e .
```

4. Run the unit tests:

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests
```

## Usage

The legacy script still works:

```bash
python replace_pdf_text.py input.pdf output.pdf "old text" "new text"
```

The package entrypoints work too:

```bash
python -m pdfreplace input.pdf output.pdf "old text" "new text"
pdfreplace input.pdf output.pdf "old text" "new text"
```

Optional flags:

```text
--fontname NAME   Fallback font when no source font match is found
--fontsize SIZE   Force the replacement font size
--padding VALUE   Inset applied to the replacement textbox; defaults to 0
--justify MODE    left (default) extends the box to the right edge of the page;
                  right extends the box to the left edge
```

## Font Resolution

When the script infers a font from the source PDF, it resolves replacement fonts in this order:

1. PDF Base-14 fonts supported by PyMuPDF.
2. Installed system fonts discovered from `fc-list` and standard macOS, Linux, or Windows font directories.
3. Lazily downloaded Carlito fonts when the source font is Calibri and Calibri is not installed locally.

Carlito is fetched on demand into the user's font cache so the project does not need to ship Microsoft-compatible fallback fonts in-repo. Set `PDFREPLACE_FONT_CACHE_DIR` if you want to override the default cache location.

## Notes

- This works best on PDFs with selectable text.
- PDF text extraction is imperfect, so unusual encodings, ligatures, or fragmented spans can still affect results.
- `page.search_for(...)` drives the match list, so replacement behavior follows PyMuPDF's PDF text-search semantics.
- Replacement preserves the original font size by expanding horizontally toward the page edge and vertically toward the bottom of the page instead of shrinking text to fit the original match box.
