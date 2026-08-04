from PySide6.QtCore import Qt, QTimer, Signal, QPropertyAnimation, QEasingCurve
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QGraphicsOpacityEffect


class BubbleWindow(QWidget):
    """台词气泡：独立置顶无边框窗口，悬浮在桌宠头顶，可点击"""

    clicked = Signal()

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._label = QLabel(self)
        self._label.setTextFormat(Qt.RichText)
        self._label.setWordWrap(True)
        self._label.setStyleSheet(
            "background: rgba(255,255,255,0.95); color:#333; "
            "border-radius: 12px; padding: 8px 12px; font-size: 13px;"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.addWidget(self._label)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(200)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.finished.connect(self._on_fade_done)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)
        self._contact = None
        self._pet = None

    @property
    def contact(self):
        return self._contact

    def show_bubble(self, pet_win, text, duration_ms, contact=None):
        self._contact = contact
        self._pet = pet_win
        self._label.setText(text)
        self.adjustSize()
        if self.width() > 320:
            self.setFixedWidth(320)
            self.adjustSize()
        self._place_above()
        self.show()
        self._fade_to(1.0)
        self._hide_timer.start(duration_ms)

    def reposition(self):
        if self.isVisible():
            self._place_above()

    def hide_now(self):
        self._hide_timer.stop()
        self._fade.stop()
        self.hide()

    def _place_above(self):
        pet = self._pet.geometry()
        x = pet.center().x() - self.width() // 2
        y = pet.top() - self.height() + 8
        screen = self._pet.screen()
        if screen is not None:
            avail = screen.availableGeometry()
            x = min(max(x, avail.left() + 4), avail.right() - self.width() - 4)
            y = max(y, avail.top() + 4)
        self.move(x, y)

    def _fade_out(self):
        self._fade_to(0.0)

    def _fade_to(self, value):
        self._fade.stop()
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(value)
        self._fade.start()

    def _on_fade_done(self):
        if self._effect.opacity() <= 0:
            self.hide()

    def mousePressEvent(self, event):
        self.hide_now()
        self.clicked.emit()
