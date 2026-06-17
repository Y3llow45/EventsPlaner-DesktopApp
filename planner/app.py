from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from .main_window import PlannerMainWindow


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Future Planner")
    app.setOrganizationName("Future Planner")

    styles_path = Path(__file__).resolve().parent.parent / "assets" / "styles.qss"
    if styles_path.exists():
        app.setStyleSheet(styles_path.read_text(encoding="utf-8"))

    window = PlannerMainWindow()
    window.show()
    return app.exec()
