#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
হালকা অ্যালার্ম — Light Alarm v1.4.0 — মাল্টি-পেইজ মডার্ন UI
Windows-এ ইনস্টলার (অ্যাডমিন) দিয়ে ইনস্টল করা যায়, সিস্টেম ট্রে-তে থাকে।
- প্রতি পেইজে যত কম অ্যাকশন দেওয়া যায় — হোম, অ্যালার্ম, নতুন, ইতিহাস, সেটিংস:
  আলাদা আলাদা পেইজ, প্রতিটায় শুধু ওই পেইজের কাজটুকু
- একাধিক অ্যালার্ম: প্রতিটার নিজের লেখা, সময় (মিনিটে), রং
- নির্দিষ্ট সময় পরপর স্ক্রিনের উপর ৫০% ট্রান্সপারেন্ট রঙের ওভারলে
- তার উপর বড় করে লেখা + মৃদু বিপ সাউন্ড
- যেকোনো মাউস মুভমেন্ট / ক্লিক / কি চাপলেই চলে যাবে
- অ্যাপের ভিতর থেকে বন্ধ না করা পর্যন্ত চলতেই থাকবে
- অ্যালার্ম + ইতিহাস %APPDATA%\\LightAlarm-এ সেভ থাকে — আনইনস্টল /
  আপডেট করলেও মুছে যায় না, ইনস্টলার ওটা ছোঁয় না
- উইন্ডো বন্ধ করলে অ্যাপ ট্রে আইকনে লুকিয়ে যায়, ব্যাকগ্রাউন্ডে চলতেই থাকে
- অ্যাডমিন আপডেট: ইনস্টলার অ্যাডমিন পারমিশন (UAC) চায়; অ্যাপের
  সেটিংস পেইজ থেকে "আপডেট চেক করুন" চাপলে নতুন ভার্সন থাকলে
  ইনস্টলার ডাউনলোড করে অ্যাডমিন হিসেবে (runas) চালানো হয়

