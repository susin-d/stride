"""Word and PowerPoint files are opened again to see that they contain what was written."""

import io

from docx import Document
from pptx import Presentation

from app.schemas.eve_artifact import PresentationContent
from app.services.artifacts.docx_export import export_docx
from app.services.artifacts.markdown_blocks import Run, inline_runs, parse_blocks
from app.services.artifacts.pptx_export import export_pptx
from app.services.artifacts.slide_design import SLIDE_THEMES, slide_look

MARKDOWN = """# Annual report

Revenue **grew by 12%**, see [the numbers](https://example.com/numbers) and `total()`.

## Steps

1. First
   - Detail
2. Second

A paragraph.

1. New list

| Region | Sales |
|---|---|
| North | 10 \\| 11 |
| South |

> A quoted line

```python
print("hi")
```
"""


def _document():
    return Document(io.BytesIO(export_docx("Annual report", MARKDOWN)))


def test_word_file_has_real_headings_lists_and_tables():
    document = _document()
    styles = [(p.style.name, p.text) for p in document.paragraphs if p.text]
    assert styles[0] == ("Title", "Annual report")
    assert ("Heading 2", "Steps") in styles
    assert ("List Number", "First") in styles
    assert ("List Bullet 2", "Detail") in styles
    assert ("Intense Quote", "A quoted line") in styles
    assert 'print("hi")' in [text for _, text in styles]
    # The title is not written twice
    assert [text for _, text in styles].count("Annual report") == 1
    rows = [[cell.text for cell in row.cells] for row in document.tables[0].rows]
    assert rows == [["Region", "Sales"], ["North", "10 | 11"], ["South", ""]]


def test_word_file_keeps_formatting_and_links():
    paragraph = next(p for p in _document().paragraphs if p.text.startswith("Revenue"))
    assert [run.text for run in paragraph.runs if run.bold] == ["grew by 12%"]
    assert [(link.text, link.address) for link in paragraph.hyperlinks] == [("the numbers", "https://example.com/numbers")]


def test_each_numbered_list_starts_with_its_own_number():
    numbered = [p for p in _document().paragraphs if p.style.name == "List Number"]
    first, second, other = (p._p.pPr.numPr.numId.val for p in numbered)
    assert first == second != other


def test_unsafe_links_become_text():
    document = Document(io.BytesIO(export_docx("x", "[click](javascript:alert(1)) here")))
    assert not document.paragraphs[1].hyperlinks


def test_inline_formatting():
    assert inline_runs("a **b *c*** d") == [Run("a "), Run("b ", bold=True), Run("c", bold=True, italic=True), Run(" d")]
    assert inline_runs("snake_case_name 2*3*4 \\*x\\*")[0].text.startswith("snake_case_name")


def test_lines_belong_to_one_paragraph_until_a_blank_line():
    assert [(b.kind, b.text) for b in parse_blocks("one\ntwo\n\nthree")] == [("paragraph", "one\ntwo"), ("paragraph", "three")]


SLIDES = [
    {"title": "Solar power", "subtitle": "What it costs"},
    {"title": "Costs fell by half", "bullets": ["**Panels** are cheap", "Storage is next"], "notes": "Say it slowly."},
    {"title": "Two options", "columns": [{"heading": "Rent", "bullets": ["No capital"]}, {"heading": "Buy", "bullets": ["Pays back"]}]},
    {"title": "Numbers", "table": {"columns": ["Year", "Cost"], "rows": [[2024, 10.5], [2025]]}},
    {"quote": "The sun sends no bill.", "quote_author": "Franz Alt"},
]


def _texts(slide):
    return [shape.text_frame.text for shape in slide.shapes if shape.has_text_frame and shape.text_frame.text]


def test_presentation_has_titles_text_tables_and_notes():
    for theme in SLIDE_THEMES:
        content = PresentationContent.model_validate({"theme": theme, "slides": SLIDES}).model_dump(exclude_defaults=True)
        presentation = Presentation(io.BytesIO(export_pptx("Solar", content)))
        opening, bullets, columns, table, quote = presentation.slides
        assert opening.shapes.title.text == "Solar power"
        assert bullets.placeholders[1].text_frame.text == "Panels are cheap\nStorage is next"
        assert bullets.notes_slide.notes_text_frame.text == "Say it slowly."
        assert {"Rent\nNo capital", "Buy\nPays back"} <= set(_texts(columns))
        cells = next(shape for shape in table.shapes if shape.has_table).table
        assert [[cell.text for cell in row.cells] for row in cells.rows] == [["Year", "Cost"], ["2024", "10.5"], ["2025", ""]]
        assert "“The sun sends no bill.”\n— Franz Alt" in _texts(quote)


def test_everything_stays_on_the_slide():
    content = {"slides": SLIDES}
    presentation = Presentation(io.BytesIO(export_pptx("Solar", PresentationContent.model_validate(content).model_dump())))
    for slide in presentation.slides:
        for shape in slide.shapes:
            assert shape.left >= 0 and shape.left + shape.width <= presentation.slide_width
            assert shape.top >= 0 and shape.top + shape.height <= presentation.slide_height


def test_more_text_gets_smaller():
    few = slide_look({"title": "a", "bullets": ["short"]})
    many = slide_look({"title": "a", "bullets": ["a long point " * 12] * 9})
    assert few.text_size > many.text_size
