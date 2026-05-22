import tkinter as tk
from tkinter import messagebox
import threading
import time

try:
    import winsound
    HAS_SOUND = True
except ImportError:
    HAS_SOUND = False


# ── Theme ─────────────────────────────────────────────────────────────────────

C = {
    "bg":          "#1e1e2e",
    "surface":     "#313244",
    "overlay":     "#45475a",
    "text":        "#cdd6f4",
    "subtext":     "#a6adc8",
    "pomodoro":    "#f38ba8",
    "short_break": "#a6e3a1",
    "long_break":  "#89b4fa",
}

MODE_LABEL = {
    "pomodoro":    "专注",
    "short_break": "短休息",
    "long_break":  "长休息",
}

MODE_CENTER = {
    "pomodoro":    "专注时间",
    "short_break": "短暂休息",
    "long_break":  "长时休息",
}

DEFAULT = {
    "pomodoro":            25,
    "short_break":          5,
    "long_break":          15,
    "long_break_interval":  4,
    "auto_start":       False,
}


# ── App ───────────────────────────────────────────────────────────────────────

class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.geometry("380x570")
        self.root.resizable(False, False)
        self.root.configure(bg=C["bg"])
        self._center_window(380, 570)

        self.cfg = dict(DEFAULT)
        self.mode = "pomodoro"
        self.time_left = self.cfg["pomodoro"] * 60
        self.total_time = self.time_left
        self.running = False
        self.sessions = 0
        self._stop = threading.Event()

        self._build()
        self._refresh()
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

    # ── Layout ────────────────────────────────────────────────────────────────

    def _build(self):
        # Header
        hdr = tk.Frame(self.root, bg=C["bg"])
        hdr.pack(fill=tk.X, padx=24, pady=(20, 0))

        tk.Label(hdr, text="🍅 番茄钟",
                 font=("微软雅黑", 18, "bold"),
                 bg=C["bg"], fg=C["text"]).pack(side=tk.LEFT)

        tk.Button(hdr, text="⚙", font=("Segoe UI", 14),
                  bg=C["bg"], fg=C["subtext"], bd=0, cursor="hand2",
                  activebackground=C["bg"], activeforeground=C["text"],
                  command=self._open_settings).pack(side=tk.RIGHT)

        # Mode tabs
        tab_bg = tk.Frame(self.root, bg=C["surface"], height=42)
        tab_bg.pack(fill=tk.X, padx=24, pady=18)
        tab_bg.pack_propagate(False)

        self._mode_btns = {}
        for mode, label in MODE_LABEL.items():
            btn = tk.Button(tab_bg, text=label,
                            font=("微软雅黑", 10),
                            bg=C["surface"], fg=C["subtext"],
                            bd=0, pady=0, cursor="hand2",
                            activebackground=C["surface"],
                            command=lambda m=mode: self._switch(m))
            btn.pack(side=tk.LEFT, expand=True, fill=tk.BOTH)
            self._mode_btns[mode] = btn

        # Canvas
        self.cv = tk.Canvas(self.root, width=280, height=280,
                            bg=C["bg"], highlightthickness=0)
        self.cv.pack()

        # Buttons
        ctrl = tk.Frame(self.root, bg=C["bg"])
        ctrl.pack(pady=18)

        self.start_btn = tk.Button(ctrl, text="开始",
                                   font=("微软雅黑", 14, "bold"),
                                   bg=C["pomodoro"], fg="#1e1e2e",
                                   bd=0, padx=44, pady=12, cursor="hand2",
                                   activeforeground="#1e1e2e",
                                   command=self._toggle)
        self.start_btn.pack(side=tk.LEFT, padx=8)

        tk.Button(ctrl, text="重置",
                  font=("微软雅黑", 14),
                  bg=C["overlay"], fg=C["text"],
                  bd=0, padx=22, pady=12, cursor="hand2",
                  activebackground=C["surface"],
                  activeforeground=C["text"],
                  command=self._reset).pack(side=tk.LEFT, padx=8)

        # Session counter
        sess = tk.Frame(self.root, bg=C["bg"])
        sess.pack()

        tk.Label(sess, text="今日番茄", font=("微软雅黑", 9),
                 bg=C["bg"], fg=C["subtext"]).pack()

        self._sess_var = tk.StringVar()
        tk.Label(sess, textvariable=self._sess_var,
                 font=("Segoe UI Emoji", 17),
                 bg=C["bg"], fg=C["text"]).pack()

    # ── Drawing ───────────────────────────────────────────────────────────────

    def _accent(self):
        return C[self.mode]

    def _draw(self):
        cv = self.cv
        cv.delete("all")
        cx = cy = 140
        R = 108

        # Background track
        cv.create_oval(cx-R, cy-R, cx+R, cy+R,
                       outline=C["surface"], width=14, fill="")

        # Progress arc (clockwise from top)
        ratio = self.time_left / max(self.total_time, 1)
        extent = ratio * 359.999
        color = self._accent()
        cv.create_arc(cx-R, cy-R, cx+R, cy+R,
                      start=90, extent=extent,
                      outline=color, width=14, style=tk.ARC)

        # Dot at the tip of the arc
        angle_rad = (90 - extent) * 3.14159 / 180
        import math
        dot_x = cx + R * math.cos(angle_rad)
        dot_y = cy - R * math.sin(angle_rad)
        dr = 7
        cv.create_oval(dot_x-dr, dot_y-dr, dot_x+dr, dot_y+dr,
                       fill=color, outline="")

        # Time
        m, s = divmod(self.time_left, 60)
        cv.create_text(cx, cy - 18,
                       text=f"{m:02d}:{s:02d}",
                       font=("微软雅黑", 46, "bold"),
                       fill=C["text"])

        # Subtitle
        cv.create_text(cx, cy + 32,
                       text=MODE_CENTER[self.mode],
                       font=("微软雅黑", 11),
                       fill=C["subtext"])

    def _refresh(self):
        self._draw()

        # Update tab buttons
        for mode, btn in self._mode_btns.items():
            if mode == self.mode:
                btn.configure(bg=self._accent(), fg="#1e1e2e",
                              font=("微软雅黑", 10, "bold"))
            else:
                btn.configure(bg=C["surface"], fg=C["subtext"],
                              font=("微软雅黑", 10))

        # Session dots
        n = self.sessions
        interval = self.cfg["long_break_interval"]
        if n == 0:
            self._sess_var.set("  ".join(["○"] * interval))
        else:
            pos = n % interval
            filled = interval if pos == 0 else pos
            dots = "🍅" * filled + "○" * (interval - filled)
            cycles = (n - 1) // interval
            prefix = f"×{cycles + 1}  " if cycles > 0 else ""
            self._sess_var.set(prefix + dots)

    # ── Timer ─────────────────────────────────────────────────────────────────

    def _toggle(self):
        if self.running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self.running = True
        self._stop.clear()
        self.start_btn.configure(text="暂停")
        t = threading.Thread(target=self._tick, daemon=True)
        t.start()

    def _pause(self):
        self.running = False
        self._stop.set()
        self.start_btn.configure(text="继续")

    def _reset(self):
        self.running = False
        self._stop.set()
        self.time_left = self.cfg[self.mode] * 60
        self.total_time = self.time_left
        self.start_btn.configure(text="开始")
        self._refresh()

    def _switch(self, mode):
        self.running = False
        self._stop.set()
        self.mode = mode
        self.time_left = self.cfg[mode] * 60
        self.total_time = self.time_left
        self.start_btn.configure(text="开始", bg=C[mode])
        self._refresh()

    def _tick(self):
        while not self._stop.is_set() and self.time_left > 0:
            self._stop.wait(1)
            if not self._stop.is_set():
                self.time_left -= 1
                self.root.after(0, self._refresh)
        if self.time_left == 0 and not self._stop.is_set():
            self.root.after(0, self._complete)

    def _complete(self):
        self.running = False
        self._beep()

        if self.mode == "pomodoro":
            self.sessions += 1
            self._refresh()
            interval = self.cfg["long_break_interval"]
            next_mode = "long_break" if self.sessions % interval == 0 else "short_break"
            next_label = "长休息" if next_mode == "long_break" else "短休息"
            msg = f"第 {self.sessions} 个番茄完成！\n\n要开始{next_label}吗？"
            if messagebox.askyesno("🍅 番茄完成", msg, parent=self.root):
                self._switch(next_mode)
                if self.cfg["auto_start"]:
                    self._start()
            else:
                self.start_btn.configure(text="开始")
        else:
            label = "短休息" if self.mode == "short_break" else "长休息"
            msg = f"{label}结束了！\n\n准备好开始新的番茄了吗？"
            if messagebox.askyesno("休息结束", msg, parent=self.root):
                self._switch("pomodoro")
                if self.cfg["auto_start"]:
                    self._start()
            else:
                self.start_btn.configure(text="开始")

    def _beep(self):
        if HAS_SOUND:
            try:
                for freq in (660, 880, 1100):
                    winsound.Beep(freq, 200)
            except Exception:
                pass

    # ── Settings dialog ───────────────────────────────────────────────────────

    def _open_settings(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("设置")
        dlg.geometry("300x340")
        dlg.resizable(False, False)
        dlg.configure(bg=C["bg"])
        dlg.grab_set()

        px, py = self.root.winfo_x(), self.root.winfo_y()
        dlg.geometry(f"300x340+{px+40}+{py+80}")

        tk.Label(dlg, text="设置", font=("微软雅黑", 14, "bold"),
                 bg=C["bg"], fg=C["text"]).pack(pady=(18, 14))

        fields = [
            ("专注时长（分钟）",     "pomodoro"),
            ("短休息时长（分钟）",   "short_break"),
            ("长休息时长（分钟）",   "long_break"),
            ("长休息间隔（番茄数）", "long_break_interval"),
        ]
        vars_ = {}

        for label, key in fields:
            row = tk.Frame(dlg, bg=C["bg"])
            row.pack(fill=tk.X, padx=28, pady=5)
            tk.Label(row, text=label, font=("微软雅黑", 10),
                     bg=C["bg"], fg=C["subtext"], anchor="w").pack(side=tk.LEFT)
            v = tk.StringVar(value=str(self.cfg[key]))
            vars_[key] = v
            tk.Entry(row, textvariable=v, width=5,
                     font=("微软雅黑", 10),
                     bg=C["surface"], fg=C["text"],
                     insertbackground=C["text"],
                     relief="flat", justify="center").pack(side=tk.RIGHT)

        # Auto-start toggle
        row = tk.Frame(dlg, bg=C["bg"])
        row.pack(fill=tk.X, padx=28, pady=5)
        tk.Label(row, text="完成后自动开始", font=("微软雅黑", 10),
                 bg=C["bg"], fg=C["subtext"], anchor="w").pack(side=tk.LEFT)
        auto_var = tk.BooleanVar(value=self.cfg["auto_start"])
        tk.Checkbutton(row, variable=auto_var,
                       bg=C["bg"], activebackground=C["bg"],
                       selectcolor=C["surface"]).pack(side=tk.RIGHT)

        def save():
            try:
                for key, v in vars_.items():
                    val = int(v.get())
                    if val <= 0:
                        raise ValueError
                    self.cfg[key] = val
                self.cfg["auto_start"] = auto_var.get()
                self._reset()
                dlg.destroy()
            except ValueError:
                messagebox.showerror("输入错误", "请输入正整数。", parent=dlg)

        tk.Button(dlg, text="保存",
                  font=("微软雅黑", 11, "bold"),
                  bg=self._accent(), fg="#1e1e2e",
                  bd=0, padx=36, pady=10, cursor="hand2",
                  command=save).pack(pady=18)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _center_window(self, w, h):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    def _quit(self):
        self.running = False
        self._stop.set()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    PomodoroApp().run()
