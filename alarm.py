#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
হালকা অ্যালার্ম — Light Alarm v1.3.0 — মডার্ন UI
Windows-এ ইনস্টলার দিয়ে ইনস্টল করা যায়, সিস্টেম ট্রে-তে থাকে।
- একাধিক অ্যালার্ম: প্রতিটার নিজের লেখা, সময় (মিনিটে), রং
- নির্দিষ্ট সময় পরপর স্ক্রিনের উপর ৫০% ট্রান্সপারেন্ট রঙের ওভারলে
- তার উপর বড় করে লেখা + মৃদু বিপ সাউন্ড
- যেকোনো মাউস মুভমেন্ট / ক্লিক / কি চাপলেই চলে যাবে
- অ্যাপের ভিতর থেকে বন্ধ না করা পর্যন্ত চলতেই থাকবে
- অ্যালার্ম + ইতিহাস %APPDATA%\\LightAlarm-এ সেভ থাকে — আনইনস্টল /
  আপডেট করলেও মুছে যায় না, ইনস্টলার ওটা ছোঁয় না
- উইন্ডো বন্ধ করলে অ্যাপ ট্রে আইকনে লুকিয়ে যায়, ব্যাকগ্রাউন্ডে চলতেই থাকে
- মডার্ন UI: সবুজ-সোনালি থিম, কার্ড ডিজাইন, ডার্ক / লাইট মোড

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

APP_NAME = "হালকা অ্যালার্ম"
APP_VERSION = "1.3.0"

