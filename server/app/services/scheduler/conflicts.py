"""Conflict detection, recurring block expansion, and busy-interval aggregation."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone, tzinfo
from typing import Any

from app.schemas.scheduler import ConflictInfo

WEEKDAY_CODES = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
FREE_STATUSES = ("skipped", "completed")


def parse_dt(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not value:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    try:
        if len(raw) == 10:
            raw = f"{raw}T00:00:00+00:00"
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_recurrence_days(rule: str | None) -> set[int] | None:
    """Parse simple recurrence rules: 'DAILY', 'WEEKDAYS', or 'WEEKLY:MO,WE,FR'."""
    if not rule:
        return None
    upper = rule.strip().upper()
    if upper == "DAILY":
        return {0, 1, 2, 3, 4, 5, 6}
    if upper == "WEEKDAYS":
        return {0, 1, 2, 3, 4}
    if upper.startswith("WEEKLY:"):
        parts = [p.strip() for p in upper.split(":", 1)[1].split(",") if p.strip()]
        days = {WEEKDAY_CODES[p] for p in parts if p in WEEKDAY_CODES}
        return days or None
    return None


def expand_recurring_blocks(
    blocks: list[dict[str, Any]],
    window_start: datetime,
    window_end: datetime,
    zone: tzinfo = timezone.utc,
) -> list[dict[str, Any]]:
    """Expand recurring blocks into concrete instances within [window_start, window_end].

    They repeat at the same clock time in ``zone``, on the weekdays as seen there.
    """
    expanded: list[dict[str, Any]] = []
    for block in blocks:
        b_start = parse_dt(block.get("start_at"))
        b_end = parse_dt(block.get("end_at"))
        if not b_start or not b_end or b_end <= b_start:
            continue

        rule = block.get("recurrence_rule")
        allowed_weekdays = _parse_recurrence_days(rule)
        if not allowed_weekdays:
            if b_start < window_end and b_end > window_start:
                expanded.append(block)
            continue

        duration = b_end - b_start
        local_start = b_start.astimezone(zone)
        start_time: time = local_start.time()
        # A day earlier, for an occurrence that runs past midnight into the window
        cursor_date = max((window_start - duration).astimezone(zone).date(), local_start.date())
        end_date = window_end.astimezone(zone).date()
        while cursor_date <= end_date:
            if cursor_date.weekday() in allowed_weekdays:
                occ_start = datetime.combine(cursor_date, start_time, tzinfo=zone).astimezone(timezone.utc)
                occ_end = occ_start + duration
                if occ_start < window_end and occ_end > window_start:
                    expanded.append(
                        {
                            **block,
                            "id": f"{block['id']}::{cursor_date.isoformat()}",
                            "base_block_id": block["id"],
                            "start_at": occ_start.isoformat(),
                            "end_at": occ_end.isoformat(),
                            "is_occurrence": True,
                        }
                    )
            cursor_date += timedelta(days=1)

    expanded.sort(key=lambda item: str(item.get("start_at") or ""))
    return expanded


def busy_intervals(blocks: list[dict[str, Any]]) -> list[tuple[datetime, datetime]]:
    """The times taken by blocks; whole-day, skipped and finished ones leave their time free."""
    intervals = []
    for block in blocks:
        if block.get("all_day") or block.get("status") in FREE_STATUSES:
            continue
        start, end = parse_dt(block.get("start_at")), parse_dt(block.get("end_at"))
        if start and end and end > start:
            intervals.append((start, end))
    return intervals


def detect_conflicts(blocks: list[dict[str, Any]]) -> list[ConflictInfo]:
    """Detect overlapping non-all-day blocks."""
    timed: list[tuple[datetime, datetime, dict[str, Any]]] = []
    for block in blocks:
        if block.get("all_day") or block.get("status") in FREE_STATUSES:
            continue
        s = parse_dt(block.get("start_at"))
        e = parse_dt(block.get("end_at"))
        if s and e and e > s:
            timed.append((s, e, block))
    timed.sort(key=lambda item: item[0])

    overlaps_map: dict[str, list[str]] = {}
    block_lookup: dict[str, tuple[datetime, datetime, dict[str, Any]]] = {}
    for idx, (s1, e1, b1) in enumerate(timed):
        bid1 = str(b1.get("id"))
        block_lookup[bid1] = (s1, e1, b1)
        for s2, e2, b2 in timed[idx + 1 :]:
            if s2 >= e1:
                break
            bid2 = str(b2.get("id"))
            overlaps_map.setdefault(bid1, []).append(str(b2.get("title") or bid2))
            overlaps_map.setdefault(bid2, []).append(str(b1.get("title") or bid1))

    conflicts: list[ConflictInfo] = []
    for bid, names in overlaps_map.items():
        s, e, blk = block_lookup[bid]
        conflicts.append(
            ConflictInfo(
                block_id=bid,
                title=str(blk.get("title") or "Untitled"),
                start_at=s,
                end_at=e,
                overlaps_with=names,
            )
        )
    return conflicts


def merge_intervals(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda x: x[0])
    merged: list[tuple[datetime, datetime]] = [ordered[0]]
    for s, e in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if s <= prev_e:
            merged[-1] = (prev_s, max(prev_e, e))
        else:
            merged.append((s, e))
    return merged
