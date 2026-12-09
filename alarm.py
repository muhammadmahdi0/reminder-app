#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
হালকা অ্যালার্ম — Light Alarm
খুবই লাইটওয়েট, শুধু Python stdlib দিয়ে বানানো। কোনো pip install লাগে না।
- একাধিক অ্যালার্ম: প্রতিটার নিজের লেখা, সময় (মিনিটে), রং
- নির্দিষ্ট সময় পরপর স্ক্রিনের উপর ৫০% ট্রান্সপারেন্ট রঙের ওভারলে
- তার উপর বড় করে লেখা + মৃদু বিপ সাউন্ড
- যেকোনো মাউস মুভমেন্ট / ক্লিক / কি চাপলেই চলে যাবে
- অ্যাপের ভিতর থেকে বন্ধ না করা পর্যন্ত চলতেই থাকবে

চালানো:  python alarm.py
Windows-এ exe বানাতে:  build_exe.bat চালান (PyInstaller লাগবে, একবারই)
"""

import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from datetime import datetime, timedelta

import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

# Windows-এ winsound আছে, অন্য OS-এ নেই
try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False

APP_NAME = "হালকা অ্যালার্ম"
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alarms.json")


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
            # শুরু/শেষে fade in/out — কানে খট করে লাগবে না
            t = i / rate
            envelope = min(1.0, i / (rate * 0.02), (n - i) / (rate * 0.02))
            sample = int(32767 * volume * envelope * math.sin(2 * math.pi * freq * t))
            frames += struct.pack("<h", sample)
        wf.writeframes(frames)


def play_soft_beep():
    """ব্লক না করে আলাদা thread-এ ২ বার মৃদু বিপ দেয়।"""
    def _play():
        # Windows — সবচেয়ে নির্ভরযোগ্য
        if HAS_WINSOUND:
            try:
                for _ in range(2):
                    winsound.Beep(880, 180)
                    time.sleep(0.12)
                return
            except Exception:
                pass
        # macOS / Linux — wav বানিয়ে সিস্টেম প্লেয়ার দিয়ে বাজানো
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
        # শেষ উপায়: সিস্টেম বেল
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
            # Windows: দুইটা উইন্ডো — নিচে ৫০% ট্রান্সপারেন্ট রং,
            # উপরে স্বচ্ছ উইন্ডোতে পুরো অস্বচ্ছ (opaque) বড় লেখা।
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
            # macOS / Linux: একটাই উইন্ডো, ব্যাকগ্রাউন্ড ৫০% ট্রান্সপারেন্ট।
            # tkinter-এ লেখাও একই alpha পায়, তাই 0.65 রাখা — লেখা পড়া যায়।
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
            # লেবেলের উপরেও যাতে কাজ করে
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
# মূল অ্যাপ
# ---------------------------------------------------------------------------
class LightAlarmApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME + " — Light Alarm")
        self.root.geometry("560x640")
        self.root.minsize(520, 560)

        self.alarms = []          # {text, minutes, color, enabled, next_time}
        self.current_overlay = None
        self.overlay_queue = []
        self.selected_color = "#0e7c5b"

        self.load_alarms()
        self.build_ui()
        self.refresh_list()
        self.tick()  # প্রতি সেকেন্ডে চেক

    # --- ডেটা ---
    def load_alarms(self):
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
        # প্রথমবার — একটা উদাহরণ অ্যালার্ম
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

    # --- UI ---
    def build_ui(self):
        pad = {"padx": 10, "pady": 5}

        tk.Label(self.root, text="🔔 " + APP_NAME, font=("Noto Sans Bengali", 18, "bold")).pack(**pad)
        tk.Label(self.root, text="নির্দিষ্ট সময় পরপর স্ক্রিনে লেখা ভেসে উঠবে • মৃদু বিপ • মাউস নাড়ালেই চলে যাবে",
                 font=("Noto Sans Bengali", 10), fg="#666").pack()

        # নতুন অ্যালার্ম যোগ করা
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

        # তালিকা
        list_frame = ttk.LabelFrame(self.root, text=" আপনার অ্যালার্মগুলো ", padding=8)
        list_frame.pack(fill="both", expand=True, padx=10, pady=4)

        cols = ("text", "interval", "next", "status")
        self.tree = ttk.Treeview(list_frame, columns=cols, show="headings", height=9)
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

        # নিচের বোতাম
        btns = tk.Frame(self.root)
        btns.pack(fill="x", padx=10, pady=8)
        tk.Button(btns, text="⏸ চালু / বন্ধ", command=self.toggle_selected).pack(side="left", padx=3)
        tk.Button(btns, text="👁 এখনই দেখান", command=self.show_selected_now).pack(side="left", padx=3)
        tk.Button(btns, text="🗑 মুছুন", command=self.delete_selected).pack(side="left", padx=3)
        tk.Button(btns, text="⏹ সব বন্ধ", bg="#c0392b", fg="white",
                  command=self.stop_all).pack(side="right", padx=3)
        tk.Button(btns, text="▶ সব চালু", bg="#0e7c5b", fg="white",
                  command=self.start_all).pack(side="right", padx=3)

        self.status_label = tk.Label(self.root, text="", font=("Noto Sans Bengali", 10), fg="#0e7c5b")
        self.status_label.pack(pady=2)
        tk.Label(self.root, text="টিপস: ওভারলে এলে মাউস একটু নাড়ালেই বা ক্লিক করলেই চলে যাবে।\nঅ্যালার্ম বন্ধ না করা পর্যন্ত নির্দিষ্ট সময় পরপর আবার আসবে।",
                 font=("Noto Sans Bengali", 9), fg="#888").pack(pady=4)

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

    # --- তালিকা ---
    def refresh_list(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for a in self.alarms:
            nxt = datetime.fromtimestamp(a["next_time"]).strftime("%H:%M") if a.get("enabled") else "—"
            self.tree.insert("", "end", values=(
                a["text"], f"{a['minutes']} মিনিট", nxt,
                "✅ চালু" if a["enabled"] else "⏸ বন্ধ",
            ))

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

    # --- ওভারলে দেখানো ---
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

    # --- টাইমার: প্রতি সেকেন্ডে চেক ---
    def tick(self):
        now = time.time()
        changed = False
        for a in self.alarms:
            if a.get("enabled") and now >= a.get("next_time", now + 60):
                self.show_overlay(a["text"], a["color"])
                a["next_time"] = now + a["minutes"] * 60
                changed = True
        if changed:
            self.refresh_list()

        # স্ট্যাটাস: পরের অ্যালার্ম কখন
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
    # Bengali font না থাকলে সিস্টেম ফন্টেই চলবে
    app = LightAlarmApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
