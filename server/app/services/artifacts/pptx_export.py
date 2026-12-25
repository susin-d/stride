"""PowerPoint export — single responsibility: turning slides into an editable .pptx file.

Titles and lists use PowerPoint's own placeholders, so the outline view, screen readers and later
theme changes work.
"""

import io
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

from app.services.artifacts import slide_design as design
from app.services.artifacts.markdown_blocks import inline_runs

_FONT = "Calibri"
_CODE_FONT = "Consolas"
_LINK_SCHEMES = ("http://", "https://", "mailto:")
# Slide layouts of the default template
_LAYOUTS = {"opening": 0, "bullets": 1, "columns": 3, "table": 5, "quote": 5}
_HEADER_TEXT = {"ink": "12161D"}  # on the accent color; white on all other themes


def _color(value: str) -> RGBColor:
    return RGBColor.from_string(value)


def _place(shape, left: float, top: float, width: float, height: float) -> None:
    shape.left, shape.top, shape.width, shape.height = Pt(left), Pt(top), Pt(width), Pt(height)


def _write(paragraph, text: str, size: int, color: str, bold: bool = False, italic: bool = False) -> None:
    for part in inline_runs(text):
        run = paragraph.add_run()
        run.text = part.text.replace("\n", "\v")
        run.font.name = _CODE_FONT if part.code else _FONT
        run.font.size = Pt(size)
        run.font.bold = bold or part.bold
        run.font.italic = italic or part.italic
        if part.url and part.url.startswith(_LINK_SCHEMES):
            run.hyperlink.address = part.url
        else:
            run.font.color.rgb = _color(color)


def _prepare(frame, anchor=MSO_ANCHOR.TOP) -> None:
    frame.word_wrap = True
    frame.vertical_anchor = anchor
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0


def _without_bullet(paragraph) -> None:
    properties = paragraph._p.get_or_add_pPr()
    properties.set("marL", "0")
    properties.set("indent", "0")
    properties.append(OxmlElement("a:buNone"))


def _next_paragraph(frame, size: int):
    """The empty first paragraph of a new text frame, then new ones."""
    first = frame.paragraphs[0]
    paragraph = first if len(frame.paragraphs) == 1 and not first.runs else frame.add_paragraph()
    paragraph.line_spacing = 1.0
    paragraph.space_before = Pt(0)
    paragraph.space_after = Pt(size * design.PARAGRAPH_GAP)
    return paragraph