চালানো:  python alarm.py
Windows-এ exe বানাতে:  build_exe.bat চালান (PyInstaller লাগবে, একবারই)
ইনস্টলার বানাতে:  installer.iss (Inno Setup) — GitHub Actions-এ অটো বানানো হয়
"""

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import wave
from datetime import datetime

import tkinter as tk
from tkinter import colorchooser, messagebox

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

try:
    import winreg
    HAS_WINREG = sys.platform == "win32"
except Exception:
    HAS_WINREG = False

# ইনস্টলার আপডেটের সময় অ্যাপ বন্ধ আছে কিনা বোঝার জন্য মিউটেক্স
# (installer.iss-এ AppMutex=LightAlarmAppMutex)
_MUTEX_HANDLE = None
if sys.platform == "win32":
    try:
        import ctypes
        _MUTEX_HANDLE = ctypes.windll.kernel32.CreateMutexW(None, False, "LightAlarmAppMutex")
    except Exception:
        pass

APP_NAME = "Light Alarm"
APP_VERSION = "1.5.6"
UPDATE_API_URL = "https://api.github.com/repos/muhammadmahdi0/reminder-app/releases/latest"
# রিমোট কনফিগ — ওয়েবসাইটের মতো ডাটা: এই ফাইলটা রিপোতে বদলালেই পরের বার
# অ্যাপ খুললে নতুন ডাটা (ঘোষণা, সেটিংস) চলে আসবে, ইনস্টল লাগবে না
REMOTE_CONFIG_URL = "https://raw.githubusercontent.com/muhammadmahdi0/reminder-app/main/remote-config.json"

THEMES = {
    "light": {
        "bg": "#F2F7F1", "card": "#FFFFFF", "card2": "#F8FAF8",
        "text": "#17211B", "muted": "#6B7280", "primary": "#0E7C5B",
        "primary_dark": "#0A6B4E", "gold": "#C9A227", "gold_soft": "#F5ECD0",
        "input": "#FFFFFF", "border": "#E3EAE4", "danger": "#C0392B",
        "danger_soft": "#FDECEA", "chip": "#E6F2EC", "header": "#0E7C5B",
        "header_text": "#FFFFFF", "sidebar": "#0B5C44", "sidebar_active": "#0E7C5B",
    },
    "dark": {
        "bg": "#121613", "card": "#1D211E", "card2": "#232824",
        "text": "#EDEFEA", "muted": "#9AA39B", "primary": "#1E8A63",
        "primary_dark": "#27A377", "gold": "#D4AF37", "gold_soft": "#332E16",
        "input": "#232824", "border": "#2E3530", "danger": "#E57373",
        "danger_soft": "#3A2222", "chip": "#1E2E26", "header": "#1E8A63",
        "header_text": "#FFFFFF", "sidebar": "#14201B", "sidebar_active": "#1E8A63",
    },
}


def app_data_dir():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~\\AppData\\Roaming")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    d = os.path.join(base, "LightAlarm")
    os.makedirs(d, exist_ok=True)
    return d


DATA_DIR = app_data_dir()
DATA_FILE = os.path.join(DATA_DIR, "alarms.json")
HISTORY_FILE = os.path.join(DATA_DIR, "history.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
REMOTE_CONFIG_FILE = os.path.join(DATA_DIR, "remote-config.json")
OLD_DATA_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "alarms.json"
)


def resource_path(name):
    """PyInstaller-এ বান্ডল করা ফাইল (যেমন icon.ico) খুঁজে বের করা।"""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(
        os.path.abspath(__file__)
    )
    return os.path.join(base, name)


def _make_soft_beep_wav(path, freq=880, duration=0.18, volume=0.25):
    rate = 44100
    n = int(rate * duration)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = b""
        for i in range(n):
            t = i / rate
            envelope = min(1.0, i / (rate * 0.02), (n - i) / (rate * 0.02))
            sample = int(32767 * volume * envelope * math.sin(2 * math.pi * freq * t))
            frames += struct.pack("<h", sample)
        wf.writeframes(frames)


def play_soft_beep():
    def _play():
        if HAS_WINSOUND:
            try:
                for _ in range(2):
                    winsound.Beep(880, 180)
                    time.sleep(0.12)
                return
            except Exception:
                pass
        try:
            tmp = os.path.join(tempfile.gettempdir(), "light_alarm_beep.wav")
            if not os.path.exists(tmp):
                _make_soft_beep_wav(tmp)
            players = []
            if sys.platform == "darwin":
                players = [["afplay", tmp]]
            else:
                players = [["paplay", tmp], ["aplay", tmp], ["ffplay", "-nodisp", "-autoexit", tmp]]
            for cmd in players:
                try:
                    subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=3)
                    subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=3)
                    return
                except Exception:
                    continue
        except Exception:
            pass
        try:
            print("\a", flush=True)
        except Exception:
            pass

    threading.Thread(target=_play, daemon=True).start()


def contrast_text_color(hex_color):
    try:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
        return "#ffffff" if luminance < 0.6 else "#000000"
    except Exception:
        return "#ffffff"


TEXT_COLOR_PRESETS = [
    ("auto", "অটো"),
    ("#FFFFFF", "সাদা"),
    ("#000000", "কালো"),
    ("#C9A227", "সোনালি"),
    ("#0E7C5B", "সবুজ"),
    ("#1565C0", "নীল"),
    ("#C62828", "লাল"),
]


def text_color_name(value):
    for hex_c, name in TEXT_COLOR_PRESETS:
        if hex_c == value:
            return name
    return value or "অটো"


def text_color_for(alarm):
    """অ্যালার্মের লেখার রং — 'auto' হলে ব্যাকগ্রাউন্ড দেখে নিজে বেছে নেয়।"""
    chosen = (alarm or {}).get("text_color", "auto") or "auto"
    if chosen == "auto":
        return contrast_text_color((alarm or {}).get("color", "#0e7c5b"))
    return chosen


def bengali_font(size, bold=False):
    # Windows-এ বাংলা ভাঙার আসল কারণ: Tk-এর ফন্ট খোঁজা (families()) ফ্রোজেন
    # অ্যাপে সবসময় "Nirmala UI" খুঁজে পায় না, তখন ফলব্যাক ফন্ট হয় Segoe UI —
    # যাতে বাংলা অক্ষরই নেই, তাই যুক্তাক্ষর ভেঙে আলাদা আলাদা দেখায়।
    # Nirmala UI Windows 10/11-এ বিল্ট-ইন, তাই Windows-এ সরাসরি ওটাই ব্যবহার করো।
    if sys.platform == "win32":
        return ("Nirmala UI", size, "bold" if bold else "normal")
    try:
        import tkinter.font as tkfont
        available = set(tkfont.families())
        for name in ("Noto Sans Bengali", "Nirmala UI", "Vrinda",
                     "SolaimanLipi", "Kalpurush"):
            if name in available:
                return (name, size, "bold" if bold else "normal")
    except Exception:
        pass
    return ("Noto Sans Bengali", size, "bold" if bold else "normal")


def _version_tuple(v):
    try:
        return tuple(int(x) for x in str(v).lstrip("v").split("."))
    except Exception:
        return (0,)


class Overlay:
    def __init__(self, root, text, color, on_close, text_color=None):
        self.root = root
        self.on_close = on_close
        self.closed = False
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        self.windows = []

        if sys.platform == "win32":
            bg = tk.Toplevel(root)
            bg.overrideredirect(True)
            bg.geometry(f"{sw}x{sh}+0+0")
            bg.configure(bg=color)
            bg.attributes("-topmost", True)
            bg.attributes("-alpha", 0.5)
            self.windows.append(bg)

            fg = tk.Toplevel(root)
            fg.overrideredirect(True)
            fg.geometry(f"{sw}x{sh}+0+0")
            fg.configure(bg="black")
            fg.attributes("-topmost", True)
            try:
                fg.attributes("-transparentcolor", "black")
            except Exception:
                pass
            fg.focus_set()
            label = tk.Label(
                fg, text=text,
                fg=text_color or contrast_text_color(color), bg="black",
                font=bengali_font(64, bold=True),
                wraplength=sw - 120, justify="center",
            )
            label.place(relx=0.5, rely=0.5, anchor="center")
            self.windows.append(fg)
        else:
            win = tk.Toplevel(root)
            win.overrideredirect(True)
            win.geometry(f"{sw}x{sh}+0+0")
            win.configure(bg=color)
            win.attributes("-topmost", True)
            try:
                win.attributes("-alpha", 0.65)
            except Exception:
                pass
            win.focus_set()
            label = tk.Label(
                win, text=text,
                fg=text_color or contrast_text_color(color), bg=color,
                font=bengali_font(64, bold=True),
                wraplength=sw - 120, justify="center",
            )
            label.place(relx=0.5, rely=0.5, anchor="center")
            self.windows.append(win)

        for w in self.windows:
            w.bind("<Motion>", lambda e: self.close())
            w.bind("<Button>", lambda e: self.close())
            w.bind("<Key>", lambda e: self.close())
            w.bind("<MouseWheel>", lambda e: self.close())
            for child in w.winfo_children():
                child.bind("<Motion>", lambda e: self.close())
                child.bind("<Button>", lambda e: self.close())

    def close(self):
        if self.closed:
            return
        self.closed = True
        for w in self.windows:
            try:
                w.destroy()
            except Exception:
                pass
        if self.on_close:
            self.on_close()


def _startup_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" "{os.path.abspath(__file__)}"'


def is_startup_enabled():
    if not HAS_WINREG:
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_READ,
        ) as key:
            winreg.QueryValueEx(key, "LightAlarm")
            return True
    except Exception:
        return False


def set_startup(enabled):
    if not HAS_WINREG:
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE,
        ) as key:
            if enabled:
                winreg.SetValueEx(key, "LightAlarm", 0, winreg.REG_SZ, _startup_command())
            else:
                try:
                    winreg.DeleteValue(key, "LightAlarm")
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


class LightAlarmApp:
    # পেইজ: (আইকন, নাম) — প্রতিটা পেইজে শুধু ওই পেইজের কাজটুকু
    PAGES = [
        ("home", "🏠  হোম"),
        ("alarms", "🔔  অ্যালার্ম"),
        ("add", "➕  নতুন"),
        ("history", "🕘  ইতিহাস"),
        ("settings", "⚙️  সেটিংস"),
    ]

    def __init__(self, root):
        self.root = root
        # পুরো অ্যাপের ডিফল্ট ফন্টই বাংলা-সক্ষম ফন্ট — কোনো উইজেট যাতে
        # ভুল ফন্টে (Segoe UI) পড়ে বাংলা ভেঙে না যায়
        try:
            self.root.option_add("*Font", bengali_font(12))
        except Exception:
            pass
        self.root.title(f"Light Alarm v{APP_VERSION}")
        try:
            self.root.iconbitmap(resource_path("icon.ico"))
        except Exception:
            pass
        self.root.geometry("720x680")
        self.root.minsize(640, 560)

        self.alarms = []
        self.history = []
        self.current_overlay = None
        self.overlay_queue = []
        self.selected_color = "#0e7c5b"
        self.selected_text_color = "auto"
        self.tray_icon = None
        _settings = self.load_settings()
        self.theme_name = _settings["theme"]
        self.auto_update = _settings["auto_update"]
        self.sound_on = _settings["sound_on"]
        self.dismissed_announcement = _settings["dismissed_announcement"]
        self.remote_config = {}
        self._last_update_check = 0.0
        self.preset_colors = [
            "#0E7C5B", "#1565C0", "#C62828", "#EF6C00",
            "#6A1B9A", "#00838F", "#AD1457", "#C9A227",
        ]
        self._pending_text = "পানি খান"
        self.current_page = "home"
        self.pages = {}
        self.nav_buttons = {}

        self.load_alarms()
        self.load_history()
        self.build_ui()
        self.show_page("home")
        self.refresh_list()
        self.refresh_history()
        self.setup_tray()
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self.tick()
        self.root.after(5000, self.maybe_auto_check_updates)
        self.root.after(3000, self.fetch_remote_config)

    @property
    def T(self):
        return THEMES[self.theme_name]

    def load_settings(self):
        data = {"theme": "light", "auto_update": True, "sound_on": True,
                "dismissed_announcement": ""}
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                if saved.get("theme") in THEMES:
                    data["theme"] = saved["theme"]
                if isinstance(saved.get("auto_update"), bool):
                    data["auto_update"] = saved["auto_update"]
                if isinstance(saved.get("sound_on"), bool):
                    data["sound_on"] = saved["sound_on"]
                if isinstance(saved.get("dismissed_announcement"), str):
                    data["dismissed_announcement"] = saved["dismissed_announcement"]
        except Exception:
            pass
        return data

    def save_settings(self):
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    {"theme": self.theme_name, "auto_update": self.auto_update,
                     "sound_on": self.sound_on,
                     "dismissed_announcement": self.dismissed_announcement},
                    f, ensure_ascii=False,
                )
        except Exception:
            pass

    def toggle_theme(self):
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.save_settings()
        self.auto_update_var.set(self.auto_update)
        self._pending_text = self.text_entry.get() if hasattr(self, "text_entry") else "পানি খান"
        page = self.current_page
        for w in self.root.winfo_children():
            w.destroy()
        self.pages = {}
        self.nav_buttons = {}
        self.build_ui()
        self.show_page(page)
        self.refresh_list()
        self.refresh_history()
        self.refresh_announcement()

    # --- ডেটা ---
    def load_alarms(self):
        if not os.path.exists(DATA_FILE) and os.path.exists(OLD_DATA_FILE):
            try:
                shutil.copyfile(OLD_DATA_FILE, DATA_FILE)
            except Exception:
                pass
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for a in data:
                    a["enabled"] = bool(a.get("enabled", True))
                    a["minutes"] = int(a.get("minutes", 30))
                    a["color"] = a.get("color", "#0e7c5b")
                    a["text_color"] = a.get("text_color", "auto") or "auto"
                    a["text"] = str(a.get("text", "")).strip() or "সময় হয়েছে"
                    a["next_time"] = time.time() + a["minutes"] * 60
                self.alarms = data
                return
            except Exception:
                pass
        self.alarms = [
            {"text": "পানি খান", "minutes": 30, "color": "#0e7c5b",
             "text_color": "auto",
             "enabled": True, "next_time": time.time() + 30 * 60},
        ]

    def save_alarms(self):
        try:
            data = [{k: v for k, v in a.items() if k != "next_time"}
                    for a in self.alarms]
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def load_history(self):
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    self.history = json.load(f)
                return
            except Exception:
                pass
        self.history = []

    def save_history(self):
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self.history[-200:], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def log_history(self, alarm):
        self.history.append({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "text": alarm["text"],
            "minutes": alarm["minutes"],
        })
        self.history = self.history[-200:]
        self.save_history()
        self.refresh_history()

    # --- অটো-আপডেট: আর ইনস্টল করতে হবে না ---
    # অ্যাপ নিজেই GitHub Releases দেখে, নতুন ভার্সনের exe ডাউনলোড করে,
    # ছোট একটা আপডেটার স্ক্রিপ্ট দিয়ে নিজের exe বদলে আবার চালু হয়।
    # Program Files-এ থাকলে আপডেটার একবার অ্যাডমিন পারমিশন (UAC) চাইবে,
    # নইলে চুপচাপ বদলে যাবে। অ্যালার্ম ও ইতিহাস %APPDATA%-তে থাকে, তাই
    # আপডেটে কিছু মুছবে না।

    def check_for_updates(self, manual=False):
        """নতুন ভার্সন আছে কিনা দেখে। manual=True হলে ফলাফল সবসময় জানাবে।"""
        def _work():
            try:
                req = urllib.request.Request(
                    UPDATE_API_URL, headers={"User-Agent": "LightAlarm"}
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.load(resp)
                latest = str(data.get("tag_name", "")).lstrip("v")
                assets = {a.get("name"): a.get("browser_download_url")
                          for a in data.get("assets", [])}
                url = assets.get("LightAlarm.exe")
                if not latest or _version_tuple(latest) <= _version_tuple(APP_VERSION):
                    if manual:
                        self.root.after(0, lambda: (
                            self.update_label.config(text=f"সর্বশেষ ভার্সনই আছে (v{APP_VERSION})"),
                            messagebox.showinfo("আপডেট", f"আপনার কাছে সর্বশেষ ভার্সনই আছে (v{APP_VERSION})।"),
                        ))
                    return
                if not url:
                    raise ValueError("নতুন exe-র লিংক পাওয়া যায়নি")
                if not getattr(sys, "frozen", False):
                    # সোর্স থেকে চালানো হচ্ছে — exe বদলানোর কিছু নেই
                    if manual:
                        self.root.after(0, lambda: messagebox.showinfo(
                            "আপডেট",
                            f"নতুন ভার্সন v{latest} এসেছে।\n"
                            "ইনস্টল করা অ্যাপে (LightAlarm.exe) অটো আপডেট হবে।",
                        ))
                    return
                self.root.after(0, lambda: self.update_label.config(
                    text=f"নতুন ভার্সন v{latest} ডাউনলোড করা হচ্ছে…"))
                threading.Thread(
                    target=lambda: self._download_exe_and_apply(url, latest),
                    daemon=True,
                ).start()
            except Exception as e:
                if manual:
                    self.root.after(0, lambda e=e: (
                        self.update_label.config(text="আপডেট চেক করা যায়নি — ইন্টারনেট দেখুন।"),
                        messagebox.showwarning("আপডেট", f"আপডেট চেক করা যায়নি:\n{e}"),
                    ))
        threading.Thread(target=_work, daemon=True).start()

    def _download_exe_and_apply(self, url, latest):
        try:
            upd_dir = os.path.join(tempfile.gettempdir(), "LightAlarm-update")
            os.makedirs(upd_dir, exist_ok=True)
            path = os.path.join(upd_dir, "LightAlarm.exe")
            req = urllib.request.Request(url, headers={"User-Agent": "LightAlarm"})
            with urllib.request.urlopen(req, timeout=120) as resp, open(path, "wb") as f:
                shutil.copyfileobj(resp, f)
            self.root.after(0, lambda: self._ask_apply_update(path, latest))
        except Exception as e:
            self.root.after(0, lambda e=e: (
                self.update_label.config(text="আপডেট ডাউনলোড করা যায়নি।"),
                messagebox.showwarning("আপডেট", f"আপডেট ডাউনলোড করা যায়নি:\n{e}"),
            ))

    def _ask_apply_update(self, new_exe_path, latest):
        if not messagebox.askyesno(
            "আপডেট এসেছে",
            f"নতুন ভার্সন v{latest} ডাউনলোড হয়েছে (এখন v{APP_VERSION})।\n"
            "এখনই আপডেট করে অ্যাপ আবার চালু করব?\n"
            "ইনস্টল করতে হবে না — অ্যাপ নিজেই নিজেকে বদলে নেবে।",
        ):
            self.update_label.config(text=f"নতুন ভার্সন v{latest} ডাউনলোড আছে — পরে আপডেট করা যাবে।")
            return
        self._apply_update(new_exe_path)

    def _apply_update(self, new_exe_path):
        """ছোট আপডেটার .bat লিখে চালায়, তারপর অ্যাপ নিজে বন্ধ হয়।
        .bat অ্যাপ বন্ধ হওয়ার জন্য ২ সেকেন্ড অপেক্ষা করে, exe বদলায়,
        Program Files-এ লিখতে না পারলে একবার অ্যাডমিন (UAC) চায়,
        তারপর নতুন ভার্সন চালু করে।"""
        if sys.platform != "win32":
            return
        target = sys.executable
        upd_dir = os.path.dirname(new_exe_path)
        bat_path = os.path.join(upd_dir, "update.bat")
        bat = (
            "@echo off\r\n"
            f'set "TARGET={target}"\r\n'
            f'set "NEWFILE={new_exe_path}"\r\n'
            'if "%1"=="elevated" goto docopy\r\n'
            "timeout /t 2 /nobreak >nul\r\n"
            'copy /y "%NEWFILE%" "%TARGET%" >nul 2>&1\r\n'
            "if not errorlevel 1 goto done\r\n"
            "powershell -NoProfile -Command \"Start-Process -FilePath '%~f0' -Verb RunAs -ArgumentList 'elevated'\"\r\n"
            "exit /b\r\n"
            ":docopy\r\n"
            "timeout /t 2 /nobreak >nul\r\n"
            'copy /y "%NEWFILE%" "%TARGET%" >nul 2>&1\r\n'
            ":done\r\n"
            'start "" "%TARGET%"\r\n'
        )
        try:
            with open(bat_path, "w", encoding="utf-8") as f:
                f.write(bat)
            os.startfile(bat_path)
        except Exception as e:
            messagebox.showwarning("আপডেট", f"আপডেট চালু করা যায়নি:\n{e}")
            return
        self.quit_app()

    def maybe_auto_check_updates(self):
        # অ্যাপ খোলার ৫ সেকেন্ড পর, তারপর কনফিগের ঘণ্টা পরপর — চুপচাপ চেক
        if not self.auto_update:
            return
        now = time.time()
        hours = 6
        try:
            hours = float((self.remote_config or {}).get("update_check_hours", 6) or 6)
        except Exception:
            pass
        if now - self._last_update_check < hours * 3600:
            return
        self._last_update_check = now
        threading.Thread(
            target=lambda: self.check_for_updates(manual=False), daemon=True
        ).start()

    # --- রিমোট কনফিগ: ওয়েবসাইটের মতো ডাটা আপডেট ---
    def fetch_remote_config(self):
        def _work():
            data = None
            try:
                req = urllib.request.Request(
                    REMOTE_CONFIG_URL, headers={"User-Agent": "LightAlarm"}
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.load(resp)
                with open(REMOTE_CONFIG_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
            except Exception:
                try:
                    with open(REMOTE_CONFIG_FILE, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception:
                    data = None
            if isinstance(data, dict):
                self.root.after(0, lambda: self.apply_remote_config(data))
        threading.Thread(target=_work, daemon=True).start()

    def apply_remote_config(self, data):
        self.remote_config = data
        self.refresh_announcement()

    def refresh_announcement(self):
        if not hasattr(self, "announce_card"):
            return
        text = (self.remote_config or {}).get("announcement", "") or ""
        ann_id = (self.remote_config or {}).get("announcement_id", "") or ""
        if not text or not ann_id or ann_id == self.dismissed_announcement:
            self.announce_card.pack_forget()
            return
        self.announce_label.config(text=text)
        self.announce_card.pack(fill="x", padx=14, pady=(6, 0), before=self.home_main_card)
        self._announce_id = ann_id

    def dismiss_announcement(self):
        self.dismissed_announcement = getattr(self, "_announce_id", "")
        self.save_settings()
        self.announce_card.pack_forget()

    # --- ট্রে ---
    def _tray_image(self):
        from PIL import Image as PILImage, ImageDraw as PILDraw
        img = PILImage.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = PILDraw.Draw(img)
        draw.ellipse([2, 2, 62, 62], fill=(14, 124, 91, 255))
        draw.ellipse([22, 14, 42, 34], fill=(255, 255, 255, 255))
        draw.rectangle([18, 32, 46, 38], fill=(255, 255, 255, 255))
        draw.ellipse([28, 40, 36, 48], fill=(201, 162, 39, 255))
        return img

    def setup_tray(self):
        if not HAS_TRAY:
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem("দেখান", lambda: self.root.after(0, self.show_window)),
                pystray.MenuItem("▶ সব চালু", lambda: self.root.after(0, self.start_all)),
                pystray.MenuItem("⏹ সব বন্ধ", lambda: self.root.after(0, self.stop_all)),
                pystray.MenuItem("বের হোন", lambda: self.root.after(0, self.quit_app)),
            )
            self.tray_icon = pystray.Icon(
                "LightAlarm", self._tray_image(), APP_NAME, menu
            )
            threading.Thread(target=self.tray_icon.run, daemon=True).start()
        except Exception:
            self.tray_icon = None

    def hide_to_tray(self):
        if HAS_TRAY and self.tray_icon is not None:
            self.root.withdraw()
        else:
            self.root.iconify()

    def show_window(self):
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except Exception:
            pass

    def quit_app(self):
        try:
            if self.tray_icon is not None:
                self.tray_icon.stop()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    # --- মডার্ন UI হেল্পার ---
    def _btn(self, parent, text, command, bg=None, fg="#FFFFFF", font_size=12, bold=True):
        T = self.T
        b = tk.Button(
            parent, text=text, command=command,
            bg=bg or T["primary"], fg=fg, activebackground=T["primary_dark"],
            activeforeground="#FFFFFF", relief="flat", bd=0,
            font=bengali_font(font_size, bold=bold),
            cursor="hand2", padx=14, pady=8,
        )
        return b

    def _card(self, parent, padx=14, pady=12):
        T = self.T
        f = tk.Frame(parent, bg=T["card"], highlightbackground=T["border"],
                     highlightthickness=1)
        f.pack(fill="x", padx=14, pady=6)
        inner = tk.Frame(f, bg=T["card"])
        inner.pack(fill="x", padx=padx, pady=pady)
        return f, inner

    def _page_title(self, parent, title, subtitle):
        T = self.T
        tk.Label(parent, text=title, bg=T["bg"], fg=T["text"],
                 font=bengali_font(20, bold=True)).pack(anchor="w", padx=16, pady=(16, 2))
        tk.Label(parent, text=subtitle, bg=T["bg"], fg=T["muted"],
                 font=bengali_font(12)).pack(anchor="w", padx=16, pady=(0, 8))

    # --- মাল্টি-পেইজ UI ---
    def build_ui(self):
        T = self.T
        self.root.configure(bg=T["bg"])
        main = tk.Frame(self.root, bg=T["bg"])
        main.pack(fill="both", expand=True)

        # বাম সাইডবার — শুধু নেভিগেশন
        sidebar = tk.Frame(main, bg=T["sidebar"], width=180)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="🔔", bg=T["sidebar"], fg="#FFFFFF",
                 font=("Segoe UI", 28)).pack(pady=(18, 0))
        tk.Label(sidebar, text=APP_NAME, bg=T["sidebar"], fg="#FFFFFF",
                 font=bengali_font(15, bold=True)).pack()
        tk.Label(sidebar, text=f"v{APP_VERSION}", bg=T["sidebar"], fg="#BFE3D2",
                 font=bengali_font(10)).pack(pady=(0, 16))
        for key, label in self.PAGES:
            b = tk.Button(
                sidebar, text=label, command=lambda k=key: self.show_page(k),
                bg=T["sidebar"], fg="#FFFFFF", activebackground=T["sidebar_active"],
                activeforeground="#FFFFFF", relief="flat", bd=0, anchor="w",
                font=bengali_font(13, bold=True), cursor="hand2", padx=18, pady=12,
            )
            b.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[key] = b
        tk.Label(sidebar, text="উইন্ডো বন্ধ করলে\nঅ্যাপ ট্রে-তে থাকবে",
                 bg=T["sidebar"], fg="#BFE3D2", font=bengali_font(10),
                 justify="left").pack(side="bottom", padx=14, pady=16, anchor="w")

        # ডানদিকে কনটেন্ট — একবারে একটা পেইজ
        self.content = tk.Frame(main, bg=T["bg"])
        self.content.pack(side="right", fill="both", expand=True)

        self._build_home_page()
        self._build_alarms_page()
        self._build_add_page()
        self._build_history_page()
        self._build_settings_page()

    def show_page(self, key):
        self.current_page = key
        T = self.T
        for k, page in self.pages.items():
            page.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        for k, b in self.nav_buttons.items():
            b.configure(bg=T["sidebar_active"] if k == key else T["sidebar"])
        if key == "alarms":
            self.refresh_list()
        elif key == "history":
            self.refresh_history()

    # পেইজ ১ — হোম: শুধু পরের অ্যালার্ম + ২টা অ্যাকশন
    def _build_home_page(self):
        T = self.T
        page = tk.Frame(self.content, bg=T["bg"])
        self.pages["home"] = page
        self._page_title(page, "হোম", "পরের অ্যালার্মের জন্য অপেক্ষা করছে")
        # ঘোষণা কার্ড — রিমোট কনফিগ থেকে আসে, ডিফল্টে লুকানো
        self.announce_card = tk.Frame(page, bg=T["gold"], highlightthickness=0)
        self.announce_label = tk.Label(
            self.announce_card, text="", bg=T["gold"], fg="#1A1F1C",
            font=bengali_font(12, bold=True), wraplength=420, justify="left",
        )
        self.announce_label.pack(side="left", fill="x", expand=True, padx=12, pady=10)
        tk.Button(self.announce_card, text="ঠিক আছে", command=self.dismiss_announcement,
                  bg=T["gold"], fg="#1A1F1C", relief="flat", bd=0,
                  font=bengali_font(11, bold=True), cursor="hand2",
                  padx=8, pady=4).pack(side="right", padx=8)
        _, card = self._card(page, padx=20, pady=20)
        self.home_main_card = card.master
        tk.Label(card, text="পরের অ্যালার্ম", bg=T["card"], fg=T["muted"],
                 font=bengali_font(12, bold=True)).pack()
        self.home_next_text = tk.Label(card, text="—", bg=T["card"], fg=T["text"],
                                       font=bengali_font(18, bold=True), wraplength=420,
                                       justify="center")
        self.home_next_text.pack(pady=(6, 2))
        self.home_countdown = tk.Label(card, text="—", bg=T["card"], fg=T["primary"],
                                       font=bengali_font(36, bold=True))
        self.home_countdown.pack()
        self.home_stats = tk.Label(card, text="", bg=T["card"], fg=T["muted"],
                                   font=bengali_font(12))
        self.home_stats.pack(pady=(8, 0))
        row = tk.Frame(page, bg=T["bg"])
        row.pack(fill="x", padx=14, pady=10)
        self._btn(row, "➕  নতুন অ্যালার্ম", lambda: self.show_page("add")).pack(
            side="left", fill="x", expand=True)
        self._btn(row, "🔔  সব অ্যালার্ম", lambda: self.show_page("alarms"),
                  bg=T["gold"], fg="#1A1F1C").pack(side="left", fill="x", expand=True, padx=(8, 0))

    # পেইজ ২ — অ্যালার্ম তালিকা: শুধু তালিকা + নতুন বোতাম
    def _build_alarms_page(self):
        T = self.T
        page = tk.Frame(self.content, bg=T["bg"])
        self.pages["alarms"] = page
        head = tk.Frame(page, bg=T["bg"])
        head.pack(fill="x", padx=16, pady=(16, 2))
        tk.Label(head, text="অ্যালার্ম", bg=T["bg"], fg=T["text"],
                 font=bengali_font(20, bold=True)).pack(side="left")
        self._btn(head, "➕  নতুন", lambda: self.show_page("add"),
                  font_size=11).pack(side="right")
        tk.Label(page, text="প্রতিটা কার্ডে চালু/বন্ধ, এখনই দেখান, মুছুন আছে।",
                 bg=T["bg"], fg=T["muted"], font=bengali_font(12)).pack(
                     anchor="w", padx=16, pady=(0, 8))
        canvas = tk.Canvas(page, bg=T["bg"], highlightthickness=0)
        scrollbar = tk.Scrollbar(page, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = tk.Frame(canvas, bg=T["bg"])
        canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        def _on_wheel(e):
            canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        canvas.bind_all("<MouseWheel>", _on_wheel)
        self.list_container = body

    # পেইজ ৩ — নতুন অ্যালার্ম: শুধু ফর্ম
    def _build_add_page(self):
        T = self.T
        page = tk.Frame(self.content, bg=T["bg"])
        self.pages["add"] = page
        self._page_title(page, "নতুন অ্যালার্ম", "লেখা, সময় আর রং দিন — বাকিটা অ্যাপ করবে")
        _, form = self._card(page)
        tk.Label(form, text="লেখা", bg=T["card"], fg=T["muted"],
                 font=bengali_font(11, bold=True)).pack(anchor="w")
        self.text_entry = tk.Entry(
            form, font=bengali_font(13), bg=T["input"], fg=T["text"],
            insertbackground=T["text"], relief="flat",
            highlightbackground=T["border"], highlightthickness=1,
        )
        self.text_entry.pack(fill="x", ipady=8)
        self.text_entry.insert(0, self._pending_text)
        row = tk.Frame(form, bg=T["card"])
        row.pack(fill="x", pady=(12, 0))
        tk.Label(row, text="প্রতি", bg=T["card"], fg=T["muted"],
                 font=bengali_font(11, bold=True)).pack(side="left")
        self.minutes_var = tk.IntVar(value=30)
        tk.Spinbox(row, from_=1, to=1440, textvariable=self.minutes_var, width=6,
                   font=bengali_font(13), bg=T["input"], fg=T["text"],
                   relief="flat", highlightbackground=T["border"],
                   highlightthickness=1).pack(side="left", padx=8, ipady=4)
        tk.Label(row, text="মিনিট পরপর", bg=T["card"], fg=T["muted"],
                 font=bengali_font(11, bold=True)).pack(side="left")
        tk.Label(form, text="রং", bg=T["card"], fg=T["muted"],
                 font=bengali_font(11, bold=True)).pack(anchor="w", pady=(12, 6))
        color_row = tk.Frame(form, bg=T["card"])
        color_row.pack(fill="x")
        self.color_buttons = {}
        for hex_c in self.preset_colors:
            b = tk.Button(
                color_row, text="●", bg=hex_c, fg=contrast_text_color(hex_c),
                activebackground=hex_c, relief="flat", bd=0,
                font=("Segoe UI", 16), cursor="hand2", width=3, pady=2,
                command=lambda h=hex_c: self.select_color(h),
            )
            b.pack(side="left", padx=3)
            self.color_buttons[hex_c] = b
        self._mark_selected_color()
        tk.Label(form, text="লেখার রং", bg=T["card"], fg=T["muted"],
                 font=bengali_font(11, bold=True)).pack(anchor="w", pady=(12, 6))
        text_color_row = tk.Frame(form, bg=T["card"])
        text_color_row.pack(fill="x")
        self.text_color_buttons = {}
        for hex_c, name in TEXT_COLOR_PRESETS:
            if hex_c == "auto":
                b = tk.Button(
                    text_color_row, text="অটো", bg=T["card2"], fg=T["text"],
                    relief="flat", bd=0, font=bengali_font(11, bold=True),
                    cursor="hand2", padx=10, pady=4,
                    command=lambda h=hex_c: self.select_text_color(h),
                )
            else:
                b = tk.Button(
                    text_color_row, text="●", bg=hex_c,
                    fg=contrast_text_color(hex_c),
                    activebackground=hex_c, relief="flat", bd=0,
                    font=("Segoe UI", 16), cursor="hand2", width=3, pady=2,
                    command=lambda h=hex_c: self.select_text_color(h),
                )
            b.pack(side="left", padx=3)
            self.text_color_buttons[hex_c] = b
        self._mark_selected_text_color()
        tk.Label(form, text="অটো রাখলে ব্যাকগ্রাউন্ডের রং দেখে লেখার রং নিজে বেছে নেবে।",
                 bg=T["card"], fg=T["muted"],
                 font=bengali_font(11)).pack(anchor="w", pady=(4, 0))
        tk.Button(form, text="🎨 অন্য রং…", command=self.pick_color,
                  bg=T["card2"], fg=T["text"], relief="flat", bd=0,
                  font=bengali_font(11), cursor="hand2", padx=10, pady=4).pack(
                      side="left", padx=6, pady=(8, 0))
        btn_row = tk.Frame(form, bg=T["card"])
        btn_row.pack(fill="x", pady=(14, 0))
        self._btn(btn_row, "➕  যোগ করুন", self.add_alarm).pack(side="left", fill="x", expand=True)
        self._btn(btn_row, "👁  প্রিভিউ", self.preview_new,
                  bg=T["gold"], fg="#1A1F1C").pack(side="left", fill="x", expand=True, padx=(8, 0))

    # পেইজ ৪ — ইতিহাস: শুধু তালিকা + মুছুন
    def _build_history_page(self):
        T = self.T
        page = tk.Frame(self.content, bg=T["bg"])
        self.pages["history"] = page
        head = tk.Frame(page, bg=T["bg"])
        head.pack(fill="x", padx=16, pady=(16, 2))
        tk.Label(head, text="ইতিহাস", bg=T["bg"], fg=T["text"],
                 font=bengali_font(20, bold=True)).pack(side="left")
        tk.Button(head, text="🗑  মুছুন", command=self.clear_history,
                  bg=T["danger_soft"], fg=T["danger"], relief="flat", bd=0,
                  font=bengali_font(11), cursor="hand2", padx=10, pady=4).pack(side="right")
        tk.Label(page, text="কখন কোন অ্যালার্ম বেজেছে।",
                 bg=T["bg"], fg=T["muted"], font=bengali_font(12)).pack(
                     anchor="w", padx=16, pady=(0, 8))
        _, hist = self._card(page)
        self.history_list = tk.Listbox(
            hist, height=18, font=bengali_font(11), bg=T["card"], fg=T["text"],
            relief="flat", highlightthickness=0, selectbackground=T["chip"],
        )
        self.history_list.pack(fill="both", expand=True)

    # পেইজ ৫ — সেটিংস: থিম, স্টার্টআপ, আপডেট, বের হওয়া
    def _build_settings_page(self):
        T = self.T
        page = tk.Frame(self.content, bg=T["bg"])
        self.pages["settings"] = page
        self._page_title(page, "সেটিংস", "থিম, সাউন্ড, স্টার্টআপ আর আপডেট")
        _, card = self._card(page)
        tk.Label(card, text="থিম", bg=T["card"], fg=T["text"],
                 font=bengali_font(13, bold=True)).pack(anchor="w")
        self._btn(card, "🌙  ডার্ক মোড" if self.theme_name == "light" else "☀️  লাইট মোড",
                  self.toggle_theme, bg=T["card2"], fg=T["text"]).pack(
                      anchor="w", pady=(8, 0))
        self.sound_var = tk.BooleanVar(value=self.sound_on)
        tk.Checkbutton(
            card, text="🔔 অ্যালার্মে বিপ সাউন্ড হবে",
            variable=self.sound_var, command=self.toggle_sound,
            bg=T["card"], fg=T["text"], selectcolor=T["card"],
            activebackground=T["card"], font=bengali_font(12),
            cursor="hand2",
        ).pack(anchor="w", pady=(12, 0))
        if HAS_WINREG:
            self.startup_var = tk.BooleanVar(value=is_startup_enabled())
            tk.Checkbutton(
                card, text="Windows চালু হলে অটো চালু হবে",
                variable=self.startup_var, command=self.toggle_startup,
                bg=T["card"], fg=T["text"], selectcolor=T["card"],
                activebackground=T["card"], font=bengali_font(12),
                cursor="hand2",
            ).pack(anchor="w", pady=(12, 0))
        tk.Label(card, text="ট্রে: উইন্ডো বন্ধ করলে অ্যাপ ট্রে আইকনে লুকিয়ে যায়।",
                 bg=T["card"], fg=T["muted"], font=bengali_font(11)).pack(
                     anchor="w", pady=(12, 0))

        _, upd = self._card(page)
        tk.Label(upd, text="আপডেট", bg=T["card"], fg=T["text"],
                 font=bengali_font(13, bold=True)).pack(anchor="w")
        tk.Label(upd, text=f"বর্তমান ভার্সন: v{APP_VERSION}",
                 bg=T["card"], fg=T["muted"], font=bengali_font(12)).pack(anchor="w", pady=(4, 0))
        self.update_label = tk.Label(upd, text="", bg=T["card"], fg=T["muted"],
                                     font=bengali_font(11))
        self.update_label.pack(anchor="w", pady=(4, 0))
        self.auto_update_var = tk.BooleanVar(value=self.auto_update)
        tk.Checkbutton(
            upd, text="নতুন ভার্সন এলে নিজে ডাউনলোড করবে (অটো আপডেট)",
            variable=self.auto_update_var, command=self.toggle_auto_update,
            bg=T["card"], fg=T["text"], selectcolor=T["card"],
            activebackground=T["card"], font=bengali_font(12),
            cursor="hand2",
        ).pack(anchor="w", pady=(6, 0))
        self._btn(upd, "🔄  আপডেট চেক করুন",
                  lambda: self.check_for_updates(manual=True)).pack(
            anchor="w", pady=(10, 0))
        tk.Label(upd, text="আপডেট করতে আর ইনস্টল করতে হবে না — অ্যাপ নিজেই\nনতুন ভার্সন ডাউনলোড করে নিজেকে বদলে আবার চালু হবে।\nProgram Files-এ থাকলে একবার অ্যাডমিন পারমিশন (UAC) চাইবে।",
                 bg=T["card"], fg=T["muted"], font=bengali_font(11)).pack(anchor="w", pady=(6, 0))

        self._btn(page, "❌  পুরো বন্ধ করুন", self.quit_app,
                  bg=T["danger"]).pack(padx=14, pady=12, anchor="w")

    def _mark_selected_color(self):
        for hex_c, b in self.color_buttons.items():
            b.configure(
                highlightbackground="#111111" if hex_c == self.selected_color else self.T["border"],
                highlightthickness=2 if hex_c == self.selected_color else 0,
            )

    def select_color(self, hex_c):
        self.selected_color = hex_c
        self._mark_selected_color()

    def select_text_color(self, hex_c):
        self.selected_text_color = hex_c
        self._mark_selected_text_color()

    def _mark_selected_text_color(self):
        for hex_c, b in self.text_color_buttons.items():
            b.configure(
                highlightbackground="#111111" if hex_c == self.selected_text_color else self.T["border"],
                highlightthickness=2 if hex_c == self.selected_text_color else 0,
            )

    def toggle_sound(self):
        self.sound_on = self.sound_var.get()
        self.save_settings()

    def toggle_auto_update(self):
        self.auto_update = self.auto_update_var.get()
        self.save_settings()
        if self.auto_update:
            self.maybe_auto_check_updates()

    def toggle_startup(self):
        ok = set_startup(self.startup_var.get())
        if not ok:
            messagebox.showwarning("হয়নি", "স্টার্টআপ সেটিং বদলানো যায়নি।")
            self.startup_var.set(is_startup_enabled())

    def pick_color(self):
        c = colorchooser.askcolor(title="ওভারলের রং বেছে নিন", initialcolor=self.selected_color)
        if c and c[1]:
            self.selected_color = c[1]
            if c[1] not in self.color_buttons:
                self._mark_selected_color()

    def add_alarm(self):
        text = self.text_entry.get().strip()
        if not text:
            messagebox.showwarning("লেখা দিন", "অ্যালার্মের লেখাটা লিখুন।")
            return
        try:
            minutes = int(self.minutes_var.get())
        except Exception:
            minutes = 30
        minutes = max(1, min(1440, minutes))
        self.alarms.append({
            "text": text, "minutes": minutes, "color": self.selected_color,
            "text_color": self.selected_text_color,
            "enabled": True, "next_time": time.time() + minutes * 60,
        })
        self.save_alarms()
        self.refresh_list()
        self.text_entry.delete(0, tk.END)
        self.show_page("alarms")

    def preview_new(self):
        text = self.text_entry.get().strip() or "প্রিভিউ"
        self.show_overlay(
            text, self.selected_color,
            text_color_for({"color": self.selected_color,
                            "text_color": self.selected_text_color}),
        )

    def refresh_list(self):
        T = self.T
        if not hasattr(self, "list_container"):
            return
        for w in self.list_container.winfo_children():
            w.destroy()
        if not self.alarms:
            tk.Label(self.list_container, text="এখনো কোনো অ্যালার্ম নেই — “নতুন” পেইজে গিয়ে যোগ করুন।",
                     bg=T["bg"], fg=T["muted"], font=bengali_font(12)).pack(pady=8, padx=14)
            return
        for idx, a in enumerate(self.alarms):
            card, inner = self._card(self.list_container)
            top = tk.Frame(inner, bg=T["card"])
            top.pack(fill="x")
            strip = tk.Frame(top, bg=a["color"], width=8)
            strip.pack(side="left", fill="y", padx=(0, 10))
            tk.Label(top, text=a["text"], bg=T["card"], fg=T["text"],
                     font=bengali_font(14, bold=True), wraplength=380,
                     justify="left").pack(side="left")
            pill_text = "● চালু" if a["enabled"] else "○ বন্ধ"
            pill_bg = T["chip"] if a["enabled"] else T["card2"]
            pill_fg = T["primary"] if a["enabled"] else T["muted"]
            tk.Label(top, text=pill_text, bg=pill_bg, fg=pill_fg,
                     font=bengali_font(11, bold=True), padx=10, pady=3).pack(side="right")
            nxt = datetime.fromtimestamp(a["next_time"]).strftime("%H:%M") if a.get("enabled") else "—"
            tk.Label(inner, text=f"প্রতি {a['minutes']} মিনিট  •  পরের বার {nxt}  •  লেখা: {text_color_name(a.get('text_color', 'auto'))}",
                     bg=T["card"], fg=T["muted"], font=bengali_font(11)).pack(anchor="w", pady=(4, 8))
            btns = tk.Frame(inner, bg=T["card"])
            btns.pack(fill="x")
            toggle_text = "⏸  বন্ধ করুন" if a["enabled"] else "▶  চালু করুন"
            self._btn(btns, toggle_text, lambda i=idx: self.toggle_index(i),
                      bg=T["card2"], fg=T["text"], font_size=11).pack(side="left", padx=(0, 6))
            self._btn(btns, "👁  এখনই দেখান", lambda i=idx: self.show_index(i),
                      bg=T["gold"], fg="#1A1F1C", font_size=11).pack(side="left", padx=(0, 6))
            self._btn(btns, "🗑  মুছুন", lambda i=idx: self.delete_index(i),
                      bg=T["danger_soft"], fg=T["danger"], font_size=11).pack(side="left")

    def refresh_history(self):
        if not hasattr(self, "history_list"):
            return
        self.history_list.delete(0, tk.END)
        for h in reversed(self.history[-50:]):
            self.history_list.insert(
                tk.END, f"{h.get('time', '')}  —  {h.get('text', '')}  ({h.get('minutes', '')} মিনিট)"
            )

    def clear_history(self):
        if messagebox.askyesno("ইতিহাস মুছুন", "সব ইতিহাস মুছে ফেলবেন?"):
            self.history = []
            self.save_history()
            self.refresh_history()

    def toggle_index(self, i):
        a = self.alarms[i]
        a["enabled"] = not a["enabled"]
        if a["enabled"]:
            a["next_time"] = time.time() + a["minutes"] * 60
        self.save_alarms()
        self.refresh_list()

    def delete_index(self, i):
        del self.alarms[i]
        self.save_alarms()
        self.refresh_list()

    def show_index(self, i):
        a = self.alarms[i]
        self.show_overlay(a["text"], a["color"], text_color_for(a))

    def stop_all(self):
        for a in self.alarms:
            a["enabled"] = False
        self.save_alarms()
        self.refresh_list()
        if self.current_overlay:
            self.current_overlay.close()

    def start_all(self):
        for a in self.alarms:
            a["enabled"] = True
            a["next_time"] = time.time() + a["minutes"] * 60
        self.save_alarms()
        self.refresh_list()

    def show_overlay(self, text, color, text_color=None):
        if self.current_overlay is not None:
            self.overlay_queue.append((text, color, text_color))
            return
        if self.sound_on:
            play_soft_beep()
        self.current_overlay = Overlay(
            self.root, text, color, on_close=self._overlay_closed,
            text_color=text_color,
        )

    def _overlay_closed(self):
        self.current_overlay = None
        if self.overlay_queue:
            text, color, text_color = self.overlay_queue.pop(0)
            self.show_overlay(text, color, text_color)

    def tick(self):
        now = time.time()
        changed = False
        for a in self.alarms:
            if a.get("enabled") and now >= a.get("next_time", now + 60):
                self.show_overlay(a["text"], a["color"], text_color_for(a))
                self.log_history(a)
                a["next_time"] = now + a["minutes"] * 60
                changed = True
        if changed:
            self.refresh_list()

        self.maybe_auto_check_updates()

        # হোম পেইজের কাউন্টডাউন
        upcoming = [a for a in self.alarms if a.get("enabled")]
        if hasattr(self, "home_countdown"):
            if upcoming:
                nxt = min(upcoming, key=lambda a: a["next_time"])
                diff = max(0, int(nxt["next_time"] - now))
                mins, secs = diff // 60, diff % 60
                self.home_next_text.config(text=f"“{nxt['text']}”")
                self.home_countdown.config(text=f"{mins:02d}:{secs:02d}")
                today = sum(1 for h in self.history
                            if h.get("time", "").startswith(datetime.now().strftime("%Y-%m-%d")))
                self.home_stats.config(
                    text=f"মোট {len(self.alarms)}টি অ্যালার্ম  •  {len(upcoming)}টি চালু  •  আজ বেজেছে {today} বার")
            else:
                self.home_next_text.config(text="কোনো অ্যালার্ম চালু নেই")
                self.home_countdown.config(text="--:--")
                self.home_stats.config(text=f"মোট {len(self.alarms)}টি অ্যালার্ম")
        self.root.after(1000, self.tick)


def main():
    root = tk.Tk()
    app = LightAlarmApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
