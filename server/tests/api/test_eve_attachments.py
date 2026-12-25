"""API tests: files attached to a chat, and calculating with attached tables."""

import io
import zipfile

import pytest

from app.repositories import workspace_files
from app.services import attachments
from app.services.ai_models.contracts import classify_provider_error
from app.services.artifacts.docx_export import export_docx
from app.services.eve.dispatcher import dispatch_tool
from tests.support import TEST_USER, get_sql_client, seed_user

URL = "/api/v1/eve/attachments"


@pytest.fixture()
def api(auth_client, db):
    seed_user()
    return auth_client


def _attach(api, name, data):
    return api.post(URL, files={"file": (name, data, "application/octet-stream")})


def test_word_file_is_read_with_headings_and_tables(api):
    data = export_docx("Report", "# Report\n\nHello\n\n## Costs\n\n| A | B |\n|---|---|\n| 1 | 2 |")
    attached = _attach(api, "report.docx", data).json()
    assert attached["name"] == "report.docx" and attached["size"] == len(data)
    assert "# Costs" in attached["text"] and "1 | 2" in attached["text"] and "Hello" in attached["text"]


def test_presentation_is_read_with_notes(api):
    from pptx import Presentation

    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    slide.shapes.title.text = "Launch"
    slide.notes_slide.notes_text_frame.text = "Speak slowly"
    data = io.BytesIO()
    deck.save(data)
    text = _attach(api, "Deck.PPTX", data.getvalue()).json()["text"]
    assert "## Slide 1" in text and "Launch" in text and "Notes: Speak slowly" in text


def test_pdf_without_text_and_broken_files_are_explained(api):
    from pypdf import PdfWriter

    scan = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(scan)
    for name, data, message in (
        ("scan.pdf", scan.getvalue(), "scan"),
        ("broken.docx", b"nothing", "cannot be read"),
        ("sheet.xlsx", b"x", "CSV"),
        ("empty.csv", b"", "empty"),
    ):
        response = _attach(api, name, data)
        assert response.status_code == 400 and message in response.json()["detail"]


def test_archive_that_unpacks_to_too_much_is_refused(api, monkeypatch):
    monkeypatch.setattr(attachments, "MAX_UNPACKED_BYTES", 1000)
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", "a" * 2000)
    assert "too large" in _attach(api, "bomb.docx", data.getvalue()).json()["detail"]


def test_attached_table_can_be_calculated_with(api):
    rows = "".join(f"{'North' if n % 2 else 'South'};{n}\n" for n in range(5000))
    text = _attach(api, "../../sales.csv", f"Region;Amount\n{rows}".encode()).json()["text"]
    assert "5000 rows" in text and "'uploads/" in text and len(text) < 7000
    path = text.split("workspace as '")[1].split("'")[0]
    again = _attach(api, "../../sales.csv", b"a,b\n1,2").json()["text"]
    assert f"'{path}'" not in again
    result, changed, _ = dispatch_tool(
        get_sql_client(),
        TEST_USER["uid"],
        "analyze_table",
        {
            "source": path,
            "group_by": ["Region"],
            "metrics": [{"function": "sum", "column": "Amount"}],
            "chart": {"type": "bar"},
        },
    )
    assert result["rows"] == [["South", 6247500], ["North", 6250000]]
    assert changed == "workspace-files" and result["path"].endswith(".png")
    assert workspace_files.safe_path(TEST_USER["uid"], result["path"])


@pytest.mark.parametrize(
    ("message", "status", "kind"),
    [
        ("No endpoints found that support image input", 404, "no_vision"),
        ("this model does not support image input", 400, "no_vision"),
        ("messages[0]: image_url is not supported by this model", 400, "no_vision"),
        ("Unsupported image format: tiff", 400, "provider_error"),
        ("model not found", 404, "model_not_found"),
    ],
)
def test_models_that_cannot_see_images_are_named(message, status, kind):
    error = RuntimeError(message)
    error.status_code = status
    assert classify_provider_error(error, "openrouter", "small-model").kind == kind
