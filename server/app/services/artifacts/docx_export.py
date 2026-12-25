"""Word export — single responsibility: turning a document's Markdown into a .docx file."""

import io

from docx import Document
from docx.enum.text import WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from app.services.artifacts.markdown_blocks import Block, Run, inline_runs, parse_blocks

_FONT = "Calibri"
_CODE_FONT = "Consolas"
_BODY_SIZE = Pt(11)
_CODE_SIZE = Pt(9.5)
_TEXT_COLOR = RGBColor(0x1B, 0x1F, 0x24)
_LINK_COLOR = RGBColor(0x1F, 0x5F, 0xBF)
_SHADE = "F1F4F8"
_MAX_LIST_LEVEL = 2  # Word's own list styles go three levels deep
_LINK_SCHEMES = ("http://", "https://", "mailto:")


def _shade(properties) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:fill"), _SHADE)
    properties.append(shading)


def _add_run(paragraph, run: Run, bold: bool) -> None:
    word_run = paragraph.add_run()
    for index, line in enumerate(run.text.split("\n")):
        if index:
            word_run.add_break(WD_BREAK.LINE)
        word_run.add_text(line)
    word_run.bold = (run.bold or bold) or None
    word_run.italic = run.italic or None
    word_run.font.strike = run.strike or None
    if run.code:
        word_run.font.name = _CODE_FONT
    if run.url and run.url.startswith(_LINK_SCHEMES):
        word_run.font.color.rgb = _LINK_COLOR
        word_run.font.underline = True
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), paragraph.part.relate_to(run.url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
        link.append(word_run._r)
        paragraph._p.append(link)


def _add_text(paragraph, text: str, bold: bool = False) -> None:
    for run in inline_runs(text):
        _add_run(paragraph, run, bold)


class _ListNumbers:
    """Word counts on over all lists of a style, so every list gets a numbering of its own.

    It starts with the number in the text, because a paragraph between two items splits a list.
    """

    def __init__(self, document):
        self._document = document
        self._numbers: dict[tuple[int, str], int] = {}

    def apply(self, paragraph, block: Block) -> None:
        style = paragraph.style
        key = (block.list_number, style.name)
        if key not in self._numbers:
            numbering = self._document.part.numbering_part.numbering_definitions._numbering
            style_number = style.element.pPr.numPr.numId.val
            own = numbering.add_num(numbering.num_having_numId(style_number).abstractNumId.val)
            own.add_lvlOverride(ilvl=0).add_startOverride(block.number)
            self._numbers[key] = own.numId
        properties = paragraph._p.get_or_add_pPr().get_or_add_numPr()
        properties.get_or_add_numId().val = self._numbers[key]
        properties.get_or_add_ilvl().val = 0


def _list_style(block: Block) -> str:
    level = min(block.level, _MAX_LIST_LEVEL)
    name = "List Number" if block.ordered else "List Bullet"
    return f"{name} {level + 1}" if level else name


def _add_table(document, rows: list[list[str]]) -> None:
    table = document.add_table(rows=len(rows), cols=len(rows[0]))
    table.style = "Table Grid"
    for row_index, row in enumerate(rows):
        for column_index, text in enumerate(row):
            cell = table.cell(row_index, column_index)
            _add_text(cell.paragraphs[0], text, bold=row_index == 0)
            if row_index == 0:
                _shade(cell._tc.get_or_add_tcPr())
    # The header is repeated when the table goes on to the next page
    header = OxmlElement("w:tblHeader")
    table.rows[0]._tr.get_or_add_trPr().append(header)
    document.add_paragraph()


def _add_code(document, text: str) -> None:
    paragraph = document.add_paragraph()
    _shade(paragraph._p.get_or_add_pPr())
    _add_run(paragraph, Run(text, code=True), bold=False)
    for run in paragraph.runs:
        run.font.size = _CODE_SIZE


def _add_rule(document) -> None:
    borders = OxmlElement("w:pBdr")
    line = OxmlElement("w:bottom")
    for name, value in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "C5CCD6")):
        line.set(qn(f"w:{name}"), value)
    borders.append(line)
    document.add_paragraph()._p.get_or_add_pPr().append(borders)


def _add_block(document, block: Block, numbers: _ListNumbers) -> None:
    if block.kind == "heading":
        _add_text(document.add_heading(level=block.level), block.text)
    elif block.kind == "item":
        paragraph = document.add_paragraph(style=_list_style(block))
        if block.ordered:
            numbers.apply(paragraph, block)
        _add_text(paragraph, block.text)
    elif block.kind == "table":
        _add_table(document, block.rows)
    elif block.kind == "quote":
        _add_text(document.add_paragraph(style="Intense Quote"), block.text)
    elif block.kind == "code":
        _add_code(document, block.text)
    elif block.kind == "rule":
        _add_rule(document)
    else:
        _add_text(document.add_paragraph(), block.text)


def _set_styles(document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = _FONT
    normal.font.size = _BODY_SIZE
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.15
    for name in ("Title", *(f"Heading {level}" for level in range(1, 7))):
        style = document.styles[name]
        style.font.name = _FONT
        style.font.color.rgb = _TEXT_COLOR
        # The template's theme font would win over the name set above
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for attribute in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{attribute}"), None)


def export_docx(title: str, markdown: str) -> bytes:
    document = Document()
    document.core_properties.title = title
    document.core_properties.author = ""
    _set_styles(document)
    blocks = parse_blocks(markdown)
    starts_with_title = blocks and blocks[0].kind == "heading" and blocks[0].level == 1
    _add_text(document.add_paragraph(style="Title"), blocks.pop(0).text if starts_with_title else title)
    numbers = _ListNumbers(document)
    for block in blocks:
        _add_block(document, block, numbers)
    file = io.BytesIO()
    document.save(file)
    return file.getvalue()


