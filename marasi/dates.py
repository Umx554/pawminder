"""Plain-language dates and day-based wording.

Marasi talks in days, never hours: "today", "tomorrow", "Friday",
"next week", "12 Jan". Times are optional extras shown next to a task.
"""

from __future__ import annotations

import re
from datetime import date, time, timedelta

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday",
            "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]


def _weekday(word):
    word = word.lower().rstrip(".")
    if len(word) < 2:
        return None
    for i, name in enumerate(WEEKDAYS):
        if name.startswith(word) and (len(word) >= 3 or word in ("tu", "th", "sa", "su", "mo", "we", "fr")):
            return i
    return None


def _month(word):
    word = word.lower().rstrip(".")
    if len(word) < 3:
        return None
    for i, name in enumerate(MONTHS):
        if name.startswith(word):
            return i + 1
    return None


def _future(year, month, day, today):
    """A day/month without a year means the next time it comes round."""
    d = date(year, month, day)
    if d < today - timedelta(days=0):
        try:
            d = date(year + 1, month, day)
        except ValueError:
            pass
    return d


def parse_date(text, today=None):
    """Parse a plain-language date. Returns a date, or None for empty text.

    Raises ValueError when the text can't be understood.
    """
    today = today or date.today()
    s = " ".join(text.lower().replace(",", " ").split())
    if not s:
        return None
    if s in ("today", "tod", "tdy", "now", "tonight"):
        return today
    if s in ("tomorrow", "tmr", "tmrw", "tom", "tomo", "tommorow", "tomorow"):
        return today + timedelta(days=1)
    if s in ("yesterday", "yday", "yest"):
        return today - timedelta(days=1)
    if s in ("day after tomorrow", "overmorrow"):
        return today + timedelta(days=2)
    if s in ("next week", "nw"):
        return today + timedelta(days=7 - today.weekday())
    if s in ("weekend", "this weekend"):
        return today + timedelta(days=max(0, 5 - today.weekday()))
    if s in ("next month",):
        y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        return date(y, m, 1)
    if s in ("end of month", "eom"):
        nxt = date(today.year + (today.month == 12), today.month % 12 + 1, 1)
        return nxt - timedelta(days=1)

    m = re.fullmatch(r"(?:in\s+)?(\d+)\s*(d|day|days|w|wk|week|weeks|m|mo|month|months)(?:\s+later)?", s)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        if unit.startswith("d"):
            return today + timedelta(days=n)
        if unit.startswith("w"):
            return today + timedelta(weeks=n)
        month0 = today.month - 1 + n
        y, mo = today.year + month0 // 12, month0 % 12 + 1
        day = min(today.day, [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28,
                              31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mo - 1])
        return date(y, mo, day)

    m = re.fullmatch(r"(this\s+|next\s+|on\s+)?([a-z]+)", s)
    if m and _weekday(m.group(2)) is not None:
        wd = _weekday(m.group(2))
        ahead = (wd - today.weekday()) % 7
        if (m.group(1) or "").strip() == "next":
            # "next friday" = the Friday of next week
            monday_next = today + timedelta(days=7 - today.weekday())
            return monday_next + timedelta(days=wd)
        return today + timedelta(days=ahead)

    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    # day/month[/year] (Pakistan/UK order) with / . or -
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})(?:[/.\-](\d{2,4}))?", s)
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        if m.group(3):
            y = int(m.group(3))
            y += 2000 if y < 100 else 0
            return date(y, mo, d)
        return _future(today.year, mo, d, today)

    # "12 dec", "12th december 2027", "dec 12", "december 12th"
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+)\.?(?:\s+(\d{4}))?", s) or None
    if m and _month(m.group(2)):
        d, mo = int(m.group(1)), _month(m.group(2))
        if m.group(3):
            return date(int(m.group(3)), mo, d)
        return _future(today.year, mo, d, today)
    m = re.fullmatch(r"([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s+(\d{4}))?", s)
    if m and _month(m.group(1)):
        d, mo = int(m.group(2)), _month(m.group(1))
        if m.group(3):
            return date(int(m.group(3)), mo, d)
        return _future(today.year, mo, d, today)

    if re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)?", s):  # "15th" = next 15th
        d = int(re.match(r"\d+", s).group())
        try:
            cand = date(today.year, today.month, d)
        except ValueError:
            cand = None
        if cand and cand >= today:
            return cand
        y, mo = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
        return date(y, mo, d)

    raise ValueError(f"I don't understand the date '{text}'")


