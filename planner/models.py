from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

from .time_utils import MINUTES_PER_DAY, clamp, format_minutes, parse_time


REPEAT_NONE = "none"
REPEAT_DAILY = "daily"
REPEAT_WEEKLY = "weekly"

DEFAULT_COLORS = [
    "#2196A9",
    "#22A955",
    "#F49ABC",
    "#F4B047",
    "#6D7DE8",
    "#8A63D2",
    "#D95F59",
    "#4FAE8A",
]


@dataclass(slots=True)
class PlannerSettings:
    visible_start_hour: int = 8
    visible_end_hour: int = 24
    week_starts_on: int = 0
    snap_minutes: int = 30

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> "PlannerSettings":
        if not raw:
            return cls()
        settings = cls(
            visible_start_hour=int(raw.get("visible_start_hour", 8)),
            visible_end_hour=int(raw.get("visible_end_hour", 24)),
            week_starts_on=int(raw.get("week_starts_on", 0)),
            snap_minutes=int(raw.get("snap_minutes", 30)),
        )
        settings.normalize()
        return settings

    def to_dict(self) -> dict[str, Any]:
        return {
            "visible_start_hour": self.visible_start_hour,
            "visible_end_hour": self.visible_end_hour,
            "week_starts_on": self.week_starts_on,
            "snap_minutes": self.snap_minutes,
        }

    def normalize(self) -> None:
        self.visible_start_hour = clamp(self.visible_start_hour, 0, 23)
        self.visible_end_hour = clamp(self.visible_end_hour, 1, 24)
        if self.visible_end_hour <= self.visible_start_hour:
            self.visible_end_hour = min(24, self.visible_start_hour + 1)
        self.week_starts_on = 6 if self.week_starts_on == 6 else 0
        if self.snap_minutes not in {15, 30, 60}:
            self.snap_minutes = 30


@dataclass(slots=True)
class PlannerTask:
    id: str
    day: date
    start_minutes: int
    end_minutes: int
    title: str
    place: str = ""
    note: str = ""
    color: str = DEFAULT_COLORS[0]
    repeat_type: str = REPEAT_NONE
    repeat_until: date | None = None

    @classmethod
    def create(
        cls,
        *,
        day: date,
        start_minutes: int,
        end_minutes: int,
        title: str,
        place: str = "",
        note: str = "",
        color: str = DEFAULT_COLORS[0],
        repeat_type: str = REPEAT_NONE,
        repeat_until: date | None = None,
    ) -> "PlannerTask":
        return cls(
            id=str(uuid4()),
            day=day,
            start_minutes=start_minutes,
            end_minutes=end_minutes,
            title=title,
            place=place,
            note=note,
            color=color,
            repeat_type=repeat_type,
            repeat_until=repeat_until,
        )

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "PlannerTask":
        repeat_until = raw.get("repeat_until")
        task = cls(
            id=str(raw.get("id") or uuid4()),
            day=date.fromisoformat(raw["day"]),
            start_minutes=parse_time(raw.get("start_time", "08:00")),
            end_minutes=parse_time(raw.get("end_time", "09:00")),
            title=str(raw.get("title", "")).strip() or "Untitled task",
            place=str(raw.get("place", "")).strip(),
            note=str(raw.get("note", "")).strip(),
            color=str(raw.get("color", DEFAULT_COLORS[0])),
            repeat_type=str(raw.get("repeat_type", REPEAT_NONE)),
            repeat_until=date.fromisoformat(repeat_until) if repeat_until else None,
        )
        task.normalize()
        return task

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "day": self.day.isoformat(),
            "start_time": format_minutes(self.start_minutes),
            "end_time": "24:00" if self.end_minutes == MINUTES_PER_DAY else format_minutes(self.end_minutes),
            "title": self.title,
            "place": self.place,
            "note": self.note,
            "color": self.color,
            "repeat_type": self.repeat_type,
            "repeat_until": self.repeat_until.isoformat() if self.repeat_until else None,
        }

    def normalize(self) -> None:
        self.start_minutes = clamp(self.start_minutes, 0, MINUTES_PER_DAY - 1)
        self.end_minutes = clamp(self.end_minutes, 1, MINUTES_PER_DAY)
        if self.end_minutes <= self.start_minutes:
            self.end_minutes = min(MINUTES_PER_DAY, self.start_minutes + 60)
        if self.repeat_type not in {REPEAT_NONE, REPEAT_DAILY, REPEAT_WEEKLY}:
            self.repeat_type = REPEAT_NONE
        if self.repeat_type == REPEAT_NONE:
            self.repeat_until = None
        elif self.repeat_until and self.repeat_until < self.day:
            self.repeat_until = self.day

    def occurs_on(self, target_day: date) -> bool:
        if self.repeat_type == REPEAT_NONE:
            return target_day == self.day
        if target_day < self.day:
            return False
        if self.repeat_until and target_day > self.repeat_until:
            return False
        if self.repeat_type == REPEAT_DAILY:
            return True
        if self.repeat_type == REPEAT_WEEKLY:
            return target_day.weekday() == self.day.weekday()
        return False

    def duplicate_for_day(self, target_day: date) -> "PlannerTask":
        return PlannerTask.create(
            day=target_day,
            start_minutes=self.start_minutes,
            end_minutes=self.end_minutes,
            title=self.title,
            place=self.place,
            note=self.note,
            color=self.color,
        )


@dataclass(frozen=True, slots=True)
class TaskInstance:
    task: PlannerTask
    occurrence_day: date


def expand_tasks(tasks: list[PlannerTask], week_start: date) -> list[TaskInstance]:
    instances: list[TaskInstance] = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        for task in tasks:
            if task.occurs_on(day):
                instances.append(TaskInstance(task=task, occurrence_day=day))
    instances.sort(key=lambda instance: (instance.occurrence_day, instance.task.start_minutes, instance.task.end_minutes))
    return instances
