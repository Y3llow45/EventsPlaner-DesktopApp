from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from PyQt6.QtCore import QPoint, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QCursor, QFont, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import QMenu, QWidget

from .models import PlannerSettings, PlannerTask, TaskInstance, expand_tasks
from .time_utils import day_header, format_minutes, format_hour_label, round_down_to_step, week_dates


@dataclass(slots=True)
class _HitBox:
    rect: QRectF
    instance: TaskInstance


class WeekView(QWidget):
    emptySlotDoubleClicked = pyqtSignal(object, int)
    taskDoubleClicked = pyqtSignal(str, object)
    taskDeleteRequested = pyqtSignal(str)
    taskDuplicateRequested = pyqtSignal(str, object)

    header_height = 42
    label_width = 62
    min_day_width = 150
    hour_height = 68

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.settings = PlannerSettings()
        self.week_start = date.today()
        self.tasks: list[PlannerTask] = []
        self._hitboxes: list[_HitBox] = []
        self.setMouseTracking(True)
        self.setAutoFillBackground(False)

    def set_data(self, *, week_start: date, tasks: list[PlannerTask], settings: PlannerSettings) -> None:
        self.week_start = week_start
        self.tasks = tasks
        self.settings = settings
        self.settings.normalize()
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:
        hours = self.settings.visible_end_hour - self.settings.visible_start_hour
        return QSize(self.label_width + self.min_day_width * 7, self.header_height + hours * self.hour_height + 1)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#FAFAFA"))

        self._hitboxes.clear()
        day_width = self._day_width()
        body_top = self.header_height
        body_bottom = body_top + self._body_height()

        self._paint_headers(painter, day_width)
        self._paint_grid(painter, day_width, body_top, body_bottom)
        self._paint_tasks(painter, day_width, body_top)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return

        point = event.position()
        hitbox = self._hitbox_at(point)
        if hitbox:
            self.taskDoubleClicked.emit(hitbox.instance.task.id, hitbox.instance.occurrence_day)
            return

        slot = self._slot_at(point)
        if slot:
            selected_day, start_minutes = slot
            self.emptySlotDoubleClicked.emit(selected_day, start_minutes)

    def mouseMoveEvent(self, event) -> None:
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor) if self._hitbox_at(event.position()) else QCursor())

    def contextMenuEvent(self, event) -> None:
        hitbox = self._hitbox_at(event.pos())
        if not hitbox:
            return

        menu = QMenu(self)
        edit_action = QAction("Edit", self)
        duplicate_action = QAction("Duplicate as single task", self)
        delete_action = QAction("Delete task", self)
        menu.addAction(edit_action)
        menu.addAction(duplicate_action)
        menu.addSeparator()
        menu.addAction(delete_action)

        selected = menu.exec(event.globalPos())
        if selected == edit_action:
            self.taskDoubleClicked.emit(hitbox.instance.task.id, hitbox.instance.occurrence_day)
        elif selected == duplicate_action:
            self.taskDuplicateRequested.emit(hitbox.instance.task.id, hitbox.instance.occurrence_day)
        elif selected == delete_action:
            self.taskDeleteRequested.emit(hitbox.instance.task.id)

    def _paint_headers(self, painter: QPainter, day_width: float) -> None:
        painter.fillRect(QRectF(0, 0, self.width(), self.header_height), QColor("#F4F5F7"))
        painter.setPen(QPen(QColor("#D2D6DC"), 1))
        painter.drawLine(0, self.header_height - 1, self.width(), self.header_height - 1)

        font = QFont(self.font())
        font.setPointSize(9)
        painter.setFont(font)
        painter.setPen(QColor("#555C66"))

        for index, day in enumerate(week_dates(self.week_start)):
            x = self.label_width + index * day_width
            rect = QRectF(x, 0, day_width, self.header_height)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, day_header(day))
            painter.setPen(QPen(QColor("#D2D6DC"), 1))
            painter.drawLine(int(x), 0, int(x), self.height())
            painter.setPen(QColor("#555C66"))

    def _paint_grid(self, painter: QPainter, day_width: float, body_top: int, body_bottom: int) -> None:
        painter.setPen(QPen(QColor("#DADDE2"), 1))
        painter.drawLine(self.label_width - 1, 0, self.label_width - 1, self.height())

        minor_pen = QPen(QColor("#ECEEF1"), 1)
        major_pen = QPen(QColor("#D6D9DE"), 1)
        label_pen = QPen(QColor("#636A73"))

        visible_start = self.settings.visible_start_hour
        visible_end = self.settings.visible_end_hour
        for hour in range(visible_start, visible_end + 1):
            y = body_top + (hour - visible_start) * self.hour_height
            painter.setPen(major_pen)
            painter.drawLine(0, int(y), self.width(), int(y))
            if hour < visible_end:
                painter.setPen(minor_pen)
                painter.drawLine(self.label_width, int(y + self.hour_height / 2), self.width(), int(y + self.hour_height / 2))

            if hour < visible_end:
                painter.setPen(label_pen)
                label_rect = QRectF(0, y + 4, self.label_width - 10, 22)
                painter.drawText(label_rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, format_hour_label(hour))

        painter.setPen(major_pen)
        for index in range(8):
            x = self.label_width + index * day_width
            painter.drawLine(int(x), body_top, int(x), body_bottom)

    def _paint_tasks(self, painter: QPainter, day_width: float, body_top: int) -> None:
        instances = expand_tasks(self.tasks, self.week_start)
        dates = week_dates(self.week_start)
        by_day = {day: [] for day in dates}
        visible_start = self.settings.visible_start_hour * 60
        visible_end = self.settings.visible_end_hour * 60

        for instance in instances:
            task = instance.task
            if task.end_minutes <= visible_start or task.start_minutes >= visible_end:
                continue
            by_day[instance.occurrence_day].append(instance)

        for day_index, day in enumerate(dates):
            day_x = self.label_width + day_index * day_width
            self._paint_day_tasks(
                painter=painter,
                instances=by_day[day],
                day_x=day_x,
                day_width=day_width,
                body_top=body_top,
                visible_start=visible_start,
                visible_end=visible_end,
            )

    def _paint_day_tasks(
        self,
        *,
        painter: QPainter,
        instances: list[TaskInstance],
        day_x: float,
        day_width: float,
        body_top: int,
        visible_start: int,
        visible_end: int,
    ) -> None:
        for group in self._overlap_groups(instances):
            placements = self._column_placements(group)
            column_count = max((column for _, column in placements), default=0) + 1
            gap = 4
            usable_width = day_width - 8
            task_width = max(42.0, (usable_width - gap * (column_count - 1)) / column_count)

            for instance, column in placements:
                task = instance.task
                clipped_start = max(task.start_minutes, visible_start)
                clipped_end = min(task.end_minutes, visible_end)
                top = body_top + ((clipped_start - visible_start) / 60) * self.hour_height
                height = max(34.0, ((clipped_end - clipped_start) / 60) * self.hour_height)
                left = day_x + 4 + column * (task_width + gap)
                rect = QRectF(left, top + 2, task_width, height - 4)
                self._draw_task(painter, rect, instance)
                self._hitboxes.append(_HitBox(rect=rect, instance=instance))

    def _draw_task(self, painter: QPainter, rect: QRectF, instance: TaskInstance) -> None:
        task = instance.task
        color = QColor(task.color)
        if not color.isValid():
            color = QColor("#2196A9")
        text_color = QColor("#111827") if self._is_light(color) else QColor("#FFFFFF")
        muted_color = QColor(text_color)
        muted_color.setAlpha(215)

        painter.setPen(QPen(color.darker(112), 1))
        painter.setBrush(color)
        painter.drawRoundedRect(rect, 7, 7)

        painter.setPen(text_color)
        time_font = QFont(self.font())
        time_font.setPointSize(8)
        time_font.setBold(True)
        painter.setFont(time_font)
        time_text = f"{format_minutes(task.start_minutes)} - {format_minutes(task.end_minutes)}"
        time_rect = rect.adjusted(8, 5, -8, -4)
        painter.drawText(time_rect, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter, time_text)

        title_top = rect.top() + 25
        if rect.height() < 46:
            return

        title_font = QFont(self.font())
        title_font.setPointSize(10)
        title_font.setBold(True)
        painter.setFont(title_font)
        metrics = QFontMetrics(title_font)
        title = metrics.elidedText(task.title, Qt.TextElideMode.ElideRight, int(rect.width()) - 16)
        painter.drawText(QRectF(rect.left() + 8, title_top, rect.width() - 16, 20), Qt.AlignmentFlag.AlignLeft, title)

        detail_font = QFont(self.font())
        detail_font.setPointSize(9)
        painter.setFont(detail_font)
        metrics = QFontMetrics(detail_font)
        detail_y = title_top + 22
        painter.setPen(muted_color)

        if task.place and detail_y + 16 < rect.bottom():
            place = metrics.elidedText(task.place, Qt.TextElideMode.ElideRight, int(rect.width()) - 16)
            painter.drawText(QRectF(rect.left() + 8, detail_y, rect.width() - 16, 18), Qt.AlignmentFlag.AlignLeft, place)
            detail_y += 19

        if task.note and detail_y + 16 < rect.bottom():
            note = metrics.elidedText(task.note.replace("\n", " "), Qt.TextElideMode.ElideRight, int(rect.width()) - 16)
            painter.drawText(QRectF(rect.left() + 8, detail_y, rect.width() - 16, 18), Qt.AlignmentFlag.AlignLeft, note)

    def _overlap_groups(self, instances: list[TaskInstance]) -> list[list[TaskInstance]]:
        ordered = sorted(instances, key=lambda instance: (instance.task.start_minutes, instance.task.end_minutes))
        groups: list[list[TaskInstance]] = []
        current: list[TaskInstance] = []
        current_end = -1
        for instance in ordered:
            if not current or instance.task.start_minutes < current_end:
                current.append(instance)
                current_end = max(current_end, instance.task.end_minutes)
            else:
                groups.append(current)
                current = [instance]
                current_end = instance.task.end_minutes
        if current:
            groups.append(current)
        return groups

    def _column_placements(self, instances: list[TaskInstance]) -> list[tuple[TaskInstance, int]]:
        columns: list[int] = []
        placements: list[tuple[TaskInstance, int]] = []
        for instance in sorted(instances, key=lambda item: (item.task.start_minutes, item.task.end_minutes)):
            selected_column = None
            for column, end_minutes in enumerate(columns):
                if instance.task.start_minutes >= end_minutes:
                    selected_column = column
                    columns[column] = instance.task.end_minutes
                    break
            if selected_column is None:
                selected_column = len(columns)
                columns.append(instance.task.end_minutes)
            placements.append((instance, selected_column))
        return placements

    def _slot_at(self, point: QPoint | QPoint) -> tuple[date, int] | None:
        if point.y() < self.header_height or point.x() < self.label_width:
            return None
        day_width = self._day_width()
        day_index = int((point.x() - self.label_width) / day_width)
        if not 0 <= day_index <= 6:
            return None
        visible_start = self.settings.visible_start_hour * 60
        minutes = visible_start + int(((point.y() - self.header_height) / self.hour_height) * 60)
        visible_end = self.settings.visible_end_hour * 60
        if minutes < visible_start or minutes >= visible_end:
            return None
        snapped = round_down_to_step(minutes, self.settings.snap_minutes)
        return self.week_start + timedelta(days=day_index), snapped

    def _hitbox_at(self, point: QPoint | QPoint) -> _HitBox | None:
        for hitbox in reversed(self._hitboxes):
            if hitbox.rect.contains(float(point.x()), float(point.y())):
                return hitbox
        return None

    def _day_width(self) -> float:
        return max(self.min_day_width, (self.width() - self.label_width) / 7)

    def _body_height(self) -> int:
        return (self.settings.visible_end_hour - self.settings.visible_start_hour) * self.hour_height

    def _is_light(self, color: QColor) -> bool:
        luminance = (0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()) / 255
        return luminance > 0.62
