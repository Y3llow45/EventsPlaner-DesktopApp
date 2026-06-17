from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import PlannerSettings, PlannerTask


class PlannerStore:
    def __init__(self, base_dir: Path | None = None) -> None:
        root = base_dir or Path(__file__).resolve().parent.parent
        self.data_dir = root / "data"
        self.tasks_path = self.data_dir / "planner.json"
        self.settings_path = self.data_dir / "settings.json"

    def load_tasks(self) -> list[PlannerTask]:
        raw = self._read_json(self.tasks_path, default=[])
        tasks: list[PlannerTask] = []
        for item in raw if isinstance(raw, list) else []:
            try:
                tasks.append(PlannerTask.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue
        return tasks

    def save_tasks(self, tasks: list[PlannerTask]) -> None:
        self._write_json(self.tasks_path, [task.to_dict() for task in tasks])

    def load_settings(self) -> PlannerSettings:
        raw = self._read_json(self.settings_path, default={})
        return PlannerSettings.from_dict(raw if isinstance(raw, dict) else {})

    def save_settings(self, settings: PlannerSettings) -> None:
        settings.normalize()
        self._write_json(self.settings_path, settings.to_dict())

    def _read_json(self, path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default

    def _write_json(self, path: Path, payload: Any) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
