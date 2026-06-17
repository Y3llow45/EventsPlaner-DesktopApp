from __future__ import annotations

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
)

from .models import PlannerSettings


class SettingsDialog(QDialog):
    def __init__(self, settings: PlannerSettings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setModal(True)

        self.start_hour = QSpinBox()
        self.start_hour.setRange(0, 23)
        self.start_hour.setSuffix(":00")
        self.start_hour.setValue(settings.visible_start_hour)

        self.end_hour = QSpinBox()
        self.end_hour.setRange(1, 24)
        self.end_hour.setSuffix(":00")
        self.end_hour.setValue(settings.visible_end_hour)

        self.week_start = QComboBox()
        self.week_start.addItem("Monday", 0)
        self.week_start.addItem("Sunday", 6)
        self.week_start.setCurrentIndex(1 if settings.week_starts_on == 6 else 0)

        self.snap_minutes = QComboBox()
        self.snap_minutes.addItem("15 minutes", 15)
        self.snap_minutes.addItem("30 minutes", 30)
        self.snap_minutes.addItem("60 minutes", 60)
        self.snap_minutes.setCurrentIndex({15: 0, 30: 1, 60: 2}.get(settings.snap_minutes, 1))

        form = QFormLayout()
        form.addRow("Visible start", self.start_hour)
        form.addRow("Visible end", self.end_hour)
        form.addRow("Week starts on", self.week_start)
        form.addRow("Click snap", self.snap_minutes)

        hint = QLabel("Visible end 24:00 is shown as midnight.")
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(buttons)

    def accept(self) -> None:
        if self.end_hour.value() <= self.start_hour.value():
            self.end_hour.setValue(min(24, self.start_hour.value() + 1))
            return
        super().accept()

    def get_settings(self) -> PlannerSettings:
        settings = PlannerSettings(
            visible_start_hour=self.start_hour.value(),
            visible_end_hour=self.end_hour.value(),
            week_starts_on=int(self.week_start.currentData()),
            snap_minutes=int(self.snap_minutes.currentData()),
        )
        settings.normalize()
        return settings
