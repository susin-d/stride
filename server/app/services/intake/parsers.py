"""Format decoders for Quick Drop & feeds: ICS calendar files and PDF documents."""

from __future__ import annotations

import io
import re
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any

from app.services.intake.ics_timezones import CalendarZones

# NAME;PARAM=value:content, where a quoted parameter may contain a colon
_LINE = re.compile(r'((?:[^":]|"[^"]*")+):(.*)')


def _parse_ics_dt(raw: str, params: dict[str, str], zones: CalendarZones) -> tuple[datetime | None, bool]:
    """The moment in UTC, and whether it is a date without a time."""
    val = (raw or "").strip()
    if re.fullmatch(r"\d{8}", val):
        # A date is that day where the user is, whatever zone the calendar has
        return zones.to_utc(datetime.strptime(val, "%Y%m%d"), None), True
    for fmt in ("%Y%m%dT%H%M%S", "%Y%m%dT%H%M"):
        try:
            local = datetime.strptime(val.rstrip("Z"), fmt)
        except ValueError:
            continue
        if val.endswith("Z"):
            return local.replace(tzinfo=timezone.utc), False
        return zones.to_utc(local, params.get("TZID")), False
    return None, False


def _parse_params(text: str) -> dict[str, str]:
    """Parameters of a line, such as ``TZID`` in ``DTSTART;TZID=Asia/Kolkata``."""
    pairs = (part.split("=", 1) for part in text.split(";")[1:] if "=" in part)
    return {name.strip().upper(): value.strip().strip('"') for name, value in pairs}


def parse_ics_events(raw_ics: str, max_events: int = 50, zone: tzinfo = timezone.utc) -> list[dict[str, Any]]:
    """Parse VEVENT blocks from an ICS string into normalized intake candidate dicts.

    ``zone`` is the user's time zone, for dates and for times that name none.
    """
    if not raw_ics or "BEGIN:VEVENT" not in raw_ics:
        return []
    # Unfold folded ICS lines (CRLF + space/tab)
    unfolded = re.sub(r"\r?\n[ \t]", "", raw_ics)
    zones = CalendarZones(unfolded, zone)
    events: list[dict[str, Any]] = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, flags=re.DOTALL):
        fields: dict[str, str] = {}
        params: dict[str, dict[str, str]] = {}
        for line in block.splitlines():
            if not _LINE.match(line):
                continue
            key_part, value = _LINE.match(line).groups()
            key = key_part.split(";", 1)[0].strip().upper()
            params[key] = _parse_params(key_part)
            fields[key] = value.strip().replace("\\n", "\n").replace("\\,", ",")
        title = fields.get("SUMMARY", "").strip()
        if not title:
            continue
        start, all_day = _parse_ics_dt(fields.get("DTSTART", ""), params.get("DTSTART", {}), zones)
        end, _ = _parse_ics_dt(fields.get("DTEND", ""), params.get("DTEND", {}), zones)
        if start and not end:
            end = start + (timedelta(days=1) if all_day else timedelta(hours=1))
        events.append(
            {
                "proposed_kind": "timetable_block",
                "title": title[:255],
                "notes": fields.get("DESCRIPTION", "")[:1000],
                "start_at": start.isoformat() if start else None,
                "end_at": end.isoformat() if end else None,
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