class _SlideWriter:
    def __init__(self, presentation, theme: str, content: dict[str, Any], number: int):
        self.content = content
        self.look = design.slide_look(content)
        self.colors = design.SLIDE_THEMES[theme]
        self.header_text = _HEADER_TEXT.get(theme, "FFFFFF")
        self.slide = presentation.slides.add_slide(presentation.slide_layouts[_LAYOUTS[self.look.layout]])
        self.number = number

    def write(self) -> None:
        fill = self.slide.background.fill
        fill.solid()
        fill.fore_color.rgb = _color(self.colors["background"])
        getattr(self, f"_{self.look.layout}")()
        if self.look.layout != "opening":
            self._page_number()
        # Unused placeholders would show "Click to add text" in the editor
        for placeholder in list(self.slide.placeholders):
            if not placeholder.text_frame.text:
                placeholder._element.getparent().remove(placeholder._element)
        if notes := self.content.get("notes"):
            self.slide.notes_slide.notes_text_frame.text = notes

    def _bar(self, top: float) -> None:
        bar = self.slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(design.MARGIN), Pt(top), Pt(56), Pt(5))
        bar.fill.solid()
        bar.fill.fore_color.rgb = _color(self.colors["accent"])
        bar.line.fill.background()

    def _title(self) -> None:
        shape = self.slide.shapes.title
        _place(shape, design.MARGIN, design.TITLE_TOP, design.CONTENT_WIDTH, design.TITLE_HEIGHT)
        _prepare(shape.text_frame, MSO_ANCHOR.MIDDLE)
        title = self.content.get("title")
        if title:
            paragraph = shape.text_frame.paragraphs[0]
            paragraph.alignment = PP_ALIGN.LEFT
            _write(paragraph, title, self.look.title_size, self.colors["text"], bold=True)
            self._bar(design.TITLE_TOP - 14)

    def _opening(self) -> None:
        title = self.slide.shapes.title
        _place(title, design.MARGIN, 130, design.CONTENT_WIDTH, 200)
        _prepare(title.text_frame, MSO_ANCHOR.BOTTOM)
        title.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
        _write(title.text_frame.paragraphs[0], self.content["title"], self.look.title_size, self.colors["text"], bold=True)
        self._bar(346)
        if subtitle := self.content.get("subtitle"):
            shape = self.slide.placeholders[1]
            _place(shape, design.MARGIN, 368, design.CONTENT_WIDTH, 110)
            _prepare(shape.text_frame)
            shape.text_frame.paragraphs[0].alignment = PP_ALIGN.LEFT
            _write(shape.text_frame.paragraphs[0], subtitle, self.look.text_size, self.colors["muted"])

    def _list(self, shape, left: float, width: float, heading: str, heading_color: str, bullets: list[str]) -> None:
        _place(shape, left, design.BODY_TOP, width, design.BODY_HEIGHT)
        frame = shape.text_frame
        _prepare(frame)
        size = self.look.text_size
        if heading:
            paragraph = _next_paragraph(frame, size)
            _write(paragraph, heading, size, heading_color, bold=self.look.layout == "columns")
            _without_bullet(paragraph)
        for bullet in bullets:
            _write(_next_paragraph(frame, size), bullet, size, self.colors["text"])

    def _bullets(self) -> None:
        self._title()
        body = self.slide.placeholders[1]
        subtitle = self.content.get("subtitle", "")
        self._list(body, design.MARGIN, design.CONTENT_WIDTH, subtitle, self.colors["muted"], self.content["bullets"])

    def _columns(self) -> None:
        self._title()
        placeholders = (self.slide.placeholders[1], self.slide.placeholders[2])
        for index, (shape, column) in enumerate(zip(placeholders, self.content["columns"])):
            left = design.MARGIN + index * (design.COLUMN_WIDTH + design.COLUMN_GAP)
            heading, bullets = column.get("heading", ""), column.get("bullets", [])
            self._list(shape, left, design.COLUMN_WIDTH, heading, self.colors["accent"], bullets)

    def _table(self) -> None:
        self._title()
        table_content = self.content["table"]
        rows = [table_content["columns"], *table_content.get("rows", [])]
        frame = self.slide.shapes.add_table(
            len(rows), len(rows[0]), Pt(design.MARGIN), Pt(design.BODY_TOP), Pt(design.CONTENT_WIDTH), Pt(28 * len(rows))
        )
        for row_index, row in enumerate(rows):
            for column_index, text in enumerate(row):
                cell = frame.table.cell(row_index, column_index)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                is_header = row_index == 0
                fill = "accent" if is_header else "panel" if row_index % 2 == 0 else "background"
                cell.fill.fore_color.rgb = _color(self.colors[fill])
                color = self.header_text if is_header else self.colors["text"]
                _write(cell.text_frame.paragraphs[0], text, self.look.text_size, color, bold=is_header)

    def _quote(self) -> None:
        self._title()
        box = self.slide.shapes.add_textbox(
            Pt(design.MARGIN), Pt(design.BODY_TOP), Pt(design.CONTENT_WIDTH), Pt(design.BODY_HEIGHT)
        )
        _prepare(box.text_frame, MSO_ANCHOR.MIDDLE)
        size = self.look.text_size
        paragraph = _next_paragraph(box.text_frame, size)
        _write(paragraph, f"“{self.content['quote'].strip(' \"“”')}”", size, self.colors["text"], italic=True)
        if author := self.content.get("quote_author"):
            _write(_next_paragraph(box.text_frame, size), f"— {author}", 18, self.colors["accent"], bold=True)

    def _page_number(self) -> None:
        box = self.slide.shapes.add_textbox(Pt(design.SLIDE_WIDTH - design.MARGIN - 60), Pt(500), Pt(60), Pt(20))
        _prepare(box.text_frame)
        box.text_frame.paragraphs[0].alignment = PP_ALIGN.RIGHT
        _write(box.text_frame.paragraphs[0], str(self.number), 11, self.colors["muted"])


def _make_wide(presentation) -> None:
    """The default template is 4:3; its layouts are stretched so that slides added later fit as well."""
    ratio = Pt(design.SLIDE_WIDTH) / presentation.slide_width
    height_ratio = Pt(design.SLIDE_HEIGHT) / presentation.slide_height
    master = presentation.slide_master
    for shape in [*master.shapes, *(shape for layout in master.slide_layouts for shape in layout.shapes)]:
        if shape._element.spPr.xfrm is None:
            continue  # takes the position from the master
        shape.left, shape.width = int(shape.left * ratio), int(shape.width * ratio)
        shape.top, shape.height = int(shape.top * height_ratio), int(shape.height * height_ratio)
    presentation.slide_width, presentation.slide_height = Pt(design.SLIDE_WIDTH), Pt(design.SLIDE_HEIGHT)


def export_pptx(title: str, content: dict[str, Any]) -> bytes:
    presentation = Presentation()
    presentation.core_properties.title = title
    presentation.core_properties.author = ""
    _make_wide(presentation)
    theme = content.get("theme", design.DEFAULT_THEME)
    for number, slide in enumerate(content["slides"], start=1):
        _SlideWriter(presentation, theme, slide, number).write()
    file = io.BytesIO()
    presentation.save(file)
    return file.getvalue()
