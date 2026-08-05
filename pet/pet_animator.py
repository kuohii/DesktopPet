from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal, Qt
from PySide6.QtGui import QPixmap, QPainter, QColor, QBrush, QPen, QMovie, QImageReader


def make_placeholder(size=160):
    """无素材时的占位图：圆形笑脸，保证程序始终能跑"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QBrush(QColor(255, 200, 87)))
    p.setPen(QPen(QColor(230, 150, 30), 4))
    p.drawEllipse(8, 8, size - 16, size - 16)
    p.setBrush(QBrush(QColor(70, 45, 20)))
    p.setPen(Qt.NoPen)
    eye_r = max(5, size // 26)
    p.drawEllipse(int(size * 0.36), int(size * 0.38), eye_r * 2, eye_r * 2)
    p.drawEllipse(int(size * 0.64), int(size * 0.38), eye_r * 2, eye_r * 2)
    pen = QPen(QColor(70, 45, 20), max(3, size // 40))
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.drawArc(int(size * 0.30), int(size * 0.42), int(size * 0.40), int(size * 0.34), 0, -180 * 16)
    p.end()
    return pm


class PetAnimator(QObject):
    """动画状态机：idle(循环) / click(播一次) / notice(播一次)。

    素材目录 assets/<state>/ 下放 frame_000.png... 帧序列（推荐），
    或单个 .gif（用 QMovie 直读）。缺素材时回退到占位图。
    """

    frame_changed = Signal(QPixmap)
    animation_done = Signal()

    def __init__(self, assets_dir="assets", fps=12, parent=None):
        super().__init__(parent)
        self._fps = max(1, int(fps))
        base = Path(assets_dir)
        self._pixmaps = {}   # state -> [QPixmap]
        self._movies = {}    # state -> QMovie
        for state in ("idle", "wink", "native", "sleep", "drag", "notice"):
            self._load_state(base, state)
        self._fallback = [make_placeholder()]
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._frames = self._fallback
        self._idx = 0
        self._looping = True
        self._on_done = None
        self._movie_cb = None
        self._current_movie = None

    def _load_state(self, base, state):
        d = base / state
        if not d.is_dir():
            return
        pngs = sorted(d.glob("*.png"))
        if pngs:
            frames = [QPixmap(str(p)) for p in pngs]
            frames = [f for f in frames if not f.isNull()]
            if frames:
                self._pixmaps[state] = frames
            return
        gifs = list(d.glob("*.gif"))
        if gifs:
            movie = QMovie(str(gifs[0]), parent=self)
            movie.finished.connect(self._movie_finished)
            self._movies[state] = movie

    def max_size(self):
        w = h = 0
        for frames in self._pixmaps.values():
            for pm in frames:
                w = max(w, pm.width())
                h = max(h, pm.height())
        for movie in self._movies.values():
            size = QImageReader(movie.fileName()).size()
            w = max(w, size.width())
            h = max(h, size.height())
        if not w and not h:
            pm = self._fallback[0]
            w, h = pm.width(), pm.height()
        return w, h

    def play(self, state, loop=True, on_done=None):
        """开始播放某状态。GIF 走 QMovie 并返回它，PNG 帧走 QTimer 返回 None。"""
        movie = self._movies.get(state) or self._movies.get("idle")
        if movie is not None:
            if self._current_movie is not None and self._current_movie is not movie:
                self._current_movie.stop()
            self._current_movie = movie
            self._movie_cb = on_done
            movie.stop()
            movie.jumpToFrame(0)
            movie.setLoopCount(-1 if loop else 1)
            movie.start()
            return movie

        if self._current_movie is not None:
            self._current_movie.stop()
            self._current_movie = None
        frames = self._pixmaps.get(state) or self._pixmaps.get("idle") or self._fallback
        self._frames = frames
        self._idx = 0
        self._looping = loop
        self._on_done = on_done
        if len(frames) == 1:
            self.frame_changed.emit(frames[0])
            if not loop:
                self._finish_once()
            return None
        interval = max(30, int(1000 / self._fps))
        self._timer.start(interval)
        self._tick()
        return None

    def current_pixmap(self):
        return self._frames[self._idx]

    def stop(self):
        self._timer.stop()
        if self._current_movie is not None:
            self._current_movie.stop()

    def _tick(self):
        self.frame_changed.emit(self._frames[self._idx])
        self._idx += 1
        if self._idx >= len(self._frames):
            if self._looping:
                self._idx = 0
            else:
                self._timer.stop()
                self._finish_once()

    def _movie_finished(self):
        if self._movie_cb:
            cb, self._movie_cb = self._movie_cb, None
            cb()
        self.animation_done.emit()

    def _finish_once(self):
        if self._on_done:
            cb, self._on_done = self._on_done, None
            cb()
        self.animation_done.emit()
