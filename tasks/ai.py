from datetime import timedelta
import re


def _next_day_of_month(today, day_of_month):
    year = today.year
    month = today.month

    # Clamp day to the last day of the target month (e.g., 31 -> 28/29/30)
    def clamp_day(y, m, d):
        if m == 12:
            next_m_first = today.replace(year=y + 1, month=1, day=1)
        else:
            next_m_first = today.replace(year=y, month=m + 1, day=1)
        last_day = (next_m_first - timedelta(days=1)).day
        return today.replace(year=y, month=m, day=min(d, last_day))

    candidate = clamp_day(year, month, day_of_month)
    if candidate < today:
        if month == 12:
            year += 1
            month = 1
        else:
            month += 1
        candidate = clamp_day(year, month, day_of_month)
    return candidate


def parse_task_text(text, today):
    cleaned = " ".join(text.strip().split())
    lowered = cleaned.lower()

    due_date = None
    recurrence = None

    day_match = re.search(r"\b(\d{1,2})(st|nd|rd|th)\b", lowered)
    if "every month" in lowered or "monthly" in lowered:
        recurrence = "monthly"
        if day_match:
            due_date = _next_day_of_month(today, int(day_match.group(1))).isoformat()
        else:
            due_date = _next_day_of_month(today, 1).isoformat()
    elif "every week" in lowered or "weekly" in lowered:
        recurrence = "weekly"
        due_date = (today + timedelta(days=7)).isoformat()
    elif "tomorrow" in lowered:
        due_date = (today + timedelta(days=1)).isoformat()
    elif "today" in lowered:
        due_date = today.isoformat()
    elif day_match:
        due_date = _next_day_of_month(today, int(day_match.group(1))).isoformat()

    # Clean common prefix phrasing for a concise title while keeping full context in description
    title = re.sub(
        r"^(?:please\s+)?remind\s+me\s+to\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    if not title:
        title = cleaned

    payload = {
        "title": title[:255],
        "description": cleaned,
        "due_date": due_date,
        "priority": "medium",
        "completed": False,
    }
    if recurrence:
        payload["recurrence"] = recurrence
    return payload


def break_down_task(task):
    # Split on commas or " and " first; fall back to structured steps
    raw_parts = re.split(r",\s*|\s+\band\b\s+", task.title.strip(), flags=re.IGNORECASE)
    parts = [p.strip(" .") for p in raw_parts if p.strip(" .")]

    if len(parts) > 1:
        return [
            {
                "title": part[:255],
                "description": f"Subtask for: {task.title}",
                "due_date": task.due_date.isoformat() if task.due_date else None,
                "priority": task.priority,
                "completed": False,
            }
            for part in parts
        ]

    return [
        {
            "title": f"Prepare: {task.title}"[:255],
            "description": f"Gather details and prepare for {task.title}",
            "due_date": task.due_date.isoformat() if task.due_date else None,
            "priority": task.priority,
            "completed": False,
        },
        {
            "title": f"Complete: {task.title}"[:255],
            "description": f"Execute and finish {task.title}",
            "due_date": task.due_date.isoformat() if task.due_date else None,
            "priority": task.priority,
            "completed": False,
        },
    ]