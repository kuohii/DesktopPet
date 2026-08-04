import random
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget, QLabel, QMenu, QApplication

from pet.pet_animator import PetAnimator
from pet.bubble import BubbleWindow
from pet.app_paths import assets_dir

SLEEP_AFTER_SEC = 120   # 无互动多久后休眠（秒）


class PetWindow(QWidget):
    """透明置顶桌宠窗口：拖拽移动、单击互动、休眠、右键菜单"""

    def __init__(self, cfg):
        super().__init__(None)
        self.cfg = cfg
        self._last_release = 0.0
        self._suppress_click = False
        self._sleeping = False
        data = cfg.data
        self._animator = PetAnimator(
            assets_dir(), fps=data.get("fps", 12), parent=self
        )
        self._animator.frame_changed.connect(self._on_frame)
        self._label = QLabel(self)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setScaledContents(True)
        self._label.setAttribute(Qt.WA_TransparentForMouseEvents)
        w, h = self._animator.max_size()
        scale = float(data.get("scale", 1.0))
        self.setFixedSize(max(1, int(w * scale)), max(1, int(h * scale)))
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        pos = data.get("window", {})
        self._restore_pos = (int(pos.get("x", 200)), int(pos.get("y", 300)))
        self._bubble = BubbleWindow()
        self._bubble.clicked.connect(self._on_bubble_clicked)
        self._pressed = False
        self._moved = False
        self._drag_playing = False
        self._current_state = None
        self._current_looping = True
        self._press_global = None
        self._win_start = None
        self._sleep_timer = QTimer(self)
        self._sleep_timer.setSingleShot(True)
        self._sleep_timer.timeout.connect(self._go_sleep)
        self._play_state("idle", loop=True)
        self._restart_sleep_timer()
        # 位置校验放在最后：确保窗口几何信息已就绪
        QTimer.singleShot(0, self._ensure_visible)

    def _ensure_visible(self):
        """窗口位置超出屏幕范围时自动移到可见位置（换电脑/分辨率后不丢失）"""
        x, y = self._restore_pos
        self.move(x, y)
        screen = self.screen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        w, h = self.width(), self.height()
        if not (avail.left() <= x < avail.right() - w and
                avail.top() <= y < avail.bottom() - h):
            self.move(avail.center().x() - w // 2, avail.center().y() - h // 2)

    # ---------- 动画 ----------

    def _on_frame(self, pm):
        self._label.setPixmap(pm)

    def _play_state(self, state, loop=True, on_done=None):
        self._current_state = state
        self._current_looping = loop
        movie = self._animator.play(state, loop, on_done)
        if movie is not None:
            self._label.setMovie(movie)
        else:
            self._label.setPixmap(self._animator.current_pixmap())

    def _back_to_idle(self):
        self._play_state("idle", loop=True)

    # ---------- 互动 ----------

    def _on_clicked(self):
        if self._sleeping:
            self._wake_up()
            return
        self._play_state("click", loop=False, on_done=self._back_to_idle)
        self._say_random()
        self._restart_sleep_timer()

    def _say_random(self):
        lines = self.cfg.data.get("lines") or ["嘿嘿～"]
        self._bubble.show_bubble(self, random.choice(lines), 4000)

    # ---------- 休眠 ----------

    def _restart_sleep_timer(self):
        self._sleep_timer.start(SLEEP_AFTER_SEC * 1000)

    def _go_sleep(self):
        self._sleeping = True
        if "sleep" in self._animator._pixmaps or "sleep" in self._animator._movies:
            self._play_state("sleep", loop=True)
        else:
            self._play_state("idle", loop=True)

    def _wake_up(self):
        self._sleeping = False
        self._back_to_idle()
        self._bubble.show_bubble(self, "嗯？我在呢～", 3000)
        self._restart_sleep_timer()

    def _double_interval(self):
        app = QApplication.instance()
        if app is not None:
            return app.doubleClickInterval() / 1000.0
        return 0.4

    def _suppress_for(self):
        ms = int(self._double_interval() * 1000) + 80
        QTimer.singleShot(ms, self._release_suppress)

    def _release_suppress(self):
        self._suppress_click = False

    def _on_bubble_clicked(self):
        pass  # 纯桌宠：气泡点击暂无动作

    # ---------- 鼠标事件：拖拽 / 单击 ----------

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._pressed = True
            self._moved = False
            self._press_global = e.globalPosition().toPoint()
            self._win_start = self.pos()
            if self._sleeping:
                self._wake_up()

    def mouseMoveEvent(self, e):
        if self._pressed and self._press_global is not None:
            delta = e.globalPosition().toPoint() - self._press_global
            if delta.manhattanLength() > 4:
                self._moved = True
            if self._moved:
                self.move(self._win_start + delta)
                self._bubble.reposition()
                if not self._drag_playing:
                    self._drag_playing = True
                    self._play_state("drag", loop=True)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._pressed:
            self._pressed = False
            if self._drag_playing:
                self._drag_playing = False
                self._back_to_idle()
                self._restart_sleep_timer()
            if self._moved:
                self.cfg.data["window"] = {"x": self.x(), "y": self.y()}
                self.cfg.save()
                return
            now = time.monotonic()
            is_double = now - self._last_release < self._double_interval()
            self._last_release = now
            if is_double and not self._suppress_click:
                self._suppress_click = True
                self._suppress_for()
                # 双击暂无动作
            elif not is_double and not self._suppress_click:
                self._on_clicked()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("说句话", self._say_random)
        menu.addSeparator()
        menu.addAction("放大", lambda: self._zoom(1.2))
        menu.addAction("缩小", lambda: self._zoom(1 / 1.2))
        menu.addSeparator()
        menu.addAction("退出", self.close)
        menu.exec(event.globalPos())

    # ---------- 缩放 ----------

    def _zoom(self, factor):
        cur = float(self.cfg.data.get("scale", 1.0))
        new = min(4.0, max(0.4, cur * factor))
        if abs(new - cur) < 1e-6:
            return
        self.cfg.data["scale"] = round(new, 3)
        self.cfg.save()
        # 中心点保持不动
        center = self.frameGeometry().center()
        base_w, base_h = self._animator.max_size()
        self.setFixedSize(max(1, int(base_w * new)), max(1, int(base_h * new)))
        self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)
        self._bubble.reposition()
        # 当前动画帧可能已按旧尺寸渲染，重新播放当前状态刷新
        state = self._current_state
        self._play_state(state or "idle", loop=self._current_looping)

    def closeEvent(self, event):
        self.cfg.data["window"] = {"x": self.x(), "y": self.y()}
        self.cfg.save()
        self._bubble.hide_now()
        super().closeEvent(event)