def parse_time(text):
    """Parse '9', '9am', '9:30', '21:00', '9.30pm'. None for empty text."""
    s = text.lower().replace(" ", "")
    if not s:
        return None
    if s in ("noon", "midday"):
        return time(12, 0)
    if s == "midnight":
        return time(0, 0)
    m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?(am|pm|a|p)?", s)
    if not m:
        raise ValueError(f"I don't understand the time '{text}'")
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap:
        if not 1 <= h <= 12:
            raise ValueError(f"I don't understand the time '{text}'")
        h = h % 12 + (12 if ap.startswith("p") else 0)
    if h > 23 or mi > 59:
        raise ValueError(f"I don't understand the time '{text}'")
    return time(h, mi)


def fmt_time(t):
    if t is None:
        return ""
    h = t.hour % 12 or 12
    suffix = "am" if t.hour < 12 else "pm"
    return f"{h}{suffix}" if t.minute == 0 else f"{h}:{t.minute:02d}{suffix}"


def _week_start(d):
    return d - timedelta(days=d.weekday())


def when_words(d, today):
    """How Marasi says a due day out loud: 'today', 'Friday', 'next week'…"""
    if d is None:
        return "someday"
    delta = (d - today).days
    if delta < -1:
        return f"{-delta} days ago"
    if delta == -1:
        return "yesterday"
    if delta == 0:
        return "today"
    if delta == 1:
        return "tomorrow"
    if _week_start(d) == _week_start(today):
        return WEEKDAYS[d.weekday()].capitalize()
    if _week_start(d) == _week_start(today) + timedelta(days=7):
        return "next week"
    if delta < 7:
        return WEEKDAYS[d.weekday()].capitalize()
    if d.year == today.year:
        return f"{d.day} {MONTHS[d.month - 1][:3].capitalize()}"
    return f"{d.day} {MONTHS[d.month - 1][:3].capitalize()} {d.year}"


def short_label(d, today):
    """Compact label for the list: 'Fri', 'Mon 15', '12 Jan'."""
    if d is None:
        return ""
    delta = (d - today).days
    if delta == 0:
        return "today"
    if delta == 1:
        return "tmrw"
    if delta < 0:
        return f"{-delta}d late" if delta < -1 else "yesterday"
    day = WEEKDAYS[d.weekday()][:3].capitalize()
    if delta < 7:
        return day
    if delta < 14:
        return f"{day} {d.day}"
    if d.year == today.year:
        return f"{d.day} {MONTHS[d.month - 1][:3].capitalize()}"
    return f"{d.day} {MONTHS[d.month - 1][:3].capitalize()} {d.year % 100:02d}"


def long_label(d, today):
    """Feedback while typing a date: 'Fri 12 Dec'."""
    if d is None:
        return ""
    lbl = f"{WEEKDAYS[d.weekday()][:3].capitalize()} {d.day} {MONTHS[d.month - 1][:3].capitalize()}"
    if d.year != today.year:
        lbl += f" {d.year}"
    w = when_words(d, today)
    if w in ("today", "tomorrow", "yesterday", "next week") or w.endswith("ago"):
        lbl += f" · {w}"
    return lbl


GROUPS = ["Overdue", "Today", "Tomorrow", "This week", "Next week", "Later",
          "No date"]


def group_of(d, today):
    if d is None:
        return "No date"
    delta = (d - today).days
    if delta < 0:
        return "Overdue"
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Tomorrow"
    if _week_start(d) == _week_start(today):
        return "This week"
    if _week_start(d) == _week_start(today) + timedelta(days=7):
        return "Next week"
    return "Later"
