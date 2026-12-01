# -*- coding: utf-8 -*-
"""
Halo — Settings Store
=====================
User settings in one JSON file under %APPDATA%/Halo (Windows) or
~/.config/halo (elsewhere). Defaults encode the product decisions;
every value the settings UI can change lives here and nowhere else.
"""

import json
import os
import sys

DEFAULTS = {
    "language": "ar",            # 'ar' | 'en' — UI language
    "theme": "light",            # 'dark' | 'light' | 'system'
    "activation_key": "alt",     # 'alt' | 'ctrl+alt' | 'shift' | 'ctrl'
    "autostart": False,          # start with Windows
    "output_mode": "same",       # 'same' folder as source | 'fixed'
    "output_dir": "",            # used when output_mode == 'fixed'
    "notify_on_done": True,      # tray notification per finished job
    "image_quality": 92,         # JPG/WebP quality
    "svg_quality": "balanced",   # 'fast' | 'balanced' | 'high'
    "first_run_done": False,
}


def _settings_path():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "Halo")
    else:
        folder = os.path.join(os.path.expanduser("~"), ".config", "halo")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "settings.json")


class Settings:
    def __init__(self, path=None):
        self.path = path or _settings_path()
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                self.data.update({k: v for k, v in saved.items()
                                  if k in DEFAULTS})
        except (OSError, ValueError):
            pass  # missing/corrupt file -> defaults, never a crash

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)  # atomic: no half-written settings

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        if key in DEFAULTS:
            self.data[key] = value
            self.save()
