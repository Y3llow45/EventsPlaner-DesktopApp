from __future__ import annotations

from datetime import date, timedelta


MINUTES_PER_DAY = 24 * 60


def clamp(value: int, lower: int, upper: int) -> int:
    return max(lower, min(value, upper))


def parse_time(value: str) -> int:
    hours_text, minutes_text = value.split(":", 1)
    hours = int(hours_text)
    minutes = int(minutes_text)
    if hours == 24 and minutes == 0:
        return MINUTES_PER_DAY
    if not 0 <= hours <= 23 or not 0 <= minutes <= 59:
        raise ValueError(f"Invalid time: {value}")
    return hours * 60 + minutes


def format_minutes(minutes: int) -> str:
    minutes = clamp(minutes, 0, MINUTES_PER_DAY)
    if minutes == MINUTES_PER_DAY:
        return "00:00"
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def format_hour_label(hour: int) -> str:
    if hour == 24:
        return "00:00"
    return f"{hour:02d}:00"


def round_down_to_step(minutes: int, step: int) -> int:
    if step <= 0:
        return minutes
    return minutes - minutes % step


def time_options(step: int = 15) -> list[tuple[str, int]]:
    options: list[tuple[str, int]] = []
    current = 0
    while current <= MINUTES_PER_DAY:
        options.append(("24:00" if current == MINUTES_PER_DAY else format_minutes(current), current))
        current += step
    return options


def start_of_week(day: date, week_starts_on: int = 0) -> date:
    offset = (day.weekday() - week_starts_on) % 7
    return day - timedelta(days=offset)


def week_dates(week_start: date) -> list[date]:
    return [week_start + timedelta(days=index) for index in range(7)]


def week_title(week_start: date) -> str:
    week_end = week_start + timedelta(days=6)
    return f"{week_start.strftime('%b')} {week_start.day}, {week_start.year} - {week_end.strftime('%b')} {week_end.day}, {week_end.year}"


def day_header(day: date) -> str:
    return day.strftime("%a, %b ") + str(day.day)
