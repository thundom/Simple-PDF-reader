"""Navo PDF Reader & Editor — Tk desktop shell."""
import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
import threading
import queue
from PIL import ImageTk, Image, ImageDraw, ImageOps
import i18n
from i18n import tr
from ui import icon, Tooltip, release_images
from core import Document, PasswordRequired, convert_to_pdf
from library import Library, make_bundle, restore_bundle

from desktop_features import DesktopFeatures
from workspace_ui import WorkspaceFeatures
from private_sync import PrivateSync
from advanced_tools import AdvancedTools
from edit_mode import EditMode
from update_ui import Updates
from find_ui import FindFeatures
from merge_ui import MergeFeatures
from welcome_ui import WelcomeFeatures
from cert_sign_ui import CertificateSigning
from links import LinkFeatures
from progress_sync import ProgressSyncFeatures
from version import VERSION

MIN_ZOOM, MAX_ZOOM = 0.25, 5.0


class App(WelcomeFeatures, CertificateSigning, MergeFeatures, ProgressSyncFeatures, FindFeatures, EditMode, Updates, LinkFeatures, AdvancedTools, PrivateSync, WorkspaceFeatures, tk.Tk):

    def __init__(self):
        super().__init__()
        self.title('Navo PDF Reader & Editor')
        self.set_brand_icon()
        self.geometry('1280x850')
        self.minsize(900, 600)
        self.configure(bg='#f6f7f9')
        self.doc, self.page, self.scale, self.mode = (None, 0, 1.0, None)
        self.photo = None
        self.preferences = self.load_preferences()
        self.view = tk.StringVar(value=self.preferences.get('layout', '连续滚动'))
        self.fit_width = False;self.fit_mode=None
        self.images = {}
        self.positions = {}
        self.render_job = None
        self.resize_job = None
        self.floating = None
        self.library = Library()
        self.init_workspace()
        self.events = queue.Queue()
        self.cloud_busy = False
        self.after(100, self.poll)
        self.after(5000, self.autosave_progress)
        self.build_ui()
        self.bind('<Control-o>', lambda e: self.guard(self.open))
        self.bind('<Control-s>', lambda e: self.guard(self.save))
        self.bind('<Control-z>', lambda e: self.guard(self.undo))
        self.bind('<Control-y>',lambda e:self.guard(self.redo))
        self.bind('<Control-Shift-Z>',lambda e:self.guard(self.redo))
        self.bind('<Control-p>', lambda e: self.guard(self.print_pdf))
        self.bind('<Control-f>', lambda e: self.guard(self.search))
        self.bind('<F3>', lambda e: self.guard(lambda: self.find_step(1) if getattr(self, 'find_state', None) else self.search()))
        self.bind('<Shift-F3>', lambda e: self.guard(lambda: self.find_step(-1) if getattr(self, 'find_state', None) else self.search()))
        self.bind('<Control-Key-0>', lambda e: self.guard(self.actual_size))
        self.bind('<Control-Key-1>', lambda e: self.guard(self.actual_size))
        self.bind('<Control-plus>', lambda e: self.zoom(0.15))
        self.bind('<Control-KP_Add>', lambda e: self.zoom(0.15))
        self.bind('<Control-KP_Subtract>', lambda e: self.zoom(-0.15))
        self.bind('<Alt-BackSpace>', lambda e: self.guard(self.go_back))
        for key, dx, dy in [('<Right>', 1, 0), ('<Left>', -1, 0), ('<Up>', 0, 1), ('<Down>', 0, -1)]:
            self.bind(key, lambda e, dx=dx, dy=dy: self.guard(lambda: self.arrow(e, dx, dy)))
        self.install_shortcuts()
        self.start_update_checks()
        self.start_welcome()
        self.protocol('WM_DELETE_WINDOW', self.close)
        if self.preferences.get('reopen_last',False):
            self.after(150,lambda:self.restore_last_document(sys.argv[1] if len(sys.argv)>1 else None))
        elif len(sys.argv) > 1:
            self.after(100, lambda: self.guard(lambda: self.open(sys.argv[1])))

    def build_ui(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TButton', padding=(11, 8), background='#ffffff', foreground='#263447', borderwidth=0, font=('Segoe UI', 10))
        style.map('TButton', background=[('active', '#eaf1fb')])
        style.configure('Accent.TButton', background='#df3033', foreground='white')
        style.map('Accent.TButton', background=[('active', '#be2327')])
        style.configure('TFrame', background='#f6f7f9')
        self.build_menus()
        self.update_title()
        self.build_tabs()
        self.build_grouped_toolbar()
        body = ttk.Frame(self)
        body.pack(fill='both', expand=True)
        self.body = body
        sidebar = tk.Frame(body, bg='#fff', width=190)
        sidebar.pack(side='left', fill='y')
        self.build_bookmark_sidebar(sidebar)
        self.left_panel = sidebar
        self.left_rail = self.panel_rail(body,'left')
        tools = tk.Frame(body, bg='#f4f5f7', width=190)
        tools.pack(side='right', fill='y')
        tk.Label(tools, text=tr('工具'), bg='#f4f5f7', fg='#677589', font=('Segoe UI',10,'bold')).pack(anchor='w', padx=16, pady=(14,8))
        self.tool_buttons = {}
        for label, key, action in [('创建 PDF', 'create', self.convert), ('合并文件', 'merge', self.merge), ('编辑工具', 'edit', self.edit_toolbar), ('填写和签名', 'signature', self.signature), ('导出 PDF', 'export', self.export_menu), ('组织页面', 'organize', self.page_tools_menu), ('注释', 'comment', lambda: self.set_mode('comment')), ('区域高亮', 'highlight', self.highlight_options), ('直线', 'line', lambda:self.shape_tool('line')), ('方框', 'rectangle', lambda:self.shape_tool('rectangle')), ('扫描和 OCR', 'ocr', self.ocr), ('保护', 'lock', self.encrypt)]:
            button = self.tool_button(tools, label, key, action, show_text=True)
            button.pack(fill='x', padx=10, pady=1)
            self.tool_buttons[key] = button
        self.right_panel = tools
        self.right_rail = self.panel_rail(body,'right')
        center = ttk.Frame(body)
        center.pack(fill='both', expand=True)
        self.center = center
        self.canvas = tk.Canvas(center, bg='#555b63', highlightthickness=0,yscrollincrement=1)
        ys = ttk.Scrollbar(center, orient='vertical', command=self.scroll)
        xs = ttk.Scrollbar(center, orient='horizontal', command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        ys.pack(side='right', fill='y')
        xs.pack(side='bottom', fill='x')
        self.canvas.pack(fill='both', expand=True)
        self.canvas.bind('<Button-1>', self.click)
        self.canvas.bind('<B1-Motion>', self.drag_text)
        self.canvas.bind('<Motion>',self.hover_text)
        self.canvas.bind('<Delete>',lambda e:self.guard(lambda:self.delete_selected_signature(e)))
        self.canvas.bind('<Leave>',lambda e:self.canvas.delete('marker_cursor'))
        self.canvas.bind('<ButtonRelease-1>', self.release_text)
        self.bind('<Control-c>',self.copy_selection)
        self.canvas.bind('<MouseWheel>', self.wheel)
        self.canvas.bind('<Button-3>', self.context_menu)
        self.canvas.bind('<Configure>', self.resized)
        self.canvas.create_text(340, 230, text=tr('打开 PDF 开始阅读\n\n支持密码文件、页面编辑与本地转换'), font=('Segoe UI', 18), fill='#56677e', justify='center')
        if self.preferences.get('left_collapsed'): self.left_panel.pack_forget()
        if self.preferences.get('right_collapsed'): self.right_panel.pack_forget()
        self.update_panel_arrows()
        DesktopFeatures.show_home(self)
        self.status = tk.StringVar(value=tr('就绪 · 文件不会上传到服务器'))
        self.status_bar=ttk.Frame(self,padding=(8,3));self.bottom_page_total=tk.StringVar(value='/ —')
        self.status_bar.columnconfigure(0,weight=1,uniform='footer-sides')
        self.status_bar.columnconfigure(2,weight=1,uniform='footer-sides')
        ttk.Label(self.status_bar,textvariable=self.status,anchor='w',width=1).grid(row=0,column=0,sticky='ew')
        self.bottom_page_controls=ttk.Frame(self.status_bar);self.bottom_page_controls.grid(row=0,column=1)
        ttk.Frame(self.status_bar,width=1).grid(row=0,column=2,sticky='ew')
        ttk.Button(self.bottom_page_controls,text='‹',width=2,style='Toolbar.TButton',command=lambda:self.guard(lambda:self.navigate(-1))).pack(side='left',padx=2)
        ttk.Label(self.bottom_page_controls,text=tr('页码')).pack(side='left',padx=3)
        self.bottom_page_entry=ttk.Entry(self.bottom_page_controls,textvariable=self.page_entry,width=5,justify='center');self.bottom_page_entry.pack(side='left');self.bottom_page_entry.bind('<Return>',lambda e:self.guard(lambda:self.go_to_page(from_entry=True)))
        ttk.Label(self.bottom_page_controls,textvariable=self.bottom_page_total).pack(side='left',padx=4)
        ttk.Button(self.bottom_page_controls,text='›',width=2,style='Toolbar.TButton',command=lambda:self.guard(lambda:self.navigate(1))).pack(side='left',padx=2)
        self.status_bar.pack(fill='x')
        self.apply_theme()
        self.install_reader_cloud_controls()
        self.refresh_tabs()
        self.restore_fullscreen_chrome()
        self.install_toolbar_idle()
        self.arrange_groups()
        self.bind('<Escape>', lambda e: self.cancel_tool(), add='+')
        self._tool_state = None
        if not getattr(self, '_tool_watch', None):
            self._tool_watch = self.after(200, self.watch_tools)

    def active_tool(self):
        if getattr(self, 'editing', False):
            return 'edit'
        return {'comment': 'comment', 'marker': 'highlight', 'text_highlight': 'highlight', 'line': 'line', 'rectangle': 'rectangle', 'signature': 'signature', 'cert_signature': 'signature'}.get(self.mode)

    def watch_tools(self):
        """Keep the Tools panel showing which tool the next click will use."""
        try:
            release_images();self.update_tool_state()
        finally:
            self._tool_watch = self.after(200, self.watch_tools)

    def update_tool_state(self):
        active = self.active_tool() if self.doc else None
        if active == self._tool_state:
            return
        self._tool_state = active
        for key, button in self.tool_buttons.items():
            if button.winfo_exists():
                button.state(['selected' if key == active else '!selected'])

    def cancel_tool(self):
        """Esc puts a one-shot tool away; Edit PDF mode handles Esc itself."""
        if not self.doc or getattr(self, 'editing', False) or self.mode not in ('comment', 'marker', 'line', 'rectangle', 'signature', 'image', 'text', 'text_highlight', 'delete_signature', 'cert_signature', 'hand'):
            return
        self.mode = None;self.corner = None
        self.hide_markup_palette();self.canvas.delete('marker_cursor');self.canvas.delete('markup_preview');self.canvas.configure(cursor='arrow')
        self.status.set(tr('已退出当前工具'));self.update_tool_state()

    def get_icon(self, key):
        if key not in self.icon_cache:
            self.icon_cache[key] = icon(self, key, self.palette()['text'])
        return self.icon_cache[key]

    def tool_button(self, parent, label, key, action, shortcut='', show_text=False):
        button = ttk.Button(parent,image=self.get_icon(key),text=tr(label) if show_text else '',compound='left',style='ToolText.TButton' if show_text else 'Toolbar.TButton',command=lambda:self.guard(action),takefocus=True)
        shortcut=shortcut or self.shortcut_map.get(label,'')
        button.tool_label=tr(label)
        Tooltip(button, tr(label) + (' (' + shortcut + ')' if shortcut else ''))
        return button

    def switch_language(self, code):
        self.exit_edit_mode(redraw=False)
        offset=self.reading_offset() if self.doc else 0
        self.stash_session()
        self.remember()
        self.hide_toolbar()
        i18n.choose(code)
        for widget in list(self.winfo_children()):
            widget.destroy()
        self.build_ui()
        if self.doc:
            self.refresh(jump=True,offset=offset)

    def collaboration(self):
        messagebox.showinfo(tr('高级协作'), tr('本地版不含远程签署、邮件通知或协作服务器。请保存 PDF 后使用自己的邮件或协作服务发送。'), parent=self)

    def about_file(self, name):
        directory = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
        for file in (directory/name, Path(sys.executable).parent/name):
            if file.exists():
                return file.read_text('utf-8')
        return ''

    def show_notice(self, title, names, parent=None):
        """Licence texts in a scrolling window of their own, not in About itself."""
        window = tk.Toplevel(parent or self);window.title(tr(title));window.geometry('720x560');window.transient(parent or self)
        p = self.palette();frame = ttk.Frame(window, padding=(16, 16, 16, 8));frame.pack(fill='both', expand=True)
        box = tk.Text(frame, wrap='word', bg=p['surface'], fg=p['text'], relief='flat', highlightthickness=1, highlightbackground=p['rail'], font=('Consolas', 10), padx=14, pady=12)
        scroll = ttk.Scrollbar(frame, command=box.yview);box.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y');box.pack(side='left', fill='both', expand=True)
        box.insert('end', '\n\n'.join(text for text in (self.about_file(name) for name in names) if text) or tr('未找到许可证文件。'));box.configure(state='disabled')
        ttk.Button(window, text=tr('关闭'), command=window.destroy).pack(anchor='e', padx=16, pady=(4, 14))
        self.theme_dialog(window);return window

    def about(self):
        existing = getattr(self, 'about_window', None)
        if existing is not None and existing.winfo_exists():
            existing.lift();existing.focus_set();return existing
        from importlib import metadata
        window = tk.Toplevel(self);window.title(tr('关于') + ' Navo PDF Reader & Editor');window.transient(self);window.resizable(False, False);self.about_window = window
        p = self.palette();body = ttk.Frame(window, padding=(34, 30, 34, 22));body.pack(fill='both', expand=True)
        head = ttk.Frame(body);head.pack(fill='x')
        logo = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))/'assets'/'brand.png'
        if logo.exists():
            with Image.open(logo) as source:
                window.logo = ImageTk.PhotoImage(source.convert('RGBA').resize((76, 76), Image.Resampling.LANCZOS), master=window)
            ttk.Label(head, image=window.logo).pack(side='left', padx=(0, 20))
        title = ttk.Frame(head);title.pack(side='left', fill='x', expand=True)
        ttk.Label(title, text='Navo PDF Reader & Editor', font=('Segoe UI Semibold', 19)).pack(anchor='w')
        ttk.Label(title, text=tr('版本 {0}').format(VERSION), foreground=p['muted'], font=('Segoe UI', 10)).pack(anchor='w', pady=(2, 0))
        ttk.Label(title, text=tr('免费的本地 PDF 阅读与编辑工具'), font=('Segoe UI', 10)).pack(anchor='w', pady=(8, 0))
        ttk.Separator(body).pack(fill='x', pady=(22, 16))
        facts = ttk.Frame(body);facts.pack(fill='x')
        parts = []
        for label, package in [('pypdf', 'pypdf'), ('PDFium', 'pypdfium2'), ('Pillow', 'pillow'), ('ReportLab', 'reportlab')]:
            try:
                parts.append(f'{label} {metadata.version(package)}')
            except Exception:
                parts.append(label)
        rows = [('许可证', tr('MIT 开源许可证，可免费使用、修改和分发')), ('隐私', tr('文档只在本机处理；云同步需你主动登录后才会启用')), ('组件', ' · '.join(parts) + f' · Python {sys.version_info.major}.{sys.version_info.minor}'), ('版权', '© 2026 thundom')]
        for number, (label, value) in enumerate(rows):
            ttk.Label(facts, text=tr(label), foreground=p['muted'], font=('Segoe UI', 9)).grid(row=number, column=0, sticky='nw', padx=(0, 18), pady=4)
            ttk.Label(facts, text=value, font=('Segoe UI', 9), wraplength=380, justify='left').grid(row=number, column=1, sticky='w', pady=4)
        ttk.Separator(body).pack(fill='x', pady=(16, 16))
        links = ttk.Frame(body);links.pack(fill='x')

        def web(url):
            import webbrowser
            webbrowser.open(url)
        for label, action in [('项目主页', lambda: web('https://github.com/thundom/Simple-PDF-reader')), ('许可证', lambda: self.show_notice('许可证', ['LICENSE'], window)), ('第三方声明', lambda: self.show_notice('第三方声明', ['THIRD_PARTY_NOTICES.md'], window))]:
            ttk.Button(links, text=tr(label), command=lambda f=action: self.guard(f)).pack(side='left', padx=(0, 8))
        ttk.Button(links, text=tr('关闭'), style='Accent.TButton', command=window.destroy).pack(side='right')
        if hasattr(self, 'check_updates'):
            ttk.Button(links, text=tr('检查更新…'), command=lambda: self.guard(self.check_updates)).pack(side='right', padx=(0, 8))
        self.theme_dialog(window);return window

    def export_menu(self):
        """Export the page, every page or the text, with a choice of image sharpness."""
        self.require();self.doc.ensure_allowed('copy')
        window = tk.Toplevel(self);window.title(tr('导出 PDF'));window.transient(self);window.resizable(False, False)
        body = ttk.Frame(window, padding=22);body.pack(fill='both', expand=True)
        ttk.Label(body, text=tr('导出内容'), font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        kind = tk.StringVar(master=self, value='page')
        for value, label in [('page', tr('当前页为 PNG 图片（第 {0} 页）').format(self.page + 1)), ('pages', tr('所有页面为 PNG 图片（每页一个文件）')), ('text', tr('全部文字为 TXT 文本'))]:
            ttk.Radiobutton(body, text=label, variable=kind, value=value).pack(anchor='w', pady=(6, 0))
        ttk.Label(body, text=tr('图片清晰度'), font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(16, 4))
        choices = {tr('标准（96 DPI）'): 96 / 72, tr('清晰（144 DPI）'): 2, tr('打印（300 DPI）'): 300 / 72}
        quality = tk.StringVar(master=self, value=tr('清晰（144 DPI）'))
        box = ttk.Combobox(body, textvariable=quality, values=list(choices), state='readonly', width=30);box.pack(anchor='w')
        kind.trace_add('write', lambda *args: box.configure(state='disabled' if kind.get() == 'text' else 'readonly'))
        note = tk.StringVar(master=self);ttk.Label(body, textvariable=note, wraplength=380).pack(anchor='w', pady=(12, 0))
        doc = self.doc

        def run():
            scale = choices[quality.get()]
            if kind.get() == 'page':
                target = filedialog.asksaveasfilename(parent=window, defaultextension='.png', initialfile=f'{doc.path.stem}-{self.page + 1}.png', filetypes=[('PNG', '*.png')])
                if not target:
                    return
                doc.render(self.page, scale).save(target);done = tr('已导出：{0}').format(Path(target).name)
            elif kind.get() == 'pages':
                folder = filedialog.askdirectory(parent=window, title=tr('选择图片保存目录'))
                if not folder:
                    return
                digits = max(3, len(str(len(doc))))
                for index in range(len(doc)):
                    note.set(tr('正在导出第 {0} / {1} 页').format(index + 1, len(doc)));window.update_idletasks()
                    doc.render(index, scale).save(Path(folder)/f'{doc.path.stem}-{index + 1:0{digits}}.png')
                done = tr('已导出 {0} 张图片').format(len(doc))
            else:
                target = filedialog.asksaveasfilename(parent=window, defaultextension='.txt', initialfile=doc.path.stem + '.txt', filetypes=[('UTF-8 text', '*.txt')])
                if not target:
                    return
                text = '\n\n'.join((p.extract_text() or '' for p in doc.writer.pages))
                Path(target).write_text(text, encoding='utf-8')
                done = tr('已导出：{0}').format(Path(target).name) if text.strip() else tr('已导出，但此 PDF 没有可提取的文字；扫描件请先运行 OCR。')
            self.status.set(done);window.destroy()
        actions = ttk.Frame(body);actions.pack(fill='x', pady=(18, 0))
        ttk.Button(actions, text=tr('导出…'), style='Accent.TButton', command=lambda: self.guard(run)).pack(side='right')
        ttk.Button(actions, text=tr('取消'), command=window.destroy).pack(side='right', padx=8)
        self.theme_dialog(window);return window

    def fill_form(self):
        self.require()
        fields=self.doc.writer.get_fields() or {}
        supported={name:field for name,field in fields.items() if field.get('/FT') in ('/Tx','/Btn') and not (int(field.get('/Ff',0)) & (1|32768|65536))}
        if not supported: raise ValueError(tr('没有可填写的表单字段。可使用添加文字或签名工具。'))
        window=tk.Toplevel(self); window.title(tr('填写表单'))
        controls={}
        for name,field in supported.items():
            ttk.Label(window,text=name).pack(anchor='w',padx=20,pady=(8,2))
            if field.get('/FT')=='/Btn':
                var=tk.BooleanVar(value=str(field.get('/V','/Off'))!='/Off')
                ttk.Checkbutton(window,text=name,variable=var).pack(anchor='w',padx=20)
                states=field.get('/_States_',[]); on=next((str(v) for v in states if str(v)!='/Off'),'/Yes')
                controls[name]=(var,on)
            else:
                var=tk.StringVar(value=str(field.get('/V',''))); ttk.Entry(window,textvariable=var,width=45).pack(padx=20)
                controls[name]=(var,None)
        def apply():
            values={name:(on if variable.get() else '/Off') if on else variable.get() for name,(variable,on) in controls.items()}
            self.doc.fill_form(values); self.refresh(); window.destroy()
        ttk.Button(window,text=tr('保存'),command=lambda:self.guard(apply)).pack(pady=15)

    def guard(self, function):
        try:
            function()
        except Exception as error:
            messagebox.showerror(tr('操作未完成'), tr(str(error)), parent=self)

    def require(self):
        if not self.doc:
            raise ValueError(tr('请先打开 PDF'))
        self.finish_text_edit()

    def hide_toolbar(self):
        if self.floating and self.floating.winfo_exists():
            self.floating.destroy()
        self.floating = None

    def page_range(self, value):
        indices = []
        for token in value.split(','):
            token = token.strip()
            if '-' in token:
                a, b = map(int, token.split('-'))
                if b < a:
                    raise ValueError(tr('范围起始页不能大于结束页'))
                indices.extend(range(a - 1, b))
            else:
                indices.append(int(token) - 1)
        if not indices or any((i < 0 or i >= len(self.doc) for i in indices)):
            raise ValueError(tr('页码超出范围'))
        return indices

    def split_pdf(self):
        self.require()
        window = tk.Toplevel(self)
        window.title(tr('分割 PDF'))
        window.geometry('460x300')
        window.transient(self)
        kind = tk.StringVar(value=tr('每页一个文件'))
        ttk.Combobox(window, textvariable=kind, values=[tr(v) for v in ['每页一个文件', '每 N 页一个文件', '自定义分段']], state='readonly').pack(fill='x', padx=20, pady=18)
        tk.Label(window, text=tr('输入 N 或分段页码，例如 1-3;4-6;7,9\n每页一个文件时无需填写。'), justify='left').pack(anchor='w', padx=20)
        value = tk.StringVar(value='2')
        ttk.Entry(window, textvariable=value).pack(fill='x', padx=20, pady=15)
        tk.Label(window, text=tr('分割输出为未加密 PDF；原文件保留。'), fg='#677589').pack(anchor='w', padx=20)

        def split():
            if kind.get() == tr('每页一个文件'):
                groups = [[i] for i in range(len(self.doc))]
            elif kind.get() == tr('每 N 页一个文件'):
                n = int(value.get())
                if n < 1:
                    raise ValueError(tr('N 至少为 1'))
                groups = [list(range(i, min(i + n, len(self.doc)))) for i in range(0, len(self.doc), n)]
            else:
                groups = [self.page_range(v) for v in value.get().split(';')]
            directory = filedialog.askdirectory(title=tr('选择分割文件保存目录'), parent=window)
            if directory:
                files = self.doc.split(directory, groups)
                self.status.set(tr('已保存 {0} 个分割文件').format(len(files)))
                window.destroy()
        ttk.Button(window, text=tr('选择目录并分割'), style='Accent.TButton', command=lambda: self.guard(split)).pack(pady=15)
        self.theme_dialog(window)

    def print_pdf(self):
        self.require();self.doc.ensure_allowed('print')
        from print_ui import show
        show(self)

    def discard(self):
        self.finish_text_edit(redraw=False)
        return not self.doc or not self.doc.dirty or messagebox.askyesno(tr('未保存的修改'), tr('放弃未保存的修改？'), parent=self)

    def open(self, path=None):
        self.remember()
        path = path or filedialog.askopenfilename(filetypes=[('PDF', '*.pdf')])
        if not path:
            return
        resolved=Path(path).resolve()
        existing=next((key for key,value in self.sessions.items() if value['doc'].path.resolve()==resolved),None)
        if existing:self.activate_tab(existing);return
        password = ''
        while True:
            try:
                document = Document(path, password)
                break
            except PasswordRequired:
                password = simpledialog.askstring(tr('密码文件'), tr('输入 PDF 密码：'), show='*', parent=self)
                if password is None:
                    return
        state = getattr(self,'_restore_file_state',None)
        if state is None:state = self.library.state(path) if self.preferences.get('restore_position',True) else {}
        local_updated = self.library.state(path).get('updated', 0)
        self.register_document(document,state)
        self.pull_progress(local_updated)
        self.remember()
        self.announce_signatures()

    def remember(self):
        if self.doc and self.doc.path.exists():
            offset = self.reading_offset()
            self.library.remember(self.doc.path, self.page, self.scale, self.view.get(), offset)
            if not getattr(self, 'home_frame', None):
                self.push_progress()

    def autosave_progress(self):
        try:
            self.remember()
            self.progress_tick()
        except (OSError, tk.TclError):
            pass
        self.after(5000, self.autosave_progress)

    def recent(self):
        window = tk.Toplevel(self)
        window.title(tr('最近阅读'))
        box = tk.Listbox(window, width=65, height=16)
        box.pack(fill='both', expand=True, padx=12, pady=12)
        items = [b for b in self.recent_items() if Path(b['path']).exists()]
        for item in items:
            box.insert('end', tr('{0}  · 第 {1} 页').format(item['name'], item['page'] + 1))

        def resume():
            if box.curselection():
                self.guard(lambda: self.open(items[box.curselection()[0]]['path']))
                window.destroy()
        ttk.Button(window, text=tr('继续阅读'), command=resume).pack(pady=8)

    def poll(self):
        if getattr(self,'_destroying',False):return
        self.poll_transfer_progress()
        try:
            while True:
                callback, value, error = self.events.get_nowait()
                self.cloud_busy = False
                if error:
                    self.finish_transfer(False,error)
                    messagebox.showerror(tr('云盘操作失败'), tr(error), parent=self)
                else:
                    failed=value.get('error','') if isinstance(value,dict) else ''
                    self.finish_transfer(not bool(failed),failed)
                    self.guard(lambda: callback(value))
                if getattr(self,'_destroying',False):return
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def background(self, function, callback):
        if self.cloud_busy:
            raise ValueError(tr('云盘操作正在进行，请稍候'))
        self.cloud_busy = True
        self.status.set(tr('云盘操作进行中…'))

        def work():
            try:
                self.events.put((callback, function(), None))
            except Exception as error:
                self.events.put((callback, None, str(error)))
        threading.Thread(target=work, daemon=True).start()

    def cloud_window(self):
        from cloud_ui import build_cloud_window
        return build_cloud_window(self)

    def reading_offset(self):
        position = self.positions.get(self.page)
        if not position:
            state=self.sessions.get(self.active_tab,{})
            return state.get('offset',0) if state.get('doc') is self.doc and state.get('page')==self.page else 0
        x, y, w, h = position
        return max(0, min(1, (self.canvas.canvasy(0) - y) / h))

    def refresh(self, jump=False, offset=0):
        self.finish_text_edit(redraw=False)
        self.require()
        self.hide_home()
        self.hide_toolbar()
        previous_offset = self.reading_offset() if not jump else offset
        self.page = min(self.page, len(self.doc) - 1)
        self.refresh_bookmarks()
        self.bottom_page_total.set('/ '+str(len(self.doc)))
        self.pages.delete(0, 'end')
        for i in range(len(self.doc)):
            self.pages.insert('end', tr('  第 {0} 页').format(i + 1))
        self.pages.selection_set(self.page)
        self.pages.see(self.page)
        self.sizes = self.doc.page_sizes()
        double = self.view.get() in {'双页', '双页连续'}
        continuous = self.view.get() in {'连续滚动', '双页连续'}
        if self.fit_width:
            max_width = max((w for w, h in self.sizes))
            self.scale = max(MIN_ZOOM, min(MAX_ZOOM, (self.canvas.winfo_width() - 80) / (max_width * (2 if double else 1))))
        if getattr(self,'fit_mode',None)=='height':self.scale=max(.1,min(5,(self.canvas.winfo_height()-56)/self.sizes[self.page][1]))
        indices = list(range(len(self.doc))) if continuous else [self.page // 2 * 2, min(self.page // 2 * 2 + 1, len(self.doc) - 1)] if double else [self.page]
        indices = list(dict.fromkeys(indices))
        self.canvas.delete('all')
        self.images.clear()
        self.positions.clear()
        gap, y = (24, 28)
        columns = 2 if double else 1
        max_row_width = max((sum((self.sizes[i][0] * self.scale for i in indices[j:j + columns])) + gap * (len(indices[j:j + columns]) - 1) for j in range(0, len(indices), columns)))
        available_width = max(self.canvas.winfo_width(), max_row_width + 56)
        for j in range(0, len(indices), columns):
            row = indices[j:j + columns]
            row_width = sum((self.sizes[i][0] * self.scale for i in row)) + gap * (len(row) - 1)
            x = max(28, (available_width - row_width) / 2)
            row_height = 0
            for i in row:
                w, h = (self.sizes[i][0] * self.scale, self.sizes[i][1] * self.scale)
                self.positions[i] = (x, y, w, h)
                from PIL import ImageColor
                backdrop=ImageColor.getrgb(self.palette()['canvas'])
                soft='#'+''.join(f'{round(v*.92):02x}' for v in backdrop);edge='#'+''.join(f'{round(v*.83):02x}' for v in backdrop)
                self.canvas.create_rectangle(x+3,y+4,x+w+3,y+h+4,fill=soft,outline='',tags=f'page-{i}')
                self.canvas.create_rectangle(x+1,y+2,x+w+1,y+h+2,fill=edge,outline='',tags=f'page-{i}')
                self.canvas.create_rectangle(x, y, x + w, y + h, fill='#1b1d21' if self.preferences.get('night_pages') else 'white', outline='#d8dce2', tags=f'page-{i}')
                self.canvas.create_text(x + w / 2, y + h / 2, text=tr('第 {0} 页').format(i + 1), fill='#8692a3', tags=f'placeholder-{i}')
                x += w + gap
                row_height = max(row_height, h)
            y += row_height + gap
        self.content_height = y + 12
        self.canvas.configure(scrollregion=(0, 0, available_width, self.content_height))
        target = self.positions.get(self.page)
        if target:
            self.canvas.yview_moveto(max(0, (target[1] + previous_offset * target[3] - 16) / self.content_height))
        self.render_visible(preserve_page=jump)
        self.update_title()
        self.page_entry.set(str(self.page + 1))
        self.page_label.set(tr('{0} / {1} 页  ·  {2:.0%}').format(self.page + 1, len(self.doc), self.scale))
        self.status.set(tr('{0}  ·  {1}  ·  {2}').format(self.doc.path.name, tr(self.view.get()), tr('有未保存修改') if self.doc.dirty else tr('阅读进度自动保存')))

    def render_visible(self,preserve_page=False):
        self.render_job = None
        if not self.doc:
            return
        top = self.canvas.canvasy(0)
        bottom = top + self.canvas.winfo_height()
        visible = [i for i, (x, y, w, h) in self.positions.items() if y + h >= top - 100 and y <= bottom + 100]
        night = self.preferences.get('night_pages', False)
        for i in list(self.images):
            if i not in visible:
                self.canvas.delete(f'image-{i}')
                del self.images[i]
        for i in visible:
            if i not in self.images:
                picture = self.doc.render(i, self.scale)
                if night:
                    picture = ImageOps.invert(picture.convert('RGB'))
                photo = ImageTk.PhotoImage(picture, master=self)
                self.images[i] = photo
                x, y, w, h = self.positions[i]
                self.canvas.create_image(x, y, image=photo, anchor='nw', tags=f'image-{i}')
                self.canvas.delete(f'placeholder-{i}')
        current = [i for i in visible if self.positions[i][1] + self.positions[i][3] > top + 30]
        if current:
            new_page = max(current,key=lambda i:max(0,min(bottom,self.positions[i][1]+self.positions[i][3])-max(top,self.positions[i][1])))
            if self.page in current and (preserve_page or (self.view.get() in {'双页', '双页连续'} and self.positions[self.page][1] == self.positions[new_page][1])):
                new_page = self.page
            self.page = new_page
            self.pages.selection_clear(0, 'end')
            self.pages.selection_set(self.page)
            self.page_entry.set(str(self.page + 1))
            self.page_label.set(tr('{0} / {1} 页  ·  {2:.0%}').format(self.page + 1, len(self.doc), self.scale))
        if self.editing:
            self.draw_edit_overlay()
        self.draw_find_marks()
        self.schedule_auto_ocr()

    def scroll(self, *args):
        self.canvas.yview(*args)
        self.schedule_render()

    def wheel(self, event):
        if event.state & 4:
            self.zoom(0.1 if event.delta > 0 else -0.1)
        else:
            self.wheel_reading(event)

    def schedule_render(self):
        self.hide_toolbar()
        if self.render_job:
            self.after_cancel(self.render_job)
        self.render_job = self.after(40, lambda: self.guard(self.render_visible))

    def resized(self, event):
        if getattr(self,'home_frame',None) or not self.doc:
            return
        if self.resize_job:
            self.after_cancel(self.resize_job)
        self.resize_job = self.after(150, lambda: self.guard(self.refresh))

    def navigate(self, delta):
        self.require()
        step = 2 if self.view.get() == '双页' else 1
        self.jump_to(max(0, min(len(self.doc) - 1, self.page + delta * step)))

    def jump_to(self, index):
        self.page = index
        if self.view.get() in {'连续滚动', '双页连续'}:
            y = self.positions[index][1]
            self.canvas.yview_moveto(max(0, (y - 16) / self.content_height))
            self.render_visible(preserve_page=True)
        else:
            self.refresh(jump=True)

    def fit(self):
        self.require()
        self.fit_width = True;self.fit_mode="width"
        self.refresh()

    def fit_height(self):
        self.require();self.fit_width=False;self.fit_mode='height';self.refresh(jump=True)

    def change_view(self):
        self.sync_display_options()
        self.layout_button.configure(text=tr('双页' if self.view.get() in ('双页','双页连续') else '单页')+' · '+tr('连续滚动' if self.view.get() in ('连续滚动','双页连续') else '分页')+' ▾')
        self.arrange_groups()
        if self.doc:
            self.refresh(jump=True)

    def select_page(self, event=None):
        selected = self.pages.curselection()
        if selected and selected[0] != self.page:
            self.guard(lambda: self.jump_to(selected[0]))

    def zoom(self, delta):
        self.fit_width = False;self.fit_mode=None
        self.scale = max(MIN_ZOOM, min(MAX_ZOOM, round(self.scale + delta, 3)))
        if self.doc:
            self.guard(self.refresh)

    def destination(self):
        self.require()
        return filedialog.asksaveasfilename(defaultextension='.pdf', initialfile=self.doc.path.stem + '-edited.pdf', filetypes=[('PDF', '*.pdf')])

    def save(self):
        self.require()
        if not self.confirm_signed_save():return
        self.doc.save(self.doc.path,preserve_original_security=True);self.refresh();self.remember();self.status.set(tr('已保存 PDF'))

    def save_as(self):
        path = self.destination() if self.confirm_signed_save() else None
        if path:
            self.doc.save(path,preserve_original_security=True)
            old_path=self.doc.path
            self.doc.path = Path(path)
            if hasattr(self,'inherit_sync_marker'):self.inherit_sync_marker(old_path,self.doc.path)
            self.refresh()
            self.status.set(tr('已保存 PDF'))

    def mutate(self, action):
        self.require()
        getattr(self.doc, action)(self.page)
        self.refresh()

    def redo(self):
        self.require();self.clear_signature_selection();self.doc.redo();self.refresh()
    def hand_tool(self):
        self.mode='hand';self.hide_markup_palette();self.clear_signature_selection();self.canvas.configure(cursor='hand2')
    def undo(self):
        self.require()
        self.doc.undo()
        self.refresh()

    def delete(self):
        self.require()
        if messagebox.askyesno(tr('删除页面'), tr('删除第 {0} 页？').format(self.page + 1)):
            self.mutate('delete')

    def extract(self):
        self.require()
        value = simpledialog.askstring(tr('提取页面'), tr('页码（例如 1,3,5），按输入顺序导出：'))
        if not value:
            return
        indices = [int(v.strip()) - 1 for v in value.split(',')]
        if any((i < 0 or i >= len(self.doc) for i in indices)):
            raise ValueError(tr('页码超出范围'))
        path = self.destination()
        if path:
            self.doc.save(path, indices=indices)


    def set_mode(self, mode):
        self.require()
        if self.editing and mode == 'text':
            return self.choose_edit_tool('text')
        self.hide_toolbar()
        self.mode = mode
        self.status.set(tr('拖动选择文字并高亮') if mode=='text_highlight' else tr(tr('点击页面放置文字') if mode == 'text' else tr('点击页面放置注释') if mode == 'comment' else tr('依次点击高亮区域的两个角')))
        self.corner = None


    def place(self, event):
        if not self.doc or not self.mode:
            return
        cx, cy = (self.canvas.canvasx(event.x), self.canvas.canvasy(event.y))
        hit = next((i for i, (px, py, pw, ph) in self.positions.items() if px <= cx <= px + pw and py <= cy <= py + ph), None)
        if hit is None:
            return
        self.page = hit
        page = self.doc.writer.pages[self.page]
        if page.rotation or float(page.cropbox.left) != 0 or float(page.cropbox.bottom) != 0 or (page.cropbox != page.mediabox):
            raise ValueError(tr('此页有旋转或裁剪偏移，请先另存并规范页面后再添加标记；页面管理仍可使用'))
        px, py, pw, ph = self.positions[self.page]
        x = (cx - px) / self.scale
        y = float(page.mediabox.height) - (cy - py) / self.scale
        if not (0 <= x <= float(page.mediabox.width) and 0 <= y <= float(page.mediabox.height)):
            return
        if self.mode == 'cert_signature':
            return self.place_certificate_signature(x, y, page)
        if self.mode == 'delete_signature':
            for item in reversed(self.doc.signatures(self.page)):
                x0,y0,x1,y1=item['rect']
                if x0<=x<=x1 and y0<=y<=y1:
                    self.doc.delete_signature(self.page,item['id']);self.mode=None;self.refresh();return
            return
        if self.mode in ('signature','image'):
            width = min(180, float(page.mediabox.width) - x)
            height = width * self.signature_image.height / self.signature_image.width
            place_image=self.doc.add_signature if self.mode=='signature' else self.doc.add_image
            place_image(self.page,self.signature_image,x,max(0,y-height),width,height)
            self.mode = None
            self.refresh()
        elif self.mode == 'comment':
            text = simpledialog.askstring(tr('注释'), tr('注释内容：'), parent=self)
            if text:
                self.doc.comment(self.page, text, x, y)
                self.refresh()
            self.mode = None
        elif self.mode == 'text':
            text = simpledialog.askstring(tr('添加文字'), tr('文字（支持中文）：'), parent=self)
            if text:
                self.doc.add_text(self.page, text, x, y,font='HeiseiMin-W3' if i18n.language=='ja' else 'STSong-Light')
                self.refresh()
            self.mode = None
        elif self.corner is None:
            self.corner = (self.page, x, y)
            self.status.set(tr('再点击另一角完成高亮'))
        else:
            index, x0, y0 = self.corner
            if index != self.page:
                raise ValueError(tr('高亮的两个角必须在同一页'))
            if abs(x - x0) < 1 or abs(y - y0) < 1:
                return
            self.doc.highlight(self.page,(min(x,x0),min(y,y0),max(x,x0),max(y,y0)),self.preferences.get('highlight_color','#ffdf32'))
            self.mode = None
            self.refresh()

    def export(self):
        self.require();self.doc.ensure_allowed('copy')
        path = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG', '*.png')])
        if path:
            self.doc.render(self.page, 2).save(path)

    def search(self):
        self.require()
        self.show_find_bar()

    def actual_size(self):
        self.require()
        self.fit_width = False;self.fit_mode=None
        self.scale = 1.0
        self.refresh()

    def toggle_night(self):
        self.set_night(not self.preferences.get('night_pages', False))

    def set_night(self, enabled):
        self.preferences['night_pages'] = bool(enabled)
        self.save_preferences()
        if hasattr(self, 'night_var'):
            self.night_var.set(self.preferences['night_pages'])
        if self.doc and not getattr(self, 'home_frame', None):
            self.refresh()

    def convert(self):
        source = filedialog.askopenfilename(title=tr('选择图片、文本或 Office 文件'), filetypes=[(tr('可转换的文件'), '*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.txt *.md *.doc *.docx *.xls *.xlsx *.ppt *.pptx *.odt *.ods *.odp *.rtf *.html *.htm'), (tr('图片'), '*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp'), (tr('文本'), '*.txt *.md'), ('Office / HTML', '*.doc *.docx *.xls *.xlsx *.ppt *.pptx *.odt *.ods *.odp *.rtf *.html *.htm'), (tr('所有文件'), '*.*')])
        if not source:
            return
        target = filedialog.asksaveasfilename(defaultextension='.pdf', initialfile=Path(source).stem + '.pdf', filetypes=[('PDF', '*.pdf')])
        if not target:
            return
        if Path(source).resolve() == Path(target).resolve():
            raise ValueError(tr('输出不能覆盖输入文件'))
        self.status.set(tr('正在转换…'))
        self.update_idletasks()
        convert_to_pdf(source, target)
        self.open(target)

    def default_app(self):
        if sys.platform == 'win32':
            from windows import register_pdf
            result = register_pdf()
            if result:
                messagebox.showinfo(tr('PDF 文件关联'), tr('已在程序内注册 PDF 文件关联。可以从文件管理器打开 PDF。'))
            else:
                os.startfile('ms-settings:defaultapps?registeredAppUser=Simple%20PDF%20reader')
        else:
            messagebox.showinfo(tr('文件关联'), tr('在系统文件管理器中选择 PDF → 打开方式 → Navo PDF Reader & Editor。'))

    def close(self):
        self.finish_text_edit(redraw=False)
        if hasattr(self,'close_with_sync'):return self.close_with_sync()
        if self.confirm_close_workspace():
            self.guard(self.remember)
            self.cancel_render_jobs()
            self.destroy()
if __name__ == '__main__':
    App().mainloop()
