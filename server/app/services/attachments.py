"""Files attached to a chat — single responsibility: the text a model gets of them."""

import io
import os
import re
import zipfile
from collections.abc import Callable, Iterator

from app.repositories import workspace_files
from app.services.intake.parsers import extract_pdf_text
from app.services.tables import TableError, decode_text, read_table

MAX_FILE_BYTES = 10 * 1024 * 1024
# Office files are ZIP archives, and a small one can hold gigabytes
MAX_UNPACKED_BYTES = 100 * 1024 * 1024
MAX_TEXT_CHARS = 40_000
MAX_TABLE_CHARS = 6_000
UPLOADS_FOLDER = "uploads"
_UNSAFE_NAME = re.compile(r"[^\w.\- ()]+")


class AttachmentError(ValueError):
    """Raised with a message for the user when a file cannot be used."""


def _check_archive(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > MAX_UNPACKED_BYTES:
            raise AttachmentError("The file is too large when unpacked.")


def _word_lines(data: bytes) -> Iterator[str]:
    from docx import Document
    from docx.table import Table

    for block in Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                yield " | ".join(cell.text.strip() for cell in row.cells)
        else:
            level = re.fullmatch(r"Heading (\d)", block.style.name if block.style else "")
            yield f"{'#' * int(level[1])} {block.text}" if level else block.text


def _slide_lines(data: bytes) -> Iterator[str]:
    from pptx import Presentation

    for number, slide in enumerate(Presentation(io.BytesIO(data)).slides, start=1):
        yield f"## Slide {number}"
        for shape in slide.shapes:
            if shape.has_text_frame:
                yield shape.text_frame.text
            elif shape.has_table:
                for row in shape.table.rows:
                    yield " | ".join(cell.text.strip() for cell in row.cells)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            yield f"Notes: {slide.notes_slide.notes_text_frame.text}"


def _office_text(lines: Callable[[bytes], Iterator[str]]) -> Callable[[bytes], str]:
    def read(data: bytes) -> str:
        _check_archive(data)
        return "\n".join(line for line in lines(data) if line.strip())

    return read


_DOCUMENT_READERS: dict[str, Callable[[bytes], str]] = {
    ".pdf": lambda data: extract_pdf_text(data, MAX_TEXT_CHARS + 1),
    ".docx": _office_text(_word_lines),
    ".pptx": _office_text(_slide_lines),
}
_TABLE_ENDINGS = (".csv", ".tsv")


def _shortened(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[:limit]}\n\n[...the rest is left out]"


def _document_text(ending: str, data: bytes) -> str:
    try:
        text = _DOCUMENT_READERS[ending](data)
    except AttachmentError:
        raise
    except Exception as error:  # noqa: BLE001 - the libraries raise many kinds of errors for broken files
        raise AttachmentError("The file cannot be read. It may be damaged or protected with a password.") from error
    if not text.strip():
        raise AttachmentError("The file has no text that can be read. Is it a scan? Then attach its pages as images.")
    return _shortened(text, MAX_TEXT_CHARS)


def _save_upload(user_id: str, name: str, text: str) -> str:
    stem, ending = os.path.splitext(_UNSAFE_NAME.sub("-", name))
    stem = stem.strip(" .")[:80] or "table"
    path, number = f"{UPLOADS_FOLDER}/{stem}{ending}", 2
    while os.path.exists(workspace_files.safe_path(user_id, path)):
        path, number = f"{UPLOADS_FOLDER}/{stem}-{number}{ending}", number + 1
    workspace_files.write_file(user_id, path, text)
    return path


def _table_text(user_id: str, name: str, data: bytes) -> str:
    """The first rows. The whole table goes to the workspace, where Eve's table tool reads it."""
    text = decode_text(data)
    table = read_table(text)
    path = _save_upload(user_id, name, text)
    return (
        f"Table with {len(table.rows)} rows and {len(table.columns)} columns, saved in the workspace as '{path}'. "
        f"Use analyze_table with this path to calculate.\n\n{_shortened(text, MAX_TABLE_CHARS)}"
    )


def read_attachment(user_id: str, name: str, data: bytes) -> str:
    ending = os.path.splitext(name)[1].lower()
    if not data:
        raise AttachmentError("The file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise AttachmentError("The file is larger than 10 MB.")
    if ending in _DOCUMENT_READERS:
        return _document_text(ending, data)
    if ending in _TABLE_ENDINGS:
        try:
            return _table_text(user_id, name, data)
        except TableError as error:
            raise AttachmentError(str(error)) from error
    raise AttachmentError("Eve reads PDF, Word (.docx), PowerPoint (.pptx) and CSV files here.")
