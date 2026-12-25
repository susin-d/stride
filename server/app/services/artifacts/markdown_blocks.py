"""Markdown — single responsibility: splitting a text into blocks and formatted runs for export."""

import re
from dataclasses import dataclass, field, replace

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*$")
_LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$")
_TASK = re.compile(r"^\[([ xX])\]\s+")
_RULE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
_FENCE = re.compile(r"^\s*(```+|~~~+)")
_TABLE_LINE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_CELL_BORDER = re.compile(r"(?<!\\)\|")
_INLINE = re.compile(
    r"\\(?P<escaped>[\\`*_{}\[\]()#+\-.!|~>])"
    r"|(?P<ticks>`+)(?P<code>.+?)(?P=ticks)"
    r"|!?\[(?P<label>[^\]]*)\]\((?P<url>[^)\s]+)(?:\s+\"[^\"]*\")?\)"
    r"|\*\*(?P<bold>.+?)\*\*(?!\*)"
    r"|(?<!\w)__(?P<bold_>.+?)__(?!\w)"
    r"|~~(?P<strike>.+?)~~"
    r"|\*(?P<italic>[^\s*](?:.*?[^\s*])?)\*"
    r"|(?<!\w)_(?P<italic_>[^\s_](?:.*?[^\s_])?)_(?!\w)",
    re.DOTALL,
)


@dataclass(frozen=True)
class Run:
    """Text with one kind of formatting."""

    text: str
    bold: bool = False
    italic: bool = False
    strike: bool = False
    code: bool = False
    url: str | None = None


@dataclass
class Block:
    kind: str  # heading, paragraph, item, table, quote, code, rule
    text: str = ""
    level: int = 0  # of a heading, or how deep a list item is
    ordered: bool = False
    list_number: int = 0  # items with the same number belong to one list
    number: int = 1  # as written before an ordered item
    rows: list[list[str]] = field(default_factory=list)


def inline_runs(text: str, style: Run = Run("")) -> list[Run]:
    runs: list[Run] = []
    position = 0
    for match in _INLINE.finditer(text):
        if match.start() > position:
            runs.append(replace(style, text=text[position : match.start()]))
        position = match.end()
        groups = match.groupdict()
        if groups["escaped"]:
            runs.append(replace(style, text=groups["escaped"]))
        elif groups["code"]:
            runs.append(replace(style, text=groups["code"].strip(), code=True))
        elif groups["url"]:
            runs += inline_runs(groups["label"] or groups["url"], replace(style, url=groups["url"]))
        elif groups["strike"]:
            runs += inline_runs(groups["strike"], replace(style, strike=True))
        elif groups["bold"] or groups["bold_"]:
            runs += inline_runs(groups["bold"] or groups["bold_"], replace(style, bold=True))
        else:
            runs += inline_runs(groups["italic"] or groups["italic_"], replace(style, italic=True))
    if position < len(text):
        runs.append(replace(style, text=text[position:]))
    return runs


def _cells(line: str) -> list[str]:
    parts = _CELL_BORDER.split(line.strip())
    if parts and not parts[0].strip():
        parts = parts[1:]
    if parts and not parts[-1].strip():
        parts = parts[:-1]
    return [part.strip().replace("\\|", "|") for part in parts]


class _Parser:
    def __init__(self, text: str):
        self.lines = text.replace("\r\n", "\n").expandtabs(4).split("\n")
        self.blocks: list[Block] = []
        self.index = 0
        self.lists = 0
        # Indents of the open list, from the outermost to the innermost
        self.indents: list[int] = []

    def parse(self) -> list[Block]:
        while self.index < len(self.lines):
            line = self.lines[self.index]
            self.index += 1
            if not line.strip():
                self._blank()
            elif not self._add_block(line):
                self._add_text(line)
        return self.blocks

    def _blank(self) -> None:
        self.blocks.append(Block("blank"))

    def _add_block(self, line: str) -> bool:
        item = None if _RULE.match(line) else _LIST_ITEM.match(line)
        if item:
            self._add_item(item)
            return True
        if heading := _HEADING.match(line):
            block = Block("heading", heading[2], level=len(heading[1]))
        elif _RULE.match(line):
            block = Block("rule")
        elif fence := _FENCE.match(line):
            block = Block("code", self._until_fence(fence[1]))
        elif line.lstrip().startswith(">"):
            block = Block("quote", self._quote(line))
        elif "|" in line and self.index < len(self.lines) and _TABLE_LINE.match(self.lines[self.index]):
            block = Block("table", rows=self._table(line))
        else:
            return False
        self.indents = []
        self.blocks.append(block)
        return True

    def _add_item(self, item: re.Match) -> None:
        indent = len(item[1])
        previous = next((block for block in reversed(self.blocks) if block.kind != "blank"), None)
        if previous is None or previous.kind != "item" or not self.indents:
            self.indents = [indent]
            self.lists += 1
        else:
            while len(self.indents) > 1 and indent < self.indents[-1]:
                self.indents.pop()
            if indent > self.indents[-1] + 1:
                self.indents.append(indent)
        ordered = item[2][0].isdigit()
        level = len(self.indents) - 1
        if previous is not None and level == 0 == previous.level and previous.kind == "item" and previous.ordered != ordered:
            self.lists += 1
        text = _TASK.sub(lambda task: "☐ " if task[1] == " " else "☑ ", item[3])
        number = int(item[2][:-1]) if ordered else 1
        self.blocks.append(Block("item", text, level=level, ordered=ordered, list_number=self.lists, number=number))

    def _add_text(self, line: str) -> None:
        last = self.blocks[-1] if self.blocks else None
        if last is not None and last.kind in ("paragraph", "item"):
            # Like the preview: line breaks within a paragraph stay
            last.text = f"{last.text.rstrip()}{' ' if last.kind == 'item' else chr(10)}{line.lstrip()}"
            return
        if not line.startswith(" "):
            self.indents = []
        self.blocks.append(Block("paragraph", line.lstrip()))

    def _until_fence(self, fence: str) -> str:
        code = []
        while self.index < len(self.lines):
            line = self.lines[self.index]
            self.index += 1
            if line.strip().startswith(fence[:3]) and not line.strip().strip(fence[0]):
                break
            code.append(line)
        return "\n".join(code)

    def _quote(self, line: str) -> str:
        quoted = [line]
        while self.index < len(self.lines) and self.lines[self.index].lstrip().startswith(">"):
            quoted.append(self.lines[self.index])
            self.index += 1
        return "\n".join(part.lstrip()[1:].strip() for part in quoted)

    def _table(self, header: str) -> list[list[str]]:
        rows = [_cells(header)]
        self.index += 1
        while self.index < len(self.lines) and "|" in self.lines[self.index]:
            rows.append(_cells(self.lines[self.index]))
            self.index += 1
        width = len(rows[0])
        return [[*row[:width], *[""] * (width - len(row))] for row in rows]


def parse_blocks(text: str) -> list[Block]:
    return [block for block in _Parser(text).parse() if block.kind != "blank"]

