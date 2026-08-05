import random
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget, QLabel, QMenu, QApplication

from pet.pet_animator import PetAnimator
from pet.bubble import BubbleWindow
from pet.app_paths import assets_dir

SLEEP_AFTER_SEC = 120   # 无互动多久后休眠（秒）
MOOD_DECAY_MIN = 10     # 每10分钟无互动心情-1

FOODS = ["奶茶", "蛋糕", "泡面", "火锅", "鸡腿", "烤串", "冰淇淋", "西瓜", "薯条"]
FOOD_REACTIONS = {
    "奶茶": ["奶茶！我的最爱～", "珍珠全给我！"],
    "蛋糕": ["哇，小蛋糕！甜甜的～", "热量什么的不管啦！"],
    "泡面": ["泡面……你是在敷衍我吗！", "加个蛋才配得上我！"],
    "火锅": ["火锅！吹一吹，好烫好烫～", "冬天就是要吃火锅嘛！"],
    "鸡腿": ["大鸡腿！开心到起飞！", "咔哧咔哧，好吃！"],
    "烤串": ["烤串！孜然味好香～", "再来十串！"],
    "冰淇淋": ["冰淇淋！小心手凉哦～", "甜甜的，心情都变好了！"],
    "西瓜": ["西瓜！夏天必备！", "瓜甜不甜，人甜就行！"],
    "薯条": ["薯条薯条！蘸番茄酱！", "咔嚓咔嚓～"],
}
MOOD_HAPPY_LINES = ["今天心情超好！", "嘿嘿，和你一起真开心～", "我好喜欢你呀！"]
MOOD_SAD_LINES = ["哼，都不理我……", "你终于想起我了？", "有点想你……"]
WATER_LINES = ["该喝水啦～", "起来活动一下嘛，久坐不好哦", "眼睛累了吧，看看远处～"]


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
        self._prank_timer = QTimer(self)
        self._prank_timer.setSingleShot(True)
        self._prank_timer.timeout.connect(self._maybe_prank)
        self._chat_timer = QTimer(self)
        self._chat_timer.setSingleShot(True)
        self._chat_timer.timeout.connect(self._chat_idle)
        self._click_burst = 0
        self._last_click_time = 0.0
        self._drag_start_t = 0.0
        self._drag_dist = 0
        # 心情养成 / 喂食好感度
        self._mood = int(data.get("mood", 60))
        self._affection = int(data.get("affection", 0))
        self._last_interact = time.time()
        # 整点报时 / 喝水提醒
        self._hourly_chime_on = bool(data.get("hourly_chime", True))
        self._water_remind_on = bool(data.get("water_remind", True))
        self._last_chime_hour = -1
        self._mood_timer = QTimer(self)
        self._mood_timer.timeout.connect(self._mood_tick)
        self._mood_timer.start(60 * 1000)
        self._minute_timer = QTimer(self)
        self._minute_timer.timeout.connect(self._minute_tick)
        self._minute_timer.start(30 * 1000)
        self._water_timer = QTimer(self)
        self._water_timer.setSingleShot(True)
        self._water_timer.timeout.connect(self._water_remind)
        self._play_state("idle", loop=True)
        self._restart_sleep_timer()
        self._schedule_prank()
        self._schedule_chat()
        if self._water_remind_on:
            self._schedule_water()
        QTimer.singleShot(800, self._greet)
        # 位置校验放在最后：确保窗口几何信息已就绪
        QTimer.singleShot(0, self._ensure_visible)

    def resizeEvent(self, event):
        """窗口缩放时让 QLabel 始终填满窗口，角色随窗口整体缩放（不裁剪）"""
        self._label.setGeometry(self.rect())
        super().resizeEvent(event)

    def _ensure_visible(self):
        """每次启动：按当前屏幕居中并适配大小（不同分辨率/屏幕比例都合适）。

        - 默认大小（未手动调过 scale）按屏幕高度 35% 自适应
        - 窗口超出屏幕 90% 时自动缩小到能放下
        - 位置始终居中
        """
        screen = self.screen()
        if screen is None:
            self.move(self._restore_pos)
            return
        avail = screen.availableGeometry()
        base_w, base_h = self._animator.max_size()
        cur_scale = float(self.cfg.data.get("scale", 1.0))
        new_scale = cur_scale
        # 未手动调过大小（默认1.0）时按屏幕高度35%自动适配
        if abs(cur_scale - 1.0) < 1e-6 and base_h > 0:
            new_scale = avail.height() * 0.35 / base_h
        # 窗口超出屏幕90%时自动缩小
        if base_w > 0 and base_h > 0:
            max_scale = min(avail.width() * 0.9 / base_w,
                            avail.height() * 0.9 / base_h)
            new_scale = min(new_scale, max_scale)
        new_scale = min(4.0, max(0.15, new_scale))
        if abs(new_scale - cur_scale) > 1e-6:
            self.cfg.data["scale"] = round(new_scale, 3)
            self.cfg.save()
            self.setFixedSize(max(1, int(base_w * new_scale)),
                              max(1, int(base_h * new_scale)))
        # 居中显示
        self.move(avail.center().x() - self.width() // 2,
                  avail.center().y() - self.height() // 2)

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
        now = time.monotonic()
        if now - self._last_click_time < 1.0:
            self._click_burst += 1
        else:
            self._click_burst = 1
        self._last_click_time = now
        if self._click_burst >= 5:
            self._click_burst = 0
            self._play_state("native", loop=False, on_done=self._back_to_idle)
            self._say(random.choice(["再点我生气啦！", "略略略～不理你了"]))
            self._interact()
            return
        self._play_state("wink", loop=False, on_done=self._back_to_idle)
        self._interact()
        self._restart_sleep_timer()
        self._schedule_prank()

    def _say(self, text, ms=3500):
        self._bubble.show_bubble(self, text, ms)

    def _say_random(self):
        level = self._mood_level()
        if level == "happy" and random.random() < 0.5:
            self._say(random.choice(MOOD_HAPPY_LINES))
        elif level == "sad":
            self._say(random.choice(MOOD_SAD_LINES))
        else:
            lines = self.cfg.data.get("lines") or ["嘿嘿～"]
            self._say(random.choice(lines))

    # ---------- 心情养成 ----------

    def _interact(self, bonus=5):
        """互动一次：心情提升，记录互动时间"""
        self._mood = min(100, self._mood + bonus)
        self._last_interact = time.time()

    def _mood_level(self):
        if self._mood >= 70:
            return "happy"
        if self._mood < 30:
            return "sad"
        return "normal"

    def _mood_tick(self):
        # 每10分钟无互动，心情-1（久不理会慢慢失落）
        if time.time() - self._last_interact > MOOD_DECAY_MIN * 60:
            self._mood = max(0, self._mood - 1)

    def _mood_text(self):
        names = {"happy": "开心", "normal": "普通", "sad": "失落"}
        return names.get(self._mood_level(), "普通")

    def _save_stats(self):
        self.cfg.data["mood"] = self._mood
        self.cfg.data["affection"] = self._affection
        self.cfg.save()

    # ---------- 喂食系统 ----------

    def _feed(self):
        if self._sleeping:
            self._wake_up()
        food = random.choice(FOODS)
        self._affection += 5
        self._interact(bonus=8)
        self._save_stats()
        self._play_state("notice", loop=False, on_done=self._back_to_idle)
        react = random.choice(FOOD_REACTIONS[food])
        self._say(f"{food}？{react}", 4000)

    # ---------- 整点报时 ----------

    def _minute_tick(self):
        now = time.localtime()
        if now.tm_min == 0 and now.tm_hour != self._last_chime_hour:
            self._last_chime_hour = now.tm_hour
            if self._hourly_chime_on and not self._sleeping:
                self._hourly_chime(now.tm_hour)

    def _hourly_chime(self, h):
        if h >= 22 or h < 6:
            self._say(random.choice([f"都这么晚了还不睡！", f"{h}点了，熬夜会长黑眼圈的！"]))
        elif h == 12:
            self._say("中午啦，记得吃饭哦～")
        else:
            self._say(random.choice([f"{h}点了哦～", f"现在是{h}点整！"]))
        self._play_state("wink", loop=False, on_done=self._back_to_idle)

    def _toggle_chime(self, on):
        self._hourly_chime_on = on
        self.cfg.data["hourly_chime"] = on
        self.cfg.save()

    # ---------- 喝水提醒 ----------

    def _schedule_water(self):
        self._water_timer.start(random.randint(45, 60) * 60 * 1000)

    def _water_remind(self):
        if self._water_remind_on and not self._sleeping:
            self._say(random.choice(WATER_LINES), 4000)
        self._schedule_water()

    def _toggle_water(self, on):
        self._water_remind_on = on
        self.cfg.data["water_remind"] = on
        self.cfg.save()
        if on:
            self._schedule_water()
        else:
            self._water_timer.stop()

    # ---------- 启动问候 / 定时闲聊 ----------

    def _greet(self):
        h = time.localtime().tm_hour
        if h >= 22 or h < 6:
            self._say("这么晚还不睡呀～")
        elif h < 12:
            self._say("早呀，想我了吗～")
        else:
            self._say("嘿嘿，我醒啦～")
        self._play_state("notice", loop=False, on_done=self._back_to_idle)

    def _schedule_chat(self):
        self._chat_timer.start(random.randint(120, 240) * 1000)

    def _chat_idle(self):
        if not self._sleeping and not self._drag_playing:
            self._say_random()
        self._schedule_chat()

    def _play_native(self):
        if not self._sleeping:
            self._play_state("native", loop=False, on_done=self._back_to_idle)

    def _play_notice(self):
        if not self._sleeping:
            self._play_state("notice", loop=False, on_done=self._back_to_idle)
            self._bubble.show_bubble(self, random.choice(["戳我干嘛！", "痒痒的啦！"]), 2500)

    # ---------- 随机彩蛋（吐舌头） ----------

    def _schedule_prank(self):
        # 40~90 秒随机触发一次吐舌头，让桌宠显得有"自己的想法"
        self._prank_timer.start(random.randint(40, 90) * 1000)

    def _maybe_prank(self):
        if (not self._sleeping and not self._drag_playing
                and self._current_state in ("idle", "wink")):
            self._play_state("native", loop=False, on_done=self._back_to_idle)
        self._schedule_prank()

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
        if not self._sleeping:
            self._play_state("notice", loop=False, on_done=self._back_to_idle)
            self._say(random.choice(["干嘛点我的气泡！", "哼，不理你！"]))

    # ---------- 鼠标事件：拖拽 / 单击 ----------

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._pressed = True
            self._moved = False
            self._press_global = e.globalPosition().toPoint()
            self._win_start = self.pos()
            self._drag_start_t = time.monotonic()
            self._drag_dist = 0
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
                self._drag_dist = max(self._drag_dist, delta.manhattanLength())
                if not self._drag_playing:
                    self._drag_playing = True
                    self._play_state("drag", loop=True)
                    self._say("喂喂！放我下来！", 2000)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._pressed:
            self._pressed = False
            if self._drag_playing:
                self._drag_playing = False
                # 快速甩动（距离/时间超阈值）会"晕"，否则只是"哎哟"
                dur = max(0.05, time.monotonic() - self._drag_start_t)
                speed = self._drag_dist / dur
                self._play_state("notice", loop=False, on_done=self._back_to_idle)
                if speed > 3000:
                    self._say(random.choice(["晕晕的…", "转晕啦～"]))
                else:
                    self._say(random.choice(["哎哟～", "放我下来嘛…"]), 2500)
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
                self._play_state("notice", loop=False, on_done=self._back_to_idle)
                self._say_random()
                self._interact()
                self._restart_sleep_timer()
                self._schedule_prank()
            elif not is_double and not self._suppress_click:
                self._on_clicked()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("说句话", self._say_random)
        menu.addAction("吐舌头", self._play_native)
        menu.addAction("戳一下", self._play_notice)
        menu.addSeparator()
        menu.addAction("喂食", self._feed)
        status_act = menu.addAction(f"心情：{self._mood_text()}（{self._mood}）  好感度：{self._affection}")
        status_act.setEnabled(False)
        menu.addSeparator()
        chime_act = menu.addAction("整点报时")
        chime_act.setCheckable(True)
        chime_act.setChecked(self._hourly_chime_on)
        chime_act.toggled.connect(self._toggle_chime)
        water_act = menu.addAction("喝水提醒")
        water_act.setCheckable(True)
        water_act.setChecked(self._water_remind_on)
        water_act.toggled.connect(self._toggle_water)
        menu.addSeparator()
        menu.addAction("放大", lambda: self._zoom(1.2))
        menu.addAction("缩小", lambda: self._zoom(1 / 1.2))
        menu.addSeparator()
        menu.addAction("退出", self._quit)
        menu.exec(event.globalPos())

    def _quit(self):
        """右键退出：保存位置后直接结束进程（Qt.Tool 窗口关闭不会退出事件循环）"""
        self.cfg.data["window"] = {"x": self.x(), "y": self.y()}
        self._save_stats()
        self._bubble.hide_now()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    # ---------- 缩放 ----------

    def _zoom(self, factor):
        cur = float(self.cfg.data.get("scale", 1.0))
        new = min(4.0, max(0.15, cur * factor))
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
        self._save_stats()
        self._bubble.hide_now()
        super().closeEvent(event)