# --- মডার্ন থিম: সবুজ-সোনালি, সাইটের প্যালেট ---
THEMES = {
    "light": {
        "bg": "#F2F7F1", "card": "#FFFFFF", "card2": "#F8FAF8",
        "text": "#17211B", "muted": "#6B7280", "primary": "#0E7C5B",
        "primary_dark": "#0A6B4E", "gold": "#C9A227", "gold_soft": "#F5ECD0",
        "input": "#FFFFFF", "border": "#E3EAE4", "danger": "#C0392B",
        "danger_soft": "#FDECEA", "chip": "#E6F2EC", "header": "#0E7C5B",
        "header_text": "#FFFFFF", "shadow": "#E3EAE4",
    },
    "dark": {
        "bg": "#121613", "card": "#1D211E", "card2": "#232824",
        "text": "#EDEFEA", "muted": "#9AA39B", "primary": "#1E8A63",
        "primary_dark": "#27A377", "gold": "#D4AF37", "gold_soft": "#332E16",
        "input": "#232824", "border": "#2E3530", "danger": "#E57373",
        "danger_soft": "#3A2222", "chip": "#1E2E26", "header": "#1E8A63",
        "header_text": "#FFFFFF", "shadow": "#1D211E",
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
OLD_DATA_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "alarms.json"
)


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


def bengali_font(size, bold=False):
    try:
        import tkinter.font as tkfont
        available = set(tkfont.families())
        for name in ("Noto Sans Bengali", "Nirmala UI", "Vrinda",
                     "SolaimanLipi", "Kalpurush", "Segoe UI"):
            if name in available:
                return (name, size, "bold" if bold else "normal")
    except Exception:
        pass
    return ("", size, "bold" if bold else "normal")


class Overlay:
    def __init__(self, root, text, color, on_close):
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
                fg, text=text, fg=contrast_text_color(color), bg="black",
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
                win, text=text, fg=contrast_text_color(color), bg=color,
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
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} — Light Alarm v{APP_VERSION}")
        self.root.geometry("640x860")
        self.root.minsize(580, 680)

        self.alarms = []
        self.history = []
        self.current_overlay = None
        self.overlay_queue = []
        self.selected_color = "#0e7c5b"
        self.tray_icon = None
        self.theme_name = self.load_settings()
        self.preset_colors = [
            "#0E7C5B", "#1565C0", "#C62828", "#EF6C00",
            "#6A1B9A", "#00838F", "#AD1457", "#C9A227",
        ]
        self._pending_text = "পানি খান"

        self.load_alarms()
        self.load_history()
        self.build_ui()
        self.refresh_list()
        self.refresh_history()
        self.setup_tray()
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self.tick()

    # --- থিম ---
    @property
    def T(self):
        return THEMES[self.theme_name]

    def load_settings(self):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get("theme") in THEMES:
                return data["theme"]
        except Exception:
            pass
        return "light"

    def save_settings(self):
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump({"theme": self.theme_name}, f, ensure_ascii=False)
        except Exception:
            pass

    def toggle_theme(self):
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.save_settings()
        self._pending_text = self.text_entry.get() if hasattr(self, "text_entry") else "পানি খান"
        for w in self.root.winfo_children():
            w.destroy()
        self.build_ui()
        self.refresh_list()
        self.refresh_history()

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
                    a["text"] = str(a.get("text", "")).strip() or "সময় হয়েছে"
                    a["next_time"] = time.time() + a["minutes"] * 60
                self.alarms = data
                return
            except Exception:
                pass
        self.alarms = [
            {"text": "পানি খান", "minutes": 30, "color": "#0e7c5b",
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
        hover = bg or T["primary"]
        def on_enter(_e, b=b, hover=hover):
            b.configure(bg=T["primary_dark"] if hover == T["primary"] else hover)
        def on_leave(_e, b=b, hover=hover):
            b.configure(bg=hover)
        # প্রাইমারি বোতামে হোভারে গাঢ় হবে, অন্যগুলোতে একই থাকবে
        b.bind("<Enter>", on_enter)
        b.bind("<Leave>", on_leave)
        return b

    def _card(self, parent, padx=14, pady=12):
        T = self.T
        f = tk.Frame(parent, bg=T["card"], highlightbackground=T["border"],
                     highlightthickness=1)
        f.pack(fill="x", padx=14, pady=6)
        inner = tk.Frame(f, bg=T["card"])
        inner.pack(fill="x", padx=padx, pady=pady)
        return f, inner

    # --- UI ---
    def build_ui(self):
        T = self.T
        self.root.configure(bg=T["bg"])

        # হেডার — সবুজ ব্যানার + সোনালি লাইন
        header = tk.Frame(self.root, bg=T["header"], height=86)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="🔔  " + APP_NAME, bg=T["header"], fg=T["header_text"],
                 font=bengali_font(20, bold=True)).pack(side="left", padx=18, pady=(14, 0), anchor="w")
        tk.Label(header, text="নির্দিষ্ট সময় পরপর স্ক্রিনে লেখা ভেসে উঠবে  •  মৃদু বিপ  •  টাচ করলেই চলে যাবে",
                 bg=T["header"], fg="#D8EFE6", font=bengali_font(11)).pack(
                     side="left", padx=18, anchor="w")
        theme_btn = tk.Button(
            header, text="🌙 ডার্ক" if self.theme_name == "light" else "☀️ লাইট",
            command=self.toggle_theme, bg="#FFFFFF", fg=T["primary"],
            activebackground="#E6F2EC", relief="flat", bd=0,
            font=bengali_font(11, bold=True), cursor="hand2", padx=12, pady=6,
        )
        theme_btn.pack(side="right", padx=16, pady=22)
        tk.Frame(self.root, bg=T["gold"], height=3).pack(fill="x")

        # স্ক্রল করা যাবে এমন মূল অংশ
        canvas = tk.Canvas(self.root, bg=T["bg"], highlightthickness=0)
        scrollbar = tk.Scrollbar(self.root, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        body = tk.Frame(canvas, bg=T["bg"])
        canvas.create_window((0, 0), window=body, anchor="nw")
        def _on_conf(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
        body.bind("<Configure>", _on_conf)
        def _on_wheel(e):
            canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        canvas.bind_all("<MouseWheel>", _on_wheel)
        self._body = body

        # পরের অ্যালার্ম — স্ট্যাটাস পিল
        self.status_label = tk.Label(
            body, text="", bg=T["chip"], fg=T["primary"],
            font=bengali_font(12, bold=True), padx=12, pady=8,
        )
        self.status_label.pack(fill="x", padx=14, pady=(12, 2))

        # নতুন অ্যালার্ম কার্ড
        _, form = self._card(body)
        tk.Label(form, text="✦  নতুন অ্যালার্ম", bg=T["card"], fg=T["text"],
                 font=bengali_font(15, bold=True)).pack(anchor="w")
        tk.Label(form, text="লেখা", bg=T["card"], fg=T["muted"],
                 font=bengali_font(11, bold=True)).pack(anchor="w", pady=(10, 2))
        self.text_entry = tk.Entry(
            form, font=bengali_font(13), bg=T["input"], fg=T["text"],
            insertbackground=T["text"], relief="flat",
            highlightbackground=T["border"], highlightthickness=1,
        )
        self.text_entry.pack(fill="x", ipady=8)
        self.text_entry.insert(0, self._pending_text)

        row = tk.Frame(form, bg=T["card"])
        row.pack(fill="x", pady=(10, 0))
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
        tk.Button(form, text="🎨 অন্য রং…", command=self.pick_color,
                  bg=T["card2"], fg=T["text"], relief="flat", bd=0,
                  font=bengali_font(11), cursor="hand2", padx=10, pady=4).pack(
                      side="left", padx=6)

        btn_row = tk.Frame(form, bg=T["card"])
        btn_row.pack(fill="x", pady=(14, 0))
        self._btn(btn_row, "➕  যোগ করুন", self.add_alarm).pack(side="left", fill="x", expand=True)
        self._btn(btn_row, "👁  প্রিভিউ", self.preview_new,
                  bg=T["gold"], fg="#1A1F1C").pack(side="left", fill="x", expand=True, padx=(8, 0))

        # অ্যালার্ম তালিকা — কার্ড আকারে
        tk.Label(body, text="আপনার অ্যালার্মগুলো", bg=T["bg"], fg=T["text"],
                 font=bengali_font(15, bold=True)).pack(anchor="w", padx=16, pady=(12, 2))
        self.list_container = tk.Frame(body, bg=T["bg"])
        self.list_container.pack(fill="x")

        # নিচের কন্ট্রোল
        _, ctrl = self._card(body)
        self._btn(ctrl, "▶  সব চালু", self.start_all).pack(side="left", fill="x", expand=True)
        self._btn(ctrl, "⏹  সব বন্ধ", self.stop_all,
                  bg=T["danger"]).pack(side="left", fill="x", expand=True, padx=(8, 0))
        self._btn(ctrl, "🔽  ট্রে-তে লুকান", self.hide_to_tray,
                  bg=T["card2"], fg=T["text"]).pack(side="left", fill="x", expand=True, padx=(8, 0))

        if HAS_WINREG:
            self.startup_var = tk.BooleanVar(value=is_startup_enabled())
            tk.Checkbutton(
                body, text="Windows চালু হলে অটো চালু হবে",
                variable=self.startup_var, command=self.toggle_startup,
                bg=T["bg"], fg=T["text"], selectcolor=T["card"],
                activebackground=T["bg"], font=bengali_font(11),
                cursor="hand2",
            ).pack(anchor="w", padx=16, pady=4)

        # ইতিহাস
        _, hist = self._card(body)
        hist_top = tk.Frame(hist, bg=T["card"])
        hist_top.pack(fill="x")
        tk.Label(hist_top, text="🕘  ইতিহাস", bg=T["card"], fg=T["text"],
                 font=bengali_font(15, bold=True)).pack(side="left")
        tk.Button(hist_top, text="🗑 মুছুন", command=self.clear_history,
                  bg=T["danger_soft"], fg=T["danger"], relief="flat", bd=0,
                  font=bengali_font(11), cursor="hand2", padx=10, pady=4).pack(side="right")
        self.history_list = tk.Listbox(
            hist, height=6, font=bengali_font(11), bg=T["card"], fg=T["text"],
            relief="flat", highlightthickness=0, selectbackground=T["chip"],
        )
        self.history_list.pack(fill="x", pady=(8, 0))

        tk.Label(body, text="উইন্ডো বন্ধ করলে অ্যাপ ট্রে আইকনে লুকিয়ে যাবে, অ্যালার্ম চলতেই থাকবে।\nওভারলে এলে মাউস একটু নাড়ালেই বা ক্লিক করলেই চলে যাবে।",
                 bg=T["bg"], fg=T["muted"], font=bengali_font(10)).pack(pady=12)
        tk.Button(body, text="❌  পুরো বন্ধ করুন", command=self.quit_app,
                  bg=T["bg"], fg=T["danger"], relief="flat", bd=0,
                  font=bengali_font(11), cursor="hand2").pack(pady=(0, 16))

    def _mark_selected_color(self):
        for hex_c, b in self.color_buttons.items():
            b.configure(
                highlightbackground="#111111" if hex_c == self.selected_color else self.T["border"],
                highlightthickness=2 if hex_c == self.selected_color else 0,
            )

    def select_color(self, hex_c):
        self.selected_color = hex_c
        self._mark_selected_color()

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
            "enabled": True, "next_time": time.time() + minutes * 60,
        })
        self.save_alarms()
        self.refresh_list()
        self.text_entry.delete(0, tk.END)
        self.text_entry.insert(0, "")

    def preview_new(self):
        text = self.text_entry.get().strip() or "প্রিভিউ"
        self.show_overlay(text, self.selected_color)

    # --- অ্যালার্ম কার্ড তালিকা ---
    def refresh_list(self):
        T = self.T
        if not hasattr(self, "list_container"):
            return
        for w in self.list_container.winfo_children():
            w.destroy()
        if not self.alarms:
            tk.Label(self.list_container, text="এখনো কোনো অ্যালার্ম নেই — উপরে লিখে যোগ করুন।",
                     bg=T["bg"], fg=T["muted"], font=bengali_font(12)).pack(pady=8)
            return
        for idx, a in enumerate(self.alarms):
            card, inner = self._card(self.list_container)
            # রঙের স্ট্রিপ + লেখা
            top = tk.Frame(inner, bg=T["card"])
            top.pack(fill="x")
            strip = tk.Frame(top, bg=a["color"], width=8)
            strip.pack(side="left", fill="y", padx=(0, 10))
            tk.Label(top, text=a["text"], bg=T["card"], fg=T["text"],
                     font=bengali_font(14, bold=True)).pack(side="left")
            pill_text = "● চালু" if a["enabled"] else "○ বন্ধ"
            pill_bg = T["chip"] if a["enabled"] else T["card2"]
            pill_fg = T["primary"] if a["enabled"] else T["muted"]
            tk.Label(top, text=pill_text, bg=pill_bg, fg=pill_fg,
                     font=bengali_font(11, bold=True), padx=10, pady=3).pack(side="right")
            nxt = datetime.fromtimestamp(a["next_time"]).strftime("%H:%M") if a.get("enabled") else "—"
            tk.Label(inner, text=f"প্রতি {a['minutes']} মিনিট  •  পরের বার {nxt}",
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
        self.show_overlay(a["text"], a["color"])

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

    def show_overlay(self, text, color):
        if self.current_overlay is not None:
            self.overlay_queue.append((text, color))
            return
        play_soft_beep()
        self.current_overlay = Overlay(self.root, text, color, on_close=self._overlay_closed)

    def _overlay_closed(self):
        self.current_overlay = None
        if self.overlay_queue:
            text, color = self.overlay_queue.pop(0)
            self.show_overlay(text, color)

    def tick(self):
        now = time.time()
        changed = False
        for a in self.alarms:
            if a.get("enabled") and now >= a.get("next_time", now + 60):
                self.show_overlay(a["text"], a["color"])
                self.log_history(a)
                a["next_time"] = now + a["minutes"] * 60
                changed = True
        if changed:
            self.refresh_list()

        upcoming = [a for a in self.alarms if a.get("enabled")]
        if hasattr(self, "status_label"):
            if upcoming:
                nxt = min(upcoming, key=lambda a: a["next_time"])
                mins = max(0, int((nxt["next_time"] - now) // 60))
                secs = max(0, int((nxt["next_time"] - now) % 60))
                self.status_label.config(
                    text=f"⏰  পরের অ্যালার্ম: “{nxt['text']}” — {mins} মিনিট {secs} সেকেন্ড পর")
            else:
                self.status_label.config(text="⏸  সব অ্যালার্ম বন্ধ আছে।")
        self.root.after(1000, self.tick)


def main():
    root = tk.Tk()
    app = LightAlarmApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
