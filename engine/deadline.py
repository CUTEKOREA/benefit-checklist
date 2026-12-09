"""Parse free-text 신청기한. Anything not clearly a date or 상시 is 'unknown' and never looks open."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

SOON_DAYS = 14
_DATE = re.compile(r"(20\d{2})\s*(?:[.\-/]|년)\s*(\d{1,2})\s*(?:[.\-/]|월)\s*(\d{1,2})\s*(?:일|\.)?")
# Segments naming a non-application date (결과발표, 지급일 ...) must not become the deadline.
_AUX = re.compile(r"발표|결과|지급|선정|통보|공고|교육|행사|사업기간")
_SEGMENT = re.compile(r"[()\[\]\n;]|,")
_RANGE = re.compile(r"~|～|부터")
_MONTH_DAY = re.compile(r"(?<!\d)\d{1,2}\s*[.월]\s*\d{1,2}(?!\d)")


@dataclass
class Deadline:
    kind: Literal["date", "always", "unknown"]
    due: date | None
    raw: str

    def status(self, today: date) -> Literal["open", "soon", "closed", "always", "unknown"]:
        if self.kind == "always":
            return "always"
        if self.kind == "unknown" or self.due is None:
            return "unknown"
        if self.due < today:
            return "closed"
        if self.due - today <= timedelta(days=SOON_DAYS):
            return "soon"
        return "open"

    def rollover_risk(self, today: date) -> bool:
        """December, and the deadline is last year's or a yearly cycle we couldn't date."""
        if today.month != 12:
            return False
        if self.kind == "date" and self.due and self.due.year < today.year:
            return True
        return self.kind == "unknown" and "매년" in self.raw


def parse_deadline(text: str | None) -> Deadline:
    raw = (text or "").strip()
    dates, apply_text = [], ""
    for seg in _SEGMENT.split(raw):
        if _AUX.search(seg):
            continue
        apply_text += seg + " "
        for y, m, d in _DATE.findall(seg):
            try:
                dates.append(date(int(y), int(m), int(d)))
            except ValueError:
                return Deadline("unknown", None, raw)
    # A month-day without a year (e.g. "~ 9.15.") means a period we can't date: stay unknown.
    partial = _MONTH_DAY.search(_DATE.sub(" ", apply_text))
    ranges = len(_RANGE.findall(apply_text))
    if len(dates) == 1 and not ranges and not partial:
        return Deadline("date", dates[0], raw)
    if len(dates) == 2 and dates[0] <= dates[1] and ranges == 1 and not partial:
        return Deadline("date", dates[1], raw)  # start ~ end
    if dates or _DATE.search(raw):
        return Deadline("unknown", None, raw)  # ambiguous: several periods, partial range, or only side dates
    if "상시" in raw:
        return Deadline("always", None, raw)
    return Deadline("unknown", None, raw)
