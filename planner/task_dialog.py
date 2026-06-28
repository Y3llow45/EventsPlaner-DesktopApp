from __future__ import annotations

from datetime import date, timedelta

from PyQt6.QtCore import QDate
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .models import DEFAULT_COLORS, REPEAT_DAILY, REPEAT_NONE, REPEAT_WEEKLY, PlannerTask
from .time_utils import MINUTES_PER_DAY, format_minutes, time_options


class TaskDialog(QDialog):
    def __init__(
        self,
        *,
        task: PlannerTask | None = None,
        initial_day: date | None = None,
        initial_start_minutes: int = 8 * 60,
        snap_minutes: int = 15,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit Task" if task else "Add Task")
        self.setModal(True)
        self._existing_id = task.id if task else None
        self._selected_color = task.color if task else DEFAULT_COLORS[0]
        self._snap_minutes = snap_minutes
        self.delete_requested = False

        base_day = task.day if task else initial_day or date.today()
        start_minutes = task.start_minutes if task else initial_start_minutes
        end_minutes = task.end_minutes if task else min(MINUTES_PER_DAY, initial_start_minutes + 60)

        self.title_input = QLineEdit(task.title if task else "")
        self.title_input.setPlaceholderText("Task name")

        self.place_input = QLineEdit(task.place if task else "")
        self.place_input.setPlaceholderText("Room, place, or link")

        self.note_input = QTextEdit(task.note if task else "")
        self.note_input.setPlaceholderText("Notes")
        self.note_input.setFixedHeight(86)

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate(base_day.year, base_day.month, base_day.day))

        self.start_input = self._make_time_combo(start_minutes)
        self.end_input = self._make_time_combo(end_minutes)

        self.repeat_input = QComboBox()
        self.repeat_input.addItem("Do not repeat", REPEAT_NONE)
        self.repeat_input.addItem("Weekly on the same day", REPEAT_WEEKLY)
        self.repeat_input.addItem("Every day", REPEAT_DAILY)
        repeat_type = task.repeat_type if task else REPEAT_NONE
        repeat_index = {REPEAT_NONE: 0, REPEAT_WEEKLY: 1, REPEAT_DAILY: 2}.get(repeat_type, 0)
        self.repeat_input.setCurrentIndex(repeat_index)

        repeat_until = task.repeat_until if task and task.repeat_until else base_day + timedelta(weeks=4)
        self.until_input = QDateEdit()
        self.until_input.setCalendarPopup(True)
        self.until_input.setDate(QDate(repeat_until.year, repeat_until.month, repeat_until.day))

        self.color_button = QPushButton()
        self.color_button.setObjectName("colorButton")
        self.color_button.clicked.connect(self._pick_custom_color)
        self._refresh_color_button()

        form = QFormLayout()
        form.addRow("Name", self.title_input)
        form.addRow("Date", self.date_input)
        form.addRow("Start", self.start_input)
        form.addRow("End", self.end_input)
        form.addRow("Place", self.place_input)
        form.addRow("Note", self.note_input)
        form.addRow("Repeat", self.repeat_input)
        form.addRow("Repeat until", self.until_input)
        form.addRow("Color", self._build_color_row())

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        if task:
            delete_button = buttons.addButton("Delete", QDialogButtonBox.ButtonRole.DestructiveRole)
            delete_button.clicked.connect(self._request_delete)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

        self.repeat_input.currentIndexChanged.connect(self._sync_repeat_state)
        self.date_input.dateChanged.connect(self._sync_min_until_date)
        self._sync_repeat_state()
        self._sync_min_until_date()
        self.title_input.setFocus()

    def _make_time_combo(self, selected_minutes: int) -> QComboBox:
        combo = QComboBox()
        selected_index = 0
        for index, (label, minutes) in enumerate(time_options(15)):
            combo.addItem(label, minutes)
            if minutes == selected_minutes:
                selected_index = index
        combo.setCurrentIndex(selected_index)
        return combo

    def _build_color_row(self) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.color_button)
        for color in DEFAULT_COLORS:
            button = QPushButton()
            button.setFixedSize(24, 24)
            button.setToolTip(color)
            button.setStyleSheet(f"background: {color}; border: 1px solid rgba(0, 0, 0, 35); border-radius: 12px;")
            button.clicked.connect(lambda checked=False, value=color: self._set_color(value))
            layout.addWidget(button)
        layout.addStretch(1)
        return row

    def _set_color(self, color: str) -> None:
        self._selected_color = color
        self._refresh_color_button()

    def _pick_custom_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._selected_color), self, "Choose Task Color")
        if color.isValid():
            self._set_color(color.name())

    def _refresh_color_button(self) -> None:
        self.color_button.setText(self._selected_color)
        self.color_button.setStyleSheet(f"background: {self._selected_color};")

    def _sync_repeat_state(self) -> None:
        self.until_input.setEnabled(self.repeat_input.currentData() != REPEAT_NONE)

    def _sync_min_until_date(self) -> None:
        selected_day = self._selected_day()
        qdate = QDate(selected_day.year, selected_day.month, selected_day.day)
        self.until_input.setMinimumDate(qdate)
        if self.until_input.date() < qdate:
            self.until_input.setDate(qdate)

    def _selected_day(self) -> date:
        qdate = self.date_input.date()
        return date(qdate.year(), qdate.month(), qdate.day())

    def _selected_until_day(self) -> date:
        qdate = self.until_input.date()
        return date(qdate.year(), qdate.month(), qdate.day())

    def accept(self) -> None:
        if self.delete_requested:
            super().accept()
            return

        title = self.title_input.text().strip()
        if not title:
            QMessageBox.warning(self, "Missing name", "Add a task name first.")
            return
        if int(self.end_input.currentData()) <= int(self.start_input.currentData()):
            QMessageBox.warning(self, "Invalid time", "The end time needs to be after the start time.")
            return
        super().accept()

    def get_task(self) -> PlannerTask:
        repeat_type = str(self.repeat_input.currentData())
        repeat_until = self._selected_until_day() if repeat_type != REPEAT_NONE else None
        task = PlannerTask(
            id=self._existing_id or PlannerTask.create(
                day=self._selected_day(),
                start_minutes=int(self.start_input.currentData()),
                end_minutes=int(self.end_input.currentData()),
                title=self.title_input.text().strip(),
            ).id,
            day=self._selected_day(),
            start_minutes=int(self.start_input.currentData()),
            end_minutes=int(self.end_input.currentData()),
            title=self.title_input.text().strip(),
            place=self.place_input.text().strip(),
            note=self.note_input.toPlainText().strip(),
            color=self._selected_color,
            repeat_type=repeat_type,
            repeat_until=repeat_until,
        )
        task.normalize()
        return task

    def _request_delete(self) -> None:
        self.delete_requested = True
        self.accept()
