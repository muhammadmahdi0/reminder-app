#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
হালকা অ্যালার্ম — Light Alarm v1.2.0
খুবই লাইটওয়েট। Windows-এ ইনস্টলার দিয়ে ইনস্টল করা যায়, সিস্টেম ট্রে-তে থাকে।
- একাধিক অ্যালার্ম: প্রতিটার নিজের লেখা, সময় (মিনিটে), রং
- নির্দিষ্ট সময় পরপর স্ক্রিনের উপর ৫০% ট্রান্সপারেন্ট রঙের ওভারলে
- তার উপর বড় করে লেখা + মৃদু বিপ সাউন্ড
- যেকোনো মাউস মুভমেন্ট / ক্লিক / কি চাপলেই চলে যাবে
- অ্যাপের ভিতর থেকে বন্ধ না করা পর্যন্ত চলতেই থাকবে
- অ্যালার্ম + ইতিহাস %APPDATA%\\LightAlarm-এ সেভ থাকে — আনইনস্টল /
  আপডেট করলেও মুছে যায় না, ইনস্টলার ওটা ছোঁয় না
- উইন্ডো বন্ধ করলে অ্যাপ ট্রে আইকনে লুকিয়ে যায়, ব্যাকগ্রাউন্ডে চলতেই থাকে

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
from tkinter import colorchooser, messagebox, ttk

# Windows-এ winsound আছে, অন্য OS-এ নেই
try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

# সিস্টেম ট্রে (pystray + Pillow) — না থাকলে ট্রে ছাড়াই চলবে
try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

# Windows স্টার্টআপ (Registry Run key) — শুধু Windows-এ
try:
    import winreg
    HAS_WINREG = sys.platform == "win32"
except Exception:
    HAS_WINREG = False

APP_NAME = "হালকা অ্যালার্ম"
APP_VERSION = "1.2.0"


# ---------------------------------------------------------------------------
# ডেটা কোথায় থাকে — %APPDATA%\\LightAlarm (ইনস্টলার / আপডেটেও মুছে না)
# ---------------------------------------------------------------------------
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
# পুরনো ভার্সনে alarms.json স্ক্রিপ্টের পাশে থাকত — একবার মাইগ্রেট করে নেওয়া
OLD_DATA_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "alarms.json"
)


# ---------------------------------------------------------------------------
# মৃদু বিপ সাউন্ড — ভলিউম কম, ফ্রিকোয়েন্সি নরম (880 Hz, 0.18 সেকেন্ড x 2)
# ---------------------------------------------------------------------------
def _make_soft_beep_wav(path, freq=880, duration=0.18, volume=0.25):
    """খুব মৃদু sine-wave wav বানায়। volume 0.25 মানে খুব আস্তে।"""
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
    """ব্লক না করে আলাদা thread-এ ২ বার মৃদু বিপ দেয়।"""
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


# ---------------------------------------------------------------------------
# রং থেকে লেখার রং — গাঢ় ব্যাকগ্রাউন্ডে সাদা, হালকায় কালো
# ---------------------------------------------------------------------------
def contrast_text_color(hex_color):
    try:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
        return "#ffffff" if luminance < 0.6 else "#000000"
    except Exception:
        return "#ffffff"


