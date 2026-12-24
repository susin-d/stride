"""Format decoders for Quick Drop & feeds: ICS calendar files and PDF documents."""

from __future__ import annotations

import io
import re
from datetime import datetime, timedelta, timezone
from typing import Any


def _parse_ics_dt(raw: str) -> tuple[str | None, bool]:
    val = (raw or "").strip()
    if not val:
        return None, False
    # Date-only: YYYYMMDD
    if re.fullmatch(r"\d{8}", val):
        dt = datetime.strptime(val, "%Y%m%d").replace(tzinfo=timezone.utc)
        return dt.isoformat(), True
    # DateTime: YYYYMMDDTHHMMSSZ or YYYYMMDDTHHMMSS
    cleaned = val.rstrip("Z")
    for fmt in ("%Y%m%dT%H%M%S", "%Y%m%dT%H%M"):
        try:
            dt = datetime.strptime(cleaned, fmt).replace(tzinfo=timezone.utc)
            return dt.isoformat(), False
        except ValueError:
            continue
    return None, False


def parse_ics_events(raw_ics: str, max_events: int = 50) -> list[dict[str, Any]]:
    """Parse VEVENT blocks from an ICS string into normalized intake candidate dicts."""
    if not raw_ics or "BEGIN:VEVENT" not in raw_ics:
        return []
    # Unfold folded ICS lines (CRLF + space/tab)
    unfolded = re.sub(r"\r?\n[ \t]", "", raw_ics)
    events: list[dict[str, Any]] = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, flags=re.DOTALL):
        fields: dict[str, str] = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            key_part, value = line.split(":", 1)
            key = key_part.split(";", 1)[0].strip().upper()
            fields[key] = value.strip().replace("\\n", "\n").replace("\\,", ",")
        title = fields.get("SUMMARY", "").strip()
        if not title:
            continue
        start_iso, all_day = _parse_ics_dt(fields.get("DTSTART", ""))
        end_iso, _ = _parse_ics_dt(fields.get("DTEND", ""))
        if start_iso and not end_iso:
            start_dt = datetime.fromisoformat(start_iso)
            end_iso = (start_dt + timedelta(hours=1)).isoformat()
        events.append(
            {
                "proposed_kind": "timetable_block",
                "title": title[:255],
                "notes": fields.get("DESCRIPTION", "")[:1000],
                "start_at": start_iso,
                "end_at": end_iso,
                "all_day": all_day,
                "duration_minutes": 60,
                "priority": "medium",
                "confidence": 0.98,
                "external_uid": fields.get("UID"),
                "recurrence_id": fields.get("RECURRENCE-ID"),
                "recurrence_rule": fields.get("RRULE"),
            }
        )
        if len(events) >= max_events:
            break
    return events


def extract_pdf_text(pdf_bytes: bytes, max_chars: int = 40000) -> str:
    """Extract readable text from PDF bytes using pypdf."""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(pdf_bytes))
    chunks: list[str] = []
    total = 0
    for page in reader.pages:
        page_text = (page.extract_text() or "").strip()
        if not page_text:
            continue
        chunks.append(page_text)
        total += len(page_text)
        if total >= max_chars:
            break
    return "\n\n".join(chunks)[:max_chars]
