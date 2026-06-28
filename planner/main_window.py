from __future__ import annotations

from datetime import date, timedelta

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .models import PlannerSettings, PlannerTask
from .settings_dialog import SettingsDialog
from .storage import PlannerStore
from .task_dialog import TaskDialog
from .time_utils import MINUTES_PER_DAY, round_down_to_step, start_of_week, week_title
from .week_view import WeekView


class PlannerMainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Future Planner")
        self.resize(1280, 820)

        self.store = PlannerStore()
        self.settings = self.store.load_settings()
        self.tasks = self.store.load_tasks()
        self.current_week_start = start_of_week(date.today(), self.settings.week_starts_on)

        self.week_label = QLabel()
        self.week_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.week_label.setObjectName("weekLabel")

        self.week_view = WeekView()
        self.week_view.emptySlotDoubleClicked.connect(self.add_task_at)
        self.week_view.taskDoubleClicked.connect(self.edit_task)
        self.week_view.taskDeleteRequested.connect(self.delete_task)
        self.week_view.taskDuplicateRequested.connect(self.duplicate_task)

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(14, 12, 14, 12)
        toolbar_layout.setSpacing(8)

        add_button = QPushButton("Add Task")
        add_button.setObjectName("primaryButton")
        add_button.clicked.connect(self.add_task)

        today_button = QPushButton("Today")
        today_button.clicked.connect(self.go_today)

        previous_button = QPushButton("‹")
        previous_button.setObjectName("navButton")
        previous_button.clicked.connect(self.go_previous_week)

        next_button = QPushButton("›")
        next_button.setObjectName("navButton")
        next_button.clicked.connect(self.go_next_week)

        settings_button = QPushButton("Settings")
        settings_button.clicked.connect(self.open_settings)

        toolbar_layout.addWidget(add_button)
        toolbar_layout.addStretch(1)
        toolbar_layout.addWidget(previous_button)
        toolbar_layout.addWidget(self.week_label, 1)
        toolbar_layout.addWidget(next_button)
        toolbar_layout.addStretch(1)
        toolbar_layout.addWidget(today_button)
        toolbar_layout.addWidget(settings_button)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self.week_view)
        scroll_area.setObjectName("plannerScroll")

        layout.addWidget(toolbar)
        layout.addWidget(scroll_area, 1)
        self.setCentralWidget(root)

    def refresh(self) -> None:
        self.week_label.setText(week_title(self.current_week_start))
        self.week_view.set_data(week_start=self.current_week_start, tasks=self.tasks, settings=self.settings)
        size = self.week_view.sizeHint()
        self.week_view.setMinimumSize(size)

    def add_task(self) -> None:
        initial_day = max(date.today(), self.current_week_start)
        if initial_day > self.current_week_start + timedelta(days=6):
            initial_day = self.current_week_start
        self.add_task_at(initial_day, self.settings.visible_start_hour * 60)

    def add_task_at(self, task_day: date, start_minutes: int) -> None:
        start_minutes = round_down_to_step(start_minutes, self.settings.snap_minutes)
        start_minutes = min(start_minutes, MINUTES_PER_DAY - self.settings.snap_minutes)
        dialog = TaskDialog(
            initial_day=task_day,
            initial_start_minutes=start_minutes,
            snap_minutes=self.settings.snap_minutes,
            parent=self,
        )
        if dialog.exec():
            self.tasks.append(dialog.get_task())
            self._save_and_refresh()

    def edit_task(self, task_id: str, occurrence_day: date | None = None) -> None:
        task = self._find_task(task_id)
        if not task:
            return
        dialog = TaskDialog(task=task, snap_minutes=self.settings.snap_minutes, parent=self)
        if dialog.exec():
            if dialog.delete_requested:
                self._delete_task(task_id, confirm=True)
                return
            updated = dialog.get_task()
            self.tasks = [updated if item.id == task_id else item for item in self.tasks]
            self._save_and_refresh()

    def delete_task(self, task_id: str) -> None:
        self._delete_task(task_id, confirm=True)

    def _delete_task(self, task_id: str, *, confirm: bool) -> None:
        task = self._find_task(task_id)
        if not task:
            return
        if confirm:
            message = "Delete this task?"
            if task.repeat_type != "none":
                message = "Delete this repeating task and all future visible occurrences?"
            answer = QMessageBox.question(
                self,
                "Delete Task",
                message,
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self.tasks = [item for item in self.tasks if item.id != task_id]
        self._save_and_refresh()

    def duplicate_task(self, task_id: str, occurrence_day: date) -> None:
        task = self._find_task(task_id)
        if not task:
            return
        self.tasks.append(task.duplicate_for_day(occurrence_day))
        self._save_and_refresh()

    def go_today(self) -> None:
        self.current_week_start = start_of_week(date.today(), self.settings.week_starts_on)
        self.refresh()

    def go_previous_week(self) -> None:
        self.current_week_start -= timedelta(days=7)
        self.refresh()

    def go_next_week(self) -> None:
        self.current_week_start += timedelta(days=7)
        self.refresh()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            self.settings = dialog.get_settings()
            self.store.save_settings(self.settings)
            self.current_week_start = start_of_week(self.current_week_start, self.settings.week_starts_on)
            self.refresh()

    def _find_task(self, task_id: str) -> PlannerTask | None:
        return next((task for task in self.tasks if task.id == task_id), None)

    def _save_and_refresh(self) -> None:
        self.store.save_tasks(self.tasks)
        self.refresh()
