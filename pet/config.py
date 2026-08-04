import json
import shutil
import sys
from pathlib import Path

from pet.app_paths import config_path

DEFAULTS = {
    "contacts": [],
    "lines": ["嘿，我在呢！", "今天也要元气满满呀～", "你回来啦？", "抱抱～"],
    "assets_dir": "assets",
    "fps": 12,
    "scale": 1.0,
    "window": {"x": 200, "y": 300},
}


class Config:
    def __init__(self, path=None):
        self.path = Path(path) if path else config_path()
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.data = self._builtin_config()
        for k, v in DEFAULTS.items():
            if k not in self.data:
                self.data[k] = v

    def _builtin_config(self):
        """首次运行：从 exe 内置的 config.json 读取默认配置"""
        base = Path(getattr(sys, "_MEIPASS", ""))
        builtin = base / "config.json"
        if builtin.exists():
            try:
                return json.loads(builtin.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {}

    def save(self):
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
