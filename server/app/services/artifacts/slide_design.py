"""Slide design — single responsibility: colors, layouts and text sizes of a presentation.

The PowerPoint export and the preview in the browser both follow it. All sizes are in points on a
slide of 960 x 540 points.
"""

import math
from dataclasses import dataclass
from typing import Any

SLIDE_WIDTH = 960
SLIDE_HEIGHT = 540
MARGIN = 60
CONTENT_WIDTH = SLIDE_WIDTH - 2 * MARGIN
TITLE_TOP = 48
TITLE_HEIGHT = 72
BODY_TOP = 140
BODY_HEIGHT = 340
COLUMN_GAP = 40
COLUMN_WIDTH = (CONTENT_WIDTH - COLUMN_GAP) // 2

DEFAULT_THEME = "paper"
SLIDE_THEMES: dict[str, dict[str, str]] = {
    "paper": {"background": "FFFFFF", "text": "1B1F24", "muted": "5B6470", "accent": "1F5FBF", "panel": "EEF2F7"},
    "ink": {"background": "12161D", "text": "F3F5F7", "muted": "A9B2BD", "accent": "F2A65A", "panel": "222936"},
    "forest": {"background": "F6F7F2", "text": "1D2A22", "muted": "55665B", "accent": "2F7A4F", "panel": "E4EADF"},
    "clay": {"background": "FBF6F1", "text": "2B211B", "muted": "6F6055", "accent": "B94F28", "panel": "F1E5DA"},
}

LINE_HEIGHT = 1.2
PARAGRAPH_GAP = 0.45  # of the text size
_CHAR_WIDTH = 0.52  # of the text size, on average
_BULLET_INDENT = 1.2  # of the text size
_TITLE_SIZES = (34, 30, 26, 22, 18)
_OPENING_TITLE_SIZES = (54, 46, 38, 32, 26)
_TEXT_SIZES = (26, 24, 22, 20, 18, 16, 14, 12, 11, 10)
_QUOTE_SIZES = (38, 34, 30, 26, 22, 18)
_TABLE_SIZES = (22, 20, 18, 16, 14, 12, 11, 10, 9)
_CELL_PADDING = 12


@dataclass(frozen=True)
class SlideLook:
    layout: str  # opening, bullets, columns, table, quote
    title_size: int
    text_size: int


def _lines(text: str, size: int, width: float) -> int:
    per_line = max(1, int(width / (size * _CHAR_WIDTH)))
    return sum(max(1, math.ceil(len(line) / per_line)) for line in text.split("\n"))


def _largest(sizes: tuple[int, ...], height_at, available: float) -> int:
    return next((size for size in sizes if height_at(size) <= available), sizes[-1])


def _text_size(sizes: tuple[int, ...], text: str, width: float, height: float) -> int:
    return _largest(sizes, lambda size: _lines(text, size, width) * size * LINE_HEIGHT, height)


def _list_height(texts: list[str], size: int, width: float) -> float:
    inner = width - size * _BULLET_INDENT
    return sum((_lines(text, size, inner) * LINE_HEIGHT + PARAGRAPH_GAP) * size for text in texts)


def _table_height(rows: list[list[str]], size: int) -> float:
    width = CONTENT_WIDTH / len(rows[0]) - _CELL_PADDING * 2
    return sum(max(_lines(cell, size, width) for cell in row) * size * LINE_HEIGHT + _CELL_PADDING for row in rows)


def _body_size(slide: dict[str, Any], layout: str) -> int:
    if layout == "columns":
        lists = [[c["heading"]] * bool(c.get("heading")) + c.get("bullets", []) for c in slide["columns"]]
        return _largest(_TEXT_SIZES, lambda s: max(_list_height(texts, s, COLUMN_WIDTH) for texts in lists), BODY_HEIGHT)
    if layout == "table":
        rows = [slide["table"]["columns"], *slide["table"].get("rows", [])]
        return _largest(_TABLE_SIZES, lambda size: _table_height(rows, size), BODY_HEIGHT)
    if layout == "quote":
        return _text_size(_QUOTE_SIZES, slide["quote"], CONTENT_WIDTH, BODY_HEIGHT * 0.75)
    if layout == "bullets":
        texts = [*([slide["subtitle"]] if slide.get("subtitle") else []), *slide["bullets"]]
        return _largest(_TEXT_SIZES, lambda size: _list_height(texts, size, CONTENT_WIDTH), BODY_HEIGHT)
    return _text_size((22, 20, 18, 16), slide.get("subtitle", ""), CONTENT_WIDTH, 100)


def slide_look(slide: dict[str, Any]) -> SlideLook:
    """Choose the layout from what the slide has, and the largest text that fits."""
    layout = next((name for name in ("bullets", "columns", "table", "quote") if slide.get(name)), "opening")
    title = slide.get("title", "")
    if layout == "opening":
        title_size = _text_size(_OPENING_TITLE_SIZES, title, CONTENT_WIDTH, 200)
    else:
        title_size = _text_size(_TITLE_SIZES, title, CONTENT_WIDTH, TITLE_HEIGHT)
    return SlideLook(layout, title_size, _body_size(slide, layout))


def presentation_design(content: dict[str, Any]) -> dict[str, Any]:
    colors = SLIDE_THEMES[content.get("theme", DEFAULT_THEME)]
    return {
        "colors": {name: f"#{color}" for name, color in colors.items()},
        "slides": [vars(slide_look(slide)) for slide in content["slides"]],
    }
