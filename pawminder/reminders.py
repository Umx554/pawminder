"""Day-based reminders.

Marasi gives one summary a day, at the first of: when she starts (at login)
or the morning time from the config. It speaks in days, never hours:
"Today: submit abstract", "Tomorrow: review MCQs", "Next week: 3 tasks".
Overdue tasks get one gentle line, never repeated nagging.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, time

from .dates import when_words


@dataclass
class Summary:
    key: str
    lines: list = field(default_factory=list)   # short lines for the bubble
    title: str = "Marasi"
    body: str = ""                                # notification text

    def __bool__(self):
        return bool(self.lines)


def _cap(s):
    return s[:1].upper() + s[1:]


def _names(tasks, limit=2, width=28):
    names = [t.text if len(t.text) <= width else t.text[:width - 1] + "…" for t in tasks[:limit]]
    extra = len(tasks) - limit
    s = ", ".join(names)
    if extra > 0:
        s += f" +{extra}"
    return s


def build_summary(tasks, today, name="Marasi"):
    """Turn open tasks into day-worded lines. Empty Summary if nothing's due."""
    s = Summary(key=f"summary:{today.isoformat()}")
    open_tasks = [t for t in tasks if not t.done]
    overdue = [t for t in open_tasks if t.due and t.due < today]
    dated = [t for t in open_tasks if t.due and t.due >= today]
    undated = [t for t in open_tasks if not t.due]

    if overdue:
        n = len(overdue)
        s.lines.append(f"{n} overdue: {_names(overdue)}" if n > 1 else f"Overdue: {_names(overdue)}")

    by_when = {}
    order = []
    for t in dated:
        w = when_words(t.due, today)
        if w not in by_when:
            by_when[w] = []
            order.append(w)
        by_when[w].append(t)

    for w in order[:4]:
        items = by_when[w]
        if w in ("today", "tomorrow"):
            for t in items[:3]:
                s.lines.append(f"{_cap(w)}: {t.text}")
            if len(items) > 3:
                s.lines.append(f"{_cap(w)}: {len(items) - 3} more")
        elif len(items) == 1:
            s.lines.append(f"{_cap(w)}: {items[0].text}")
        else:
            s.lines.append(f"{_cap(w)}: {len(items)} tasks ({_names(items)})")
    rest = sum(len(by_when[w]) for w in order[4:])
    if rest:
        s.lines.append(f"Later: {rest} more")

    if not s.lines and undated:
        n = len(undated)
        s.lines.append(f"{n} task{'s' if n > 1 else ''} without a day. Click me to plan")

    if s.lines:
        today_n = len(by_when.get("today", []))
        if today_n:
            s.title = f"{name}: {today_n} thing{'s' if today_n > 1 else ''} today"
        elif overdue:
            s.title = f"{name}: something's overdue"
        else:
            s.title = f"{name}: coming up"
        s.body = "\n".join("• " + line for line in s.lines[:8])
    return s


def due_summary(store, now, morning, at_startup=False, name="Marasi"):
    """Return today's summary if it should fire now, else None.

    Fires once per day: at startup, or once the clock passes `morning`.
    Claims the day's key in the store so two processes never both fire.
    """
    today = now.date()
    if not at_startup and now.time() < morning:
        return None
    key = f"summary:{today.isoformat()}"
    if store.was_sent(key):
        return None
    summary = build_summary(store.tasks(), today, name)
    if not summary:
        return None
    if not store.mark_sent(key):
        return None
    return summary


def parse_hhmm(text, default=time(9, 0)):
    try:
        h, m = text.split(":")
        return time(int(h), int(m))
    except (ValueError, AttributeError):
        return default


def now():
    return datetime.now()