# ---------------------------------------------------------------------------
# বাংলা ফন্ট — সিস্টেমে যেটা আছে সেটাই নেওয়া (Windows-এ Nirmala UI,
# Linux-এ Noto Sans Bengali, না থাকলে ডিফল্ট ফন্ট)
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# ফুলস্ক্রিন ওভারলে
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Windows স্টার্টআপ — Registry Run key
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# মূল অ্যাপ
# ---------------------------------------------------------------------------
class LightAlarmApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME} — Light Alarm v{APP_VERSION}")
        self.root.geometry("560x780")
        self.root.minsize(520, 640)

        self.alarms = []
        self.history = []
        self.current_overlay = None
        self.overlay_queue = []
        self.selected_color = "#0e7c5b"
        self.tray_icon = None

        self.load_alarms()
        self.load_history()
        self.build_ui()
        self.refresh_list()
        self.refresh_history()
        self.setup_tray()
        # X চাপলে বন্ধ হবে না — ট্রে-তে লুকিয়ে যাবে
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)
        self.tick()

    # --- ডেটা ---
    def load_alarms(self):
        # পুরনো জায়গা থেকে একবার মাইগ্রেট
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

    # --- সিস্টেম ট্রে ---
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

    # --- UI ---
    def build_ui(self):
        pad = {"padx": 10, "pady": 5}

        tk.Label(self.root, text="🔔 " + APP_NAME, font=("Noto Sans Bengali", 18, "bold")).pack(**pad)
        tk.Label(self.root, text="নির্দিষ্ট সময় পরপর স্ক্রিনে লেখা ভেসে উঠবে • মৃদু বিপ • মাউস নাড়ালেই চলে যাবে",
                 font=("Noto Sans Bengali", 10), fg="#666").pack()

        form = ttk.LabelFrame(self.root, text=" নতুন অ্যালার্ম ", padding=10)
        form.pack(fill="x", padx=10, pady=8)

        tk.Label(form, text="লেখা:").grid(row=0, column=0, sticky="w")
        self.text_entry = tk.Entry(form, font=("Noto Sans Bengali", 12))
        self.text_entry.grid(row=0, column=1, columnspan=3, sticky="ew", padx=5)
        self.text_entry.insert(0, "পানি খান")
        form.columnconfigure(1, weight=1)

        tk.Label(form, text="প্রতি:").grid(row=1, column=0, sticky="w", pady=6)
        self.minutes_var = tk.IntVar(value=30)
        tk.Spinbox(form, from_=1, to=1440, textvariable=self.minutes_var, width=6,
                   font=("Noto Sans Bengali", 12)).grid(row=1, column=1, sticky="w", padx=5, pady=6)
        tk.Label(form, text="মিনিট পরপর").grid(row=1, column=2, sticky="w")

        self.color_btn = tk.Button(form, text="  রং বেছে নিন  ", bg=self.selected_color,
                                   fg="white", command=self.pick_color)
        self.color_btn.grid(row=2, column=0, columnspan=2, sticky="w", pady=4)

        tk.Button(form, text="➕ যোগ করুন", font=("Noto Sans Bengali", 11, "bold"),
                  bg="#0e7c5b", fg="white", command=self.add_alarm).grid(row=2, column=2, sticky="e", pady=4)
        tk.Button(form, text="👁 প্রিভিউ দেখুন", command=self.preview_new).grid(row=2, column=3, sticky="e", pady=4)

        list_frame = ttk.LabelFrame(self.root, text=" আপনার অ্যালার্মগুলো ", padding=8)
        list_frame.pack(fill="x", padx=10, pady=4)

        cols = ("text", "interval", "next", "status")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings", height=7)
        self.tree.heading("text", text="লেখা")
        self.tree.heading("interval", text="সময়")
        self.tree.heading("next", text="পরের বার")
        self.tree.heading("status", text="অবস্থা")
        self.tree.column("text", width=200)
        self.tree.column("interval", width=80, anchor="center")
        self.tree.column("next", width=110, anchor="center")
        self.tree.column("status", width=80, anchor="center")
        self.tree.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        btns = tk.Frame(self.root)
        btns.pack(fill="x", padx=10, pady=8)
        tk.Button(btns, text="⏸ চালু / বন্ধ", command=self.toggle_selected).pack(side="left", padx=3)
        tk.Button(btns, text="👁 এখনই দেখান", command=self.show_selected_now).pack(side="left", padx=3)
        tk.Button(btns, text="🗑 মুছুন", command=self.delete_selected).pack(side="left", padx=3)
        tk.Button(btns, text="⏹ সব বন্ধ", bg="#c0392b", fg="white",
                  command=self.stop_all).pack(side="right", padx=3)
        tk.Button(btns, text="▶ সব চালু", bg="#0e7c5b", fg="white",
                  command=self.start_all).pack(side="right", padx=3)

        # ট্রে + স্টার্টআপ
        tray_frame = tk.Frame(self.root)
        tray_frame.pack(fill="x", padx=10, pady=2)
        tk.Button(tray_frame, text="🔽 ট্রে-তে লুকান", command=self.hide_to_tray).pack(side="left", padx=3)
        tk.Button(tray_frame, text="❌ পুরো বন্ধ করুন", command=self.quit_app).pack(side="left", padx=3)
        if HAS_WINREG:
            self.startup_var = tk.BooleanVar(value=is_startup_enabled())
            tk.Checkbutton(
                tray_frame, text="Windows চালু হলে অটো চালু হবে",
                variable=self.startup_var, command=self.toggle_startup,
            ).pack(side="right", padx=3)

        self.status_label = tk.Label(self.root, text="", font=("Noto Sans Bengali", 10), fg="#0e7c5b")
        self.status_label.pack(pady=2)

        # ইতিহাস
        hist_frame = ttk.LabelFrame(self.root, text=" ইতিহাস — কখন কোন অ্যালার্ম বেজেছে ", padding=8)
        hist_frame.pack(fill="both", expand=True, padx=10, pady=4)
        self.history_list = tk.Listbox(hist_frame, height=6, font=("Noto Sans Bengali", 10))
        self.history_list.pack(fill="both", expand=True, side="left")
        hsb = ttk.Scrollbar(hist_frame, orient="vertical", command=self.history_list.yview)
        hsb.pack(side="right", fill="y")
        self.history_list.configure(yscrollcommand=hsb.set)
        tk.Button(self.root, text="🗑 ইতিহাস মুছুন", command=self.clear_history).pack(pady=2)

        tk.Label(self.root, text="টিপস: উইন্ডো বন্ধ করলে অ্যাপ ট্রে আইকনে লুকিয়ে যাবে, অ্যালার্ম চলতেই থাকবে।\nওভারলে এলে মাউস একটু নাড়ালেই বা ক্লিক করলেই চলে যাবে।",
                 font=("Noto Sans Bengali", 9), fg="#888").pack(pady=4)

    def toggle_startup(self):
        ok = set_startup(self.startup_var.get())
        if not ok:
            messagebox.showwarning("হয়নি", "স্টার্টআপ সেটিং বদলানো যায়নি।")
            self.startup_var.set(is_startup_enabled())

    def pick_color(self):
        c = colorchooser.askcolor(title="ওভারলের রং বেছে নিন", initialcolor=self.selected_color)
        if c and c[1]:
            self.selected_color = c[1]
            self.color_btn.configure(bg=self.selected_color,
                                     fg=contrast_text_color(self.selected_color))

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

    def preview_new(self):
        text = self.text_entry.get().strip() or "প্রিভিউ"
        self.show_overlay(text, self.selected_color)

    def refresh_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for a in self.alarms:
            nxt = datetime.fromtimestamp(a["next_time"]).strftime("%H:%M") if a.get("enabled") else "—"
            self.tree.insert("", "end", values=(
                a["text"], f"{a['minutes']} মিনিট", nxt,
                "✅ চালু" if a["enabled"] else "⏸ বন্ধ",
            ))

    def refresh_history(self):
        if not hasattr(self, "history_list"):
            return
        self.history_list.delete(0, tk.END)
        for h in reversed(self.history[-50:]):
            self.history_list.insert(
                tk.END, f"{h.get('time', '')} — {h.get('text', '')} ({h.get('minutes', '')} মিনিট)"
            )

    def clear_history(self):
        if messagebox.askyesno("ইতিহাস মুছুন", "সব ইতিহাস মুছে ফেলবেন?"):
            self.history = []
            self.save_history()
            self.refresh_history()

    def selected_index(self):
        sel = self.tree.selection()
        if not sel:
            return None
        return self.tree.index(sel[0])

    def toggle_selected(self):
        i = self.selected_index()
        if i is None:
            return
        a = self.alarms[i]
        a["enabled"] = not a["enabled"]
        if a["enabled"]:
            a["next_time"] = time.time() + a["minutes"] * 60
        self.save_alarms()
        self.refresh_list()

    def delete_selected(self):
        i = self.selected_index()
        if i is None:
            return
        del self.alarms[i]
        self.save_alarms()
        self.refresh_list()

    def show_selected_now(self):
        i = self.selected_index()
        if i is None:
            return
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
        if upcoming:
            nxt = min(upcoming, key=lambda a: a["next_time"])
            mins = max(0, int((nxt["next_time"] - now) // 60))
            secs = max(0, int((nxt["next_time"] - now) % 60))
            self.status_label.config(
                text=f"পরের অ্যালার্ম: “{nxt['text']}” — {mins} মিনিট {secs} সেকেন্ড পর")
        else:
            self.status_label.config(text="সব অ্যালার্ম বন্ধ আছে।")
        self.root.after(1000, self.tick)


def main():
    root = tk.Tk()
    app = LightAlarmApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
