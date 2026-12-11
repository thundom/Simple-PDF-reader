"""A one-time welcome that shows what the app can do; Help > Welcome tour reopens it."""
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

from i18n import tr
from ui import icon

WELCOME_DELAY = 900
CARDS = (('open', '阅读与查找', '连续滚动、书签、全文查找，自动记住每本书读到哪一页。'),
         ('edit', '编辑与签名', '修改文字、添加批注和高亮、填写表单、手写签名。'),
         ('merge', '合并与整理', '合并多个 PDF，拆分、提取、旋转、重排页面，转换与 OCR。'),
         ('settings', '主题换肤', '九种主题，也可以自定义颜色，在视图菜单的主题中切换。'),
         ('upload', 'Google Drive 云书库', '可选。登录后在多台电脑间同步书籍和阅读进度；只能访问它自己的专用文件夹。'))


class WelcomeFeatures:
    welcome_window = None

    def should_welcome(self, frozen=None):
        # Installed copies only: a source checkout belongs to a developer who needs no tour.
        return bool(getattr(sys, 'frozen', False) if frozen is None else frozen) and not self.preferences.get('welcome_seen')

    def start_welcome(self):
        if self.should_welcome():
            self.after(WELCOME_DELAY, lambda: self.guard(self.first_welcome))

    def first_welcome(self):
        # Shown once, whether or not the tour is read to the end.
        self.preferences['welcome_seen'] = True
        self.save_preferences()
        self.show_welcome()

    def show_welcome(self):
        existing = self.welcome_window
        if existing is not None and existing.winfo_exists():
            existing.lift();existing.focus_set();return existing
        window = tk.Toplevel(self);window.title(tr('欢迎使用 Simple PDF reader'));window.transient(self);window.resizable(False, False)
        self.welcome_window = window
        p = self.palette();body = ttk.Frame(window, padding=(32, 28, 32, 22));body.pack(fill='both', expand=True)
        head = ttk.Frame(body);head.pack(fill='x')
        logo = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))/'assets'/'brand.png'
        if logo.exists():
            with Image.open(logo) as source:
                window.logo = ImageTk.PhotoImage(source.convert('RGBA').resize((60, 60), Image.Resampling.LANCZOS), master=window)
            ttk.Label(head, image=window.logo).pack(side='left', padx=(0, 18))
        title = ttk.Frame(head);title.pack(side='left', fill='x', expand=True)
        ttk.Label(title, text=tr('欢迎使用 Simple PDF reader'), font=('Segoe UI Semibold', 17)).pack(anchor='w')
        ttk.Label(title, text=tr('免费、轻量、开源；文档只在本机处理。'), foreground=p['muted'], font=('Segoe UI', 10)).pack(anchor='w', pady=(4, 0))
        cards = tk.Frame(body, bg=p['bg']);cards.pack(fill='x', pady=(22, 0))
        window.icons, window.welcome_cards = [], []
        for name, heading, text in CARDS:
            card = tk.Frame(cards, bg=p['surface'], highlightthickness=1, highlightbackground=p['rail']);card.pack(fill='x', pady=4)
            window.icons.append(icon(window, name, p['accent'], 30))
            tk.Label(card, image=window.icons[-1], bg=p['surface']).pack(side='left', padx=(16, 14), pady=14)
            words = tk.Frame(card, bg=p['surface']);words.pack(side='left', fill='x', expand=True, pady=10, padx=(0, 16))
            tk.Label(words, text=tr(heading), bg=p['surface'], fg=p['text'], font=('Segoe UI Semibold', 11), anchor='w').pack(fill='x')
            tk.Label(words, text=tr(text), bg=p['surface'], fg=p['muted'], font=('Segoe UI', 10), anchor='w', justify='left', wraplength=440).pack(fill='x', pady=(2, 0))
            window.welcome_cards.append(card)
        foot = ttk.Frame(body);foot.pack(fill='x', pady=(20, 0))
        ttk.Label(foot, text=tr('以后可以在帮助菜单中再次打开。'), foreground=p['muted'], font=('Segoe UI', 9)).pack(side='left')
        start = ttk.Button(foot, text=tr('开始使用'), style='Accent.TButton', command=window.destroy);start.pack(side='right')
        window.bind('<Escape>', lambda event: window.destroy());window.bind('<Return>', lambda event: window.destroy())
        window.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - window.winfo_width()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - window.winfo_height()) // 3)
        window.geometry(f'+{x}+{y}');start.focus_set()
        return window
