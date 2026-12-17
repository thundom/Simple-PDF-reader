"""A one-time tour that shows, step by step with screenshots, how to use the app.

Help > Welcome tour reopens it. tools/make_tour.py regenerates the screenshots.
"""
import sys
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

import i18n
from i18n import tr

WELCOME_DELAY = 900
HELP_URL = 'https://thundom.github.io/Simple-PDF-reader/help.html'
IMAGE_SIZE = (660, 380)
STEPS = (('read', '翻页与导航', '左侧是页面和书签列表，上方的按钮用来翻页和缩放。Ctrl+F 查找文字，Ctrl+G 跳到指定页。'),
         ('tools', '右侧工具栏', '常用工具都在这里：编辑、签名、导出、组织页面、OCR、加密。先点工具，再到页面上操作，Ctrl+S 保存。'),
         ('edit', '编辑文字和图片', '点右侧的“编辑工具”，文字和图片会出现虚线框。点文字直接修改，右边的格式面板可以改字体、字号和颜色。改完退出编辑并按 Ctrl+S 保存。'),
         ('highlight', '高亮与批注', '点右侧的“区域高亮”，在文字上拖动就能标记；“注释”可以在页面上写批注。点中一个标记后按 Delete 删除。'),
         ('sign', '手写签名', '点右侧的“填写和签名”，用鼠标或触控笔写下签名，点“使用签名”，再到页面上点一下放置。“保存签名”可以留着下次直接用。'),
         ('merge', '合并多个 PDF', '打开“工具”菜单里的“合并文件”，添加文件，拖动调整顺序，再点“合并并保存”。原文件不会被改动。'),
         ('split', '拆分 PDF', '打开“工具”菜单里的“分割 PDF”，选择每页一个文件、每 N 页一个文件或自定义分段，再点“选择目录并分割”。原文件会保留。'),
         ('theme', '更换主题', '“视图”菜单的“主题”里有九种主题和自定义颜色。Ctrl+Shift+N 切换夜间阅读。'),
         ('cloud', '云端书库（可选）', '点右上角“智能同步”旁的小箭头，选“云端书库”（“工具”菜单里也有），再点“登录”，浏览器会打开 Google 的登录页。之后点“智能同步”，同步过的书就能在另一台电脑上接着读。不登录也能使用全部本地功能。'))


def tour_image(name, language=None):
    """The step's screenshot in the interface language, falling back to English."""
    folder = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))/'assets'/'tour'
    for code in (language or i18n.language, 'en'):
        if (folder/code/f'{name}.png').exists():
            return folder/code/f'{name}.png'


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
        window = tk.Toplevel(self);window.title(tr('欢迎使用 Navo PDF Reader & Editor'));window.transient(self);window.resizable(False, False)
        self.welcome_window = window
        p = self.palette();body = ttk.Frame(window, padding=(18, 20, 18, 18));body.pack(fill='both', expand=True)
        stage = tk.Frame(body, bg=p['bg']);stage.pack()

        def arrow(text, step):
            return tk.Button(stage, text=text, command=lambda: show(window.tour_step + step), bg=p['bg'], fg=p['accent'], activebackground=p['bg'], activeforeground=p['accent'],
                             disabledforeground=p['rail'], relief='flat', bd=0, font=('Segoe UI Symbol', 22), cursor='hand2', width=2)
        back = arrow('◀', -1);back.pack(side='left', padx=(0, 8))
        frame = tk.Frame(stage, bg=p['canvas'], width=IMAGE_SIZE[0], height=IMAGE_SIZE[1], highlightthickness=1, highlightbackground=p['rail']);frame.pack(side='left');frame.pack_propagate(False)
        picture = tk.Label(frame, bg=p['canvas']);picture.pack(expand=True)
        forward = arrow('▶', 1);forward.pack(side='left', padx=(8, 0))
        words = ttk.Frame(body, padding=(46, 16, 46, 0));words.pack(fill='x')
        counter = ttk.Label(words, foreground=p['accent'], font=('Segoe UI Semibold', 9));counter.pack(anchor='w')
        heading = ttk.Label(words, font=('Segoe UI Semibold', 15));heading.pack(anchor='w', pady=(2, 4))
        # Three lines are reserved so the buttons do not move from step to step.
        text = tk.Label(words, bg=p['bg'], fg=p['text'], font=('Segoe UI', 10), justify='left', anchor='nw', wraplength=IMAGE_SIZE[0] - 4, height=3);text.pack(fill='x')
        foot = ttk.Frame(body, padding=(46, 10, 46, 0));foot.pack(fill='x')
        link = tk.Label(foot, text=tr('在线帮助：每个功能在哪里、怎么用'), bg=p['bg'], fg=p['accent'], font=('Segoe UI', 9, 'underline'), cursor='hand2');link.pack(side='left')
        link.bind('<Button-1>', lambda event: webbrowser.open(HELP_URL))
        advance = ttk.Button(foot, style='Accent.TButton', command=lambda: show(window.tour_step + 1));advance.pack(side='right')
        skip = ttk.Button(foot, text=tr('跳过'), command=window.destroy);skip.pack(side='right', padx=8)
        window.images = {}

        def show(step):
            if step >= len(STEPS):
                window.destroy();return
            step = max(0, step);window.tour_step = step
            name, title, detail = STEPS[step]
            if name not in window.images:
                path = tour_image(name)
                if path:
                    with Image.open(path) as source:
                        window.images[name] = ImageTk.PhotoImage(source.convert('RGB'), master=window)
            picture.configure(image=window.images.get(name, ''))
            counter.configure(text=f'{step + 1} / {len(STEPS)}');heading.configure(text=tr(title));text.configure(text=tr(detail))
            last = step == len(STEPS) - 1
            back.configure(state='normal' if step else 'disabled');forward.configure(state='disabled' if last else 'normal')
            advance.configure(text=tr('开始使用') if last else tr('下一步'))
            if last:
                skip.pack_forget()
            elif not skip.winfo_manager():
                skip.pack(side='right', padx=8)
        window.tour_show, window.tour_heading, window.tour_picture = show, heading, picture
        window.bind('<Left>', lambda event: show(window.tour_step - 1));window.bind('<Right>', lambda event: show(min(window.tour_step + 1, len(STEPS) - 1)))
        window.bind('<Escape>', lambda event: window.destroy());window.bind('<Return>', lambda event: show(window.tour_step + 1))
        show(0)
        window.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - window.winfo_width()) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - window.winfo_height()) // 3)
        window.geometry(f'+{x}+{y}');advance.focus_set()
        return window
