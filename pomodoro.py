#!/usr/bin/env python3
"""
番茄钟 (Pomodoro Timer) - 桌面版
一个简洁美观的番茄工作法计时器

工作 25 分钟 → 短休息 5 分钟 → 工作 25 分钟 → 短休息 5 分钟
→ 工作 25 分钟 → 短休息 5 分钟 → 工作 25 分钟 → 长休息 15 分钟
"""

import tkinter as tk
from tkinter import messagebox
import os
import sys
import json
from datetime import datetime


class PomodoroTimer:
    """番茄钟核心计时器"""

    # 预设时长（秒）
    WORK_TIME = 25 * 60       # 25 分钟
    SHORT_BREAK = 5 * 60      # 5 分钟
    LONG_BREAK = 15 * 60      # 15 分钟

    # 颜色主题
    COLORS = {
        "work":        {"bg": "#1a1a2e", "accent": "#e94560", "text": "#ffffff", "progress": "#e94560"},
        "short_break": {"bg": "#1a2e1a", "accent": "#4caf50", "text": "#ffffff", "progress": "#4caf50"},
        "long_break":  {"bg": "#1a2e2e", "accent": "#2196f3", "text": "#ffffff", "progress": "#2196f3"},
    }

    def __init__(self, root):
        self.root = root
        self.root.title("🍅 番茄钟")
        self.root.geometry("420x580")
        self.root.resizable(False, False)
        self.root.configure(bg="#1a1a2e")

        # 设置图标
        self.set_window_icon()

        # 状态变量
        self.mode = "work"           # work / short_break / long_break
        self.remaining = self.WORK_TIME
        self.running = False
        self.completed_pomodoros = 0
        self._after_id = None       # root.after 的 ID，用于取消定时

        # 历史记录
        self.history_file = self.get_data_path("pomodoro_history.json")
        self.load_history()

        # 构建界面
        self.build_ui()

        # 绑定关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    # ── UI 构建 ──────────────────────────────────────

    def build_ui(self):
        """构建所有界面元素"""
        # 主容器
        self.main_frame = tk.Frame(self.root, bg="#1a1a2e")
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=30, pady=25)

        # ── 标题 ──
        self.title_label = tk.Label(
            self.main_frame,
            text="🍅 番茄钟",
            font=("Segoe UI", 26, "bold"),
            fg="#ffffff",
            bg="#1a1a2e",
        )
        self.title_label.pack(pady=(0, 5))

        # ── 模式选择标签 ──
        self.mode_frame = tk.Frame(self.main_frame, bg="#1a1a2e")
        self.mode_frame.pack(pady=(0, 10))

        self.mode_labels = {}
        modes = [("work", "🍅 工作"), ("short_break", "☕ 短休"), ("long_break", "🌴 长休")]
        for key, text in modes:
            lbl = tk.Label(
                self.mode_frame,
                text=text,
                font=("Segoe UI", 11),
                fg="#888888",
                bg="#1a1a2e",
                cursor="hand2",
            )
            lbl.pack(side=tk.LEFT, padx=8)
            lbl.bind("<Button-1>", lambda e, k=key: self.switch_mode(k))
            self.mode_labels[key] = lbl

        # ── 圆形进度条画布 ──
        self.canvas_size = 250
        self.canvas = tk.Canvas(
            self.main_frame,
            width=self.canvas_size,
            height=self.canvas_size,
            bg="#1a1a2e",
            highlightthickness=0,
        )
        self.canvas.pack(pady=(10, 5))
        self.draw_timer_face()

        # ── 时间显示 ──
        self.time_var = tk.StringVar(value=self.format_time(self.remaining))
        self.time_label = tk.Label(
            self.main_frame,
            textvariable=self.time_var,
            font=("Segoe UI", 52, "bold"),
            fg="#ffffff",
            bg="#1a1a2e",
        )
        self.time_label.pack(pady=(5, 5))

        # ── 已完成的番茄数 ──
        self.session_label = tk.Label(
            self.main_frame,
            text=f"已完成: {self.completed_pomodoros} 个番茄",
            font=("Segoe UI", 10),
            fg="#888888",
            bg="#1a1a2e",
        )
        self.session_label.pack(pady=(0, 15))

        # ── 按钮区 ──
        self.btn_frame = tk.Frame(self.main_frame, bg="#1a1a2e")
        self.btn_frame.pack(pady=(0, 10))

        self.start_btn = tk.Button(
            self.btn_frame,
            text="▶  开始",
            font=("Segoe UI", 12, "bold"),
            bg="#e94560",
            fg="#ffffff",
            activebackground="#d63850",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            cursor="hand2",
            width=10,
            height=2,
            command=self.toggle_timer,
        )
        self.start_btn.pack(side=tk.LEFT, padx=5)

        self.reset_btn = tk.Button(
            self.btn_frame,
            text="↺  重置",
            font=("Segoe UI", 12, "bold"),
            bg="#333355",
            fg="#ffffff",
            activebackground="#444466",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            cursor="hand2",
            width=10,
            height=2,
            command=self.reset_timer,
        )
        self.reset_btn.pack(side=tk.LEFT, padx=5)

        # ── 底部统计面板 ──
        self.stats_frame = tk.Frame(self.main_frame, bg="#16213e", highlightthickness=0)
        self.stats_frame.pack(fill=tk.X, pady=(10, 0), ipady=10)

        self.stats_label = tk.Label(
            self.stats_frame,
            text=self.get_today_stats_text(),
            font=("Segoe UI", 9),
            fg="#aaaaaa",
            bg="#16213e",
            justify=tk.CENTER,
        )
        self.stats_label.pack()

        # 初始化颜色
        self.apply_colors()

    def draw_timer_face(self):
        """绘制计时器圆形进度条"""
        self.canvas.delete("all")
        cx = self.canvas_size // 2
        cy = self.canvas_size // 2
        r = 100

        # 背景圆环
        self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90, extent=360,
            width=8,
            outline="#2a2a4a",
            style=tk.ARC,
        )
        # 前景进度圆环
        self.progress_arc = self.canvas.create_arc(
            cx - r, cy - r, cx + r, cy + r,
            start=90, extent=359.999,
            width=8,
            outline="#e94560",
            style=tk.ARC,
        )

    def update_progress(self):
        """更新圆形进度条"""
        total = self.get_total_time()
        fraction = self.remaining / total if total > 0 else 0
        extent = 359.999 * fraction
        self.canvas.itemconfig(self.progress_arc, extent=extent)

    # ── 计时逻辑 ──────────────────────────────────────

    def get_total_time(self):
        """获取当前模式的总时长"""
        if self.mode == "work":
            return self.WORK_TIME
        elif self.mode == "short_break":
            return self.SHORT_BREAK
        else:
            return self.LONG_BREAK

    def switch_mode(self, mode):
        """手动切换模式"""
        if self.running:
            if not messagebox.askyesno("切换模式", "计时器正在运行，确定要切换吗？"):
                return
            self.stop_timer()

        self.mode = mode
        self.remaining = self.get_total_time()
        self.apply_colors()
        self.update_display()

    def toggle_timer(self):
        """开始 / 暂停"""
        if self.running:
            self.stop_timer()
        else:
            self.start_timer()

    def start_timer(self):
        """开始计时"""
        self.running = True
        self.start_btn.config(text="⏸  暂停", bg="#ff6b6b")
        self._tick()

    def stop_timer(self):
        """暂停计时"""
        self.running = False
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        c = self.COLORS[self.mode]
        self.start_btn.config(text="▶  继续", bg=c["accent"])

    def _tick(self):
        """每次 tick（100ms），在主线程中运行"""
        if not self.running:
            return

        self.remaining -= 0.1
        if self.remaining <= 0:
            self.remaining = 0
            self.running = False
            self.update_display()
            self.on_timer_complete()
            return

        self.update_display()
        # 每 100ms tick 一次
        self._after_id = self.root.after(100, self._tick)

    def reset_timer(self):
        """重置计时器"""
        self.stop_timer()
        self.remaining = self.get_total_time()
        c = self.COLORS[self.mode]
        self.start_btn.config(text="▶  开始", bg=c["accent"])
        self.update_display()

    def on_timer_complete(self):
        """计时完成后的处理"""
        if self.mode == "work":
            self.completed_pomodoros += 1
            self.session_label.config(text=f"已完成: {self.completed_pomodoros} 个番茄")
            self.record_completion()

            # 每 4 个番茄 → 长休息，否则短休息
            if self.completed_pomodoros % 4 == 0:
                self.mode = "long_break"
            else:
                self.mode = "short_break"
        else:
            self.mode = "work"

        self.remaining = self.get_total_time()
        self.apply_colors()
        self.update_display()
        self.start_btn.config(text="▶  开始", bg=self.COLORS[self.mode]["accent"])

        # 通知 + 弹窗
        self.send_notification()
        self.root.after(300, self.show_completion_popup)

    def show_completion_popup(self):
        """完成弹窗"""
        messages = {
            "work":        ("🍅 番茄完成！", "干得好！休息一下吧。"),
            "short_break": ("☕ 休息结束",    "准备开始下一个番茄！"),
            "long_break":  ("🌴 长休息结束",  "精力充沛，继续加油！"),
        }
        title, msg = messages.get(self.mode, ("时间到！", ""))
        messagebox.showinfo(title, msg)

    # ── 显示更新 ──────────────────────────────────────

    def update_display(self):
        """更新所有显示元素"""
        self.time_var.set(self.format_time(self.remaining))
        self.update_progress()
        self.stats_label.config(text=self.get_today_stats_text())

    def apply_colors(self):
        """应用当前模式的颜色主题"""
        c = self.COLORS[self.mode]

        # 所有背景色
        for widget in [self.main_frame, self.canvas, self.title_label,
                       self.mode_frame, self.time_label, self.session_label,
                       self.btn_frame, self.root]:
            widget.configure(bg=c["bg"])

        # 模式标签：当前高亮
        for key, lbl in self.mode_labels.items():
            if key == self.mode:
                lbl.configure(fg=c["accent"], font=("Segoe UI", 11, "bold"))
            else:
                lbl.configure(fg="#666666", font=("Segoe UI", 11))

        # 进度条颜色
        self.canvas.itemconfig(self.progress_arc, outline=c["progress"])

        # 开始按钮颜色
        if not self.running:
            self.start_btn.configure(bg=c["accent"])

    @staticmethod
    def format_time(seconds):
        """格式化秒数为 MM:SS"""
        total_seconds = max(0, int(seconds))
        minutes, secs = divmod(total_seconds, 60)
        return f"{minutes:02d}:{secs:02d}"

    # ── 通知 ──────────────────────────────────────────

    def send_notification(self):
        """发送系统通知"""
        messages = {
            "work":        ("🍅 番茄时间到！", "25分钟到了，休息一下吧！"),
            "short_break": ("☕ 休息结束",      "5分钟休息结束，继续工作！"),
            "long_break":  ("🌴 长休息结束",    "15分钟休息结束，开始新的一轮！"),
        }
        title, msg = messages.get(self.mode, ("时间到！", ""))

        # Windows Toast 通知
        if sys.platform == "win32":
            try:
                from win10toast import ToastNotifier
                toaster = ToastNotifier()
                toaster.show_toast(title, msg, duration=5, threaded=True)
            except Exception:
                pass

        # macOS 通知
        if sys.platform == "darwin":
            os.system(f"""
                osascript -e 'display notification "{msg}" with title "{title}"'
            """)

        # Linux 通知
        if sys.platform.startswith("linux"):
            try:
                os.system(f'notify-send "{title}" "{msg}"')
            except Exception:
                pass

        # 窗口短暂置顶
        self.flash_window()

    def flash_window(self):
        """窗口闪烁引起注意"""
        try:
            self.root.attributes("-topmost", True)
            self.root.after(2000, lambda: self.root.attributes("-topmost", False))
        except Exception:
            pass

    # ── 历史记录 ──────────────────────────────────────

    @staticmethod
    def get_data_path(filename):
        """获取数据存储路径"""
        if sys.platform == "win32":
            base = os.environ.get("APPDATA", os.path.expanduser("~"))
        elif sys.platform == "darwin":
            base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
        else:
            base = os.environ.get("XDG_DATA_HOME",
                                  os.path.join(os.path.expanduser("~"), ".local", "share"))
        folder = os.path.join(base, "pomodoro-timer")
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, filename)

    def load_history(self):
        """加载历史记录"""
        try:
            with open(self.history_file, "r", encoding="utf-8") as f:
                self.history = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            self.history = {"daily": {}}

    def save_history(self):
        """保存历史记录"""
        try:
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def record_completion(self):
        """记录一个完成的番茄"""
        today = datetime.now().strftime("%Y-%m-%d")
        self.history["daily"][today] = self.history["daily"].get(today, 0) + 1
        self.save_history()

    def get_today_stats_text(self):
        """获取今日/本周/总计统计"""
        today = datetime.now().strftime("%Y-%m-%d")
        today_count = self.history["daily"].get(today, 0)

        # 本周（含今天）
        week_total = 0
        now = datetime.now()
        for i in range(7):
            d = datetime.fromtimestamp(now.timestamp() - i * 86400).strftime("%Y-%m-%d")
            week_total += self.history["daily"].get(d, 0)

        grand_total = sum(self.history["daily"].values())
        return (f"📊 今日: {today_count} 个番茄  |  "
                f"本周: {week_total} 个番茄  |  "
                f"🍅 总计: {grand_total} 个")

    # ── 窗口管理 ──────────────────────────────────────

    def set_window_icon(self):
        """设置窗口图标（程序化生成）"""
        try:
            icon = tk.PhotoImage(width=32, height=32)
            for x in range(32):
                for y in range(32):
                    dx = x - 16
                    dy = y - 16
                    dist = (dx**2 + dy**2) ** 0.5
                    if dist < 14:
                        icon.put("#e94560", (x, y))
                    elif dist < 16:
                        icon.put("#1a1a2e", (x, y))
            self.root.iconphoto(True, icon)
        except Exception:
            pass

    def on_closing(self):
        """关闭窗口确认"""
        if self.running:
            if messagebox.askyesno("确认退出", "计时器正在运行，确定要退出吗？"):
                self.stop_timer()
                self.root.destroy()
        else:
            self.root.destroy()


# ── 入口 ──────────────────────────────────────────────

def main():
    root = tk.Tk()

    # 居中显示
    root.update_idletasks()
    w, h = 420, 580
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    x = (sw - w) // 2
    y = (sh - h) // 2
    root.geometry(f"{w}x{h}+{x}+{y}")

    PomodoroTimer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
