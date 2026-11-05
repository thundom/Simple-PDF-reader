"""Acrobat-style Edit PDF mode: docked tool bar, format panel and in-place editing on the page."""
import math
import re
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import replace
from tkinter import ttk, filedialog, messagebox, simpledialog, colorchooser

from PIL import Image

import editor
from editor import Frame, Style
from i18n import tr
from ui import icon, Tooltip

BLUE = '#1473e6'  # selection on the page itself, independent of the theme
SIZES = ('6', '7', '8', '9', '10', '11', '12', '14', '16', '18', '20', '24', '28', '32', '36', '48', '72')
TOOLS = (('edit', '编辑', 'edit'), ('text', '添加文本', 'text'), ('image', '添加图像', 'image'), ('link', '链接', 'link'), ('crop', '裁剪页面', 'crop'))
HINTS = {'edit': '单击文字直接修改；拖动对象移动，拖动角点缩放；Delete 删除所选对象',
         'text': '单击页面添加一行文字，或拖出文本框自动换行',
         'image': '单击放置图片，或拖出放置区域',
         'link': '拖出链接区域',
         'crop': '拖出要保留的页面区域'}
TYPING = ('Entry', 'TEntry', 'Text', 'TCombobox', 'Spinbox', 'TSpinbox')


class InlineEditor:
    """Text widget laid over the page; every character carries its PDF style as a tag."""

    def __init__(self, app, page, item, paragraphs, frame, style):
        self.app, self.page, self.item, self.frame, self.base = app, page, item, frame, style
        self.styles, self.tags, self.fonts = {}, {}, {}
        text = self.text = tk.Text(app.canvas, bd=0, padx=1, pady=1, highlightthickness=1, highlightbackground=BLUE, highlightcolor=BLUE,
                                   bg='white', relief='flat', undo=True, maxundo=-1, exportselection=False, insertwidth=1,
                                   wrap='word' if frame.wrap else 'none', width=1, height=1)
        for k, runs in enumerate(paragraphs):
            if k:
                previous = paragraphs[k - 1]
                text.insert('end', '\n', self.tag(previous[-1][1] if previous else style))
            for chunk, run_style in runs:
                text.insert('end', chunk, self.tag(run_style))
        self.initial = (self.paragraphs(), frame)
        text.edit_reset()
        text.edit_modified(False)
        # Typing must not reach the window's page navigation, undo and other shortcuts.
        text.bindtags((text, 'Text', 'all'))
        text.bind('<<Modified>>', self.modified)
        for sequence in ('<Escape>', '<Control-Return>'):
            text.bind(sequence, self.done)
        text.bind('<Control-s>', self.save)
        for sequence in ('<KeyRelease>', '<ButtonRelease-1>'):
            text.bind(sequence, lambda e: app.sync_format(), add='+')
        self.window = app.canvas.create_window(0, 0, anchor='nw', window=text, tags=('edit', 'edit-editor'))
        self.restyle()
        self.layout()

    def done(self, event=None):
        self.app.guard(self.app.finish_text_edit)
        return 'break'

    def save(self, event=None):
        self.app.guard(self.app.finish_text_edit)
        self.app.guard(self.app.save)
        return 'break'

    def font(self, style):
        size = max(1, round(style.size * self.app.page_scale(self.page)))
        key = (style.family, size, style.bold, style.italic, style.underline)
        if key not in self.fonts:
            self.fonts[key] = tkfont.Font(self.text, family=editor.screen_family(style.family), size=-size, underline=style.underline,
                                          weight='bold' if style.bold else 'normal', slant='italic' if style.italic else 'roman')
        return self.fonts[key]

    def tag(self, style):
        if style not in self.tags:
            name = f'style{len(self.tags)}'
            self.tags[style], self.styles[name] = name, style
            self.text.tag_configure(name, font=self.font(style), foreground=style.color)
        return self.tags[style]

    def segments(self, start='1.0', end='end-1c'):
        for key, value, index in self.text.dump(start, end, text=True, tag=True):
            if key == 'text' and value:
                names = [name for name in self.text.tag_names(index) if name in self.styles]
                yield index, value, self.styles[names[-1]] if names else None

    def paragraphs(self):
        result = [[]]
        for _, value, style in self.segments():
            for k, part in enumerate(value.split('\n')):
                if k:
                    result.append([])
                if part:
                    editor.add_run(result[-1], part, style or self.base)
        return result

    def claim_untagged(self):
        """Typed characters take the style of the character before them, as in Acrobat."""
        previous, pending = None, []
        for index, value, style in list(self.segments()):
            if style is None:
                pending.append((index, value))
                continue
            for start, chunk in pending:
                self.text.tag_add(self.tag(previous or style), start, f'{start}+{len(chunk)}c')
            pending, previous = [], style
        for start, chunk in pending:
            self.text.tag_add(self.tag(previous or self.base), start, f'{start}+{len(chunk)}c')

    def modified(self, event=None):
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        self.claim_untagged()
        self.restyle()
        self.layout()
        self.app.sync_format()

    def restyle(self):
        self.text.tag_configure('align', justify={'center': 'center', 'right': 'right'}.get(self.frame.align, 'left'))
        self.text.tag_add('align', '1.0', 'end')
        size = max([style.size for _, _, style in self.segments() if style] or [self.base.size])
        pitch = size * self.frame.leading * self.app.page_scale(self.page)
        extra = max(0, round(pitch - self.font(Style(self.base.family, size)).metrics('linespace')))
        self.text.configure(spacing2=extra, spacing3=extra)

    def layout(self):
        app, frame = self.app, self.frame
        scale = app.page_scale(self.page)
        runs = self.paragraphs()
        first = next((style for paragraph in runs for _, style in paragraph), self.base)
        ascent = self.font(first).metrics('ascent')
        x, y = app.to_canvas(self.page, frame.x, frame.y)
        box = frame.width * scale if frame.width else 0
        if frame.wrap:
            width = box
        else:
            content = max((sum(self.font(style).measure(chunk) for chunk, style in paragraph) for paragraph in runs), default=0)
            width = max(content + 8, box, 24)
            if frame.align == 'right' and box:
                x += box - width
            elif frame.align == 'center' and box:
                x += (box - width) / 2
        canvas = app.canvas
        canvas.coords(self.window, x - 2, y - ascent - 2)
        canvas.itemconfigure(self.window, width=width + 4)
        self.text.update_idletasks()
        height = self.text.count('1.0', 'end', 'update', 'ypixels')
        height = (height[0] if isinstance(height, tuple) else height) or 0
        canvas.itemconfigure(self.window, height=max(height, ascent * 1.4) + 4)

    def current_style(self):
        text = self.text
        selected = text.tag_ranges('sel')
        index = selected[0] if selected else text.index('insert -1c') if text.compare('insert', '>', '1.0') else '1.0'
        names = [name for name in text.tag_names(index) if name in self.styles]
        return self.styles[names[-1]] if names else self.base

    def apply(self, **changes):
        """Change the selection, or the whole block when nothing is selected."""
        text = self.text
        selected = text.tag_ranges('sel')
        start, end = (str(selected[0]), str(selected[1])) if selected else ('1.0', 'end-1c')
        if not selected:
            self.base = replace(self.base, **changes)
        for index, value, style in list(self.segments(start, end)):
            stop = f'{index}+{len(value)}c'
            for name in list(self.styles):
                text.tag_remove(name, index, stop)
            text.tag_add(self.tag(replace(style or self.base, **changes)), index, stop)
        self.restyle()
        self.layout()

    def set_align(self, align):
        self.frame = replace(self.frame, align=align)
        self.restyle()
        self.layout()

    def focus(self, cx=None, cy=None):
        self.text.focus_set()
        if cx is None:
            self.text.mark_set('insert', 'end-1c')
        else:
            x0, y0 = self.app.canvas.coords(self.window)
            self.text.mark_set('insert', self.text.index(f'@{int(cx - x0)},{int(cy - y0)}'))

    def destroy(self):
        self.app.canvas.delete(self.window)
        self.text.destroy()


class EditMode:
    editing = False
    text_editor = None
    selection = None
    drag = None
    edit_source = None

    # ------------------------------------------------------------ entering and leaving

    def edit_toolbar(self, event=None):
        """Enter Edit PDF mode (Tools panel, Edit menu and page context menu)."""
        self.require()
        self.hide_home()
        if not self.editing:
            self.enter_edit_mode()

    def enter_edit_mode(self):
        self.hide_markup_palette()
        self.clear_signature_selection()
        self.editing, self.mode, self.edit_tool = True, None, 'edit'
        self.selection = self.drag = None
        self.edit_pages, self.edit_source = {}, None
        self.edit_style = getattr(self, 'edit_style', Style('Helvetica', 12))
        self.edit_align, self.pending_image = 'left', None
        # The format panel takes the place of the Tools panel and its collapse rail.
        self.right_panel.pack_forget()
        self.right_rail.pack_forget()
        self.build_edit_bar()
        self.build_format_panel()
        for key in ('<Escape>', '<BackSpace>'):
            self.canvas.bind(key, self.edit_key)
        self.highlight_tool('edit')
        self.refresh()

    def exit_edit_mode(self, redraw=True):
        if not self.editing:
            return
        self.finish_text_edit(redraw=False)
        self.editing, self.selection, self.drag = False, None, None
        self.edit_bar.destroy()
        self.format_panel.destroy()
        if not getattr(self, 'fullscreen_active', False):
            if not self.preferences.get('right_collapsed'):
                self.right_panel.pack(side='right', fill='y', before=self.center)
            self.right_rail.pack(side='right', fill='y', before=self.center)
            self.update_panel_arrows()
        self.canvas.delete('edit')
        self.canvas.configure(cursor='')
        if redraw and self.doc:
            self.refresh()

    def edit_colors(self):
        p = self.palette()
        return {'bg': p['surface'], 'text': p['text'], 'muted': p['muted'], 'accent': p['accent'], 'active': p['selection'], 'line': p['rail']}

    def dark_icon(self, key):
        color = self.edit_colors()['text']
        cache = 'edit-' + key + color
        if cache not in self.icon_cache:
            self.icon_cache[cache] = icon(self, key, color)
        return self.icon_cache[cache]

    def bar_button(self, parent, label, picture, action):
        c = self.edit_colors()
        button = tk.Button(parent, text=tr(label), image=self.dark_icon(picture), compound='left', bg=c['bg'], fg=c['text'],
                           activebackground=c['active'], activeforeground=c['text'], relief='flat', bd=0, padx=10, pady=6,
                           font=('Segoe UI', 10), cursor='hand2', command=lambda: self.guard(action))
        button.pack(side='left', padx=2, pady=4)
        Tooltip(button, tr(label))
        return button

    def build_edit_bar(self):
        c = self.edit_colors()
        bar = tk.Frame(self, bg=c['bg'])
        bar.pack(fill='x', before=self.body)
        self.edit_bar = bar
        tk.Frame(bar, bg=c['accent'], width=5).pack(side='left', fill='y')
        tk.Label(bar, text=tr('编辑 PDF'), font=('Segoe UI', 11, 'bold'), bg=c['bg'], fg=c['text']).pack(side='left', padx=(14, 26))
        self.edit_buttons = {key: self.bar_button(bar, label, picture, lambda k=key: self.choose_edit_tool(k)) for key, label, picture in TOOLS}
        self.bar_button(bar, '页眉和页脚', 'header', self.header_footer_dialog)
        self.bar_button(bar, '水印', 'watermark', self.watermark_dialog)
        more = tk.Menubutton(bar, text=tr('更多') + ' ▾', image=self.dark_icon('more'), compound='left', bg=c['bg'], fg=c['text'],
                             activebackground=c['active'], relief='flat', padx=10, pady=6, font=('Segoe UI', 10), cursor='hand2')
        more.pack(side='left', padx=2)
        menu = tk.Menu(more, tearoff=False)
        more.configure(menu=menu)
        for label, action in (('旋转页面', self.rotate_options), ('删除页面', self.delete), ('插入空白页', self.insert_blank_page),
                              ('提取页面', self.extract), ('分割 PDF', self.split_pdf)):
            menu.add_command(label=tr(label), command=lambda f=action: self.guard(f))
        tk.Button(bar, text=tr('关闭'), bg=c['bg'], fg=c['text'], activebackground=c['active'], relief='solid', bd=1, padx=16, pady=2,
                  font=('Segoe UI', 10), cursor='hand2', command=lambda: self.guard(self.exit_edit_mode)).pack(side='right', padx=14, pady=6)
        self.bar_button(bar, '重做', 'redo', self.edit_redo).pack_configure(side='right')
        self.bar_button(bar, '撤销', 'undo', self.edit_undo).pack_configure(side='right')

    def build_format_panel(self):
        c = self.edit_colors()
        panel = tk.Frame(self.body, bg=c['bg'], width=250, highlightthickness=1, highlightbackground=c['line'])
        panel.pack(side='right', fill='y', before=self.center)
        panel.pack_propagate(False)
        self.format_panel = panel

        def heading(text):
            tk.Label(panel, text=tr(text), font=('Segoe UI', 11, 'bold'), bg=c['bg'], fg=c['text']).pack(anchor='w', padx=16, pady=(14, 6))

        def row():
            frame = tk.Frame(panel, bg=c['bg'])
            frame.pack(fill='x', padx=16, pady=3)
            return frame
        heading('格式')
        self.fmt_family, self.fmt_size, self.fmt_align = tk.StringVar(), tk.StringVar(), tk.StringVar(value='left')
        self.fmt_flags = {key: tk.BooleanVar() for key in ('bold', 'italic', 'underline')}
        family = ttk.Combobox(panel, textvariable=self.fmt_family, values=editor.FONTS.families(), state='readonly')
        family.pack(fill='x', padx=16, pady=3)
        family.bind('<<ComboboxSelected>>', lambda e: self.guard(lambda: self.format_changed(family=self.fmt_family.get())))
        Tooltip(family, tr('字体'))
        line = row()
        size = ttk.Combobox(line, textvariable=self.fmt_size, values=SIZES, width=6)
        size.pack(side='left')
        for sequence in ('<<ComboboxSelected>>', '<Return>'):
            size.bind(sequence, lambda e: self.guard(self.size_changed))
        Tooltip(size, tr('字号'))
        self.color_button = tk.Button(line, text='A', font=('Segoe UI', 11, 'bold'), width=3, relief='solid', bd=1, bg='#ffffff', cursor='hand2',
                                      command=lambda: self.guard(self.pick_color))
        self.color_button.pack(side='left', padx=8)
        Tooltip(self.color_button, tr('颜色'))
        line = row()
        for key, label, font, tip in (('bold', 'B', ('Segoe UI', 10, 'bold'), '粗体'), ('italic', 'I', ('Segoe UI', 10, 'italic'), '斜体'),
                                      ('underline', 'U', ('Segoe UI', 10, 'underline'), '下划线')):
            button = tk.Checkbutton(line, text=label, font=font, variable=self.fmt_flags[key], indicatoron=False, width=3, relief='flat',
                                    bg=c['bg'], fg=c['text'], selectcolor=c['active'], cursor='hand2',
                                    command=lambda k=key: self.guard(lambda: self.format_changed(**{k: self.fmt_flags[k].get()})))
            button.pack(side='left', padx=(0, 4))
            Tooltip(button, tr(tip))
        line = row()
        for value, tip in (('left', '左对齐'), ('center', '居中'), ('right', '右对齐'), ('justify', '两端对齐')):
            button = tk.Radiobutton(line, image=self.dark_icon('align-' + value), variable=self.fmt_align, value=value, indicatoron=False,
                                    relief='flat', bg=c['bg'], selectcolor=c['active'], cursor='hand2', command=lambda: self.guard(self.align_changed))
            button.pack(side='left', padx=(0, 4))
            Tooltip(button, tr(tip))
        ttk.Separator(panel).pack(fill='x', padx=12, pady=(12, 0))
        heading('对象')
        line = row()
        self.object_buttons = {}
        for key, tip, action in (('delete', '删除', self.delete_selected), ('rotate-left', '向左旋转', lambda: self.turn_selected(90)),
                                 ('rotate-right', '向右旋转', lambda: self.turn_selected(-90)), ('flip-h', '水平翻转', lambda: self.flip_selected(True)),
                                 ('flip-v', '垂直翻转', lambda: self.flip_selected(False)), ('replace', '替换图像', self.replace_selected)):
            button = tk.Button(line, image=self.dark_icon(key), relief='flat', bg=c['bg'], activebackground=c['active'], cursor='hand2',
                               command=lambda f=action: self.guard(f))
            button.pack(side='left', padx=(0, 3))
            Tooltip(button, tr(tip))
            self.object_buttons[key] = button
        ttk.Separator(panel).pack(fill='x', padx=12, pady=12)
        self.show_boxes = tk.BooleanVar(value=self.preferences.get('edit_boxes', True))
        tk.Checkbutton(panel, text=tr('显示外框'), variable=self.show_boxes, bg=c['bg'], fg=c['text'], activebackground=c['bg'],
                       activeforeground=c['text'], selectcolor=c['bg'], command=lambda: self.guard(self.toggle_boxes)).pack(anchor='w', padx=12)
        tk.Label(panel, text=tr('单击文字即可修改，按 Esc 完成。编辑后的文字用所选字体重新写入；电脑上没有原字体时会换成相近字体。'),
                 wraplength=215, justify='left', bg=c['bg'], fg=c['muted'], font=('Segoe UI', 9)).pack(anchor='w', padx=16, pady=(14, 0))
        self.sync_format()

    # ------------------------------------------------------------ tools and format panel

    def highlight_tool(self, key):
        self.edit_tool, self.selection = key, None
        c = self.edit_colors()
        for name, button in self.edit_buttons.items():
            button.configure(bg=c['active'] if name == key else c['bg'], fg=c['accent'] if name == key else c['text'])
        self.canvas.configure(cursor={'edit': 'arrow', 'text': 'xterm'}.get(key, 'crosshair'))
        self.status.set(tr(HINTS[key]))
        self.update_object_buttons()

    def choose_edit_tool(self, key):
        self.require()
        self.finish_text_edit()
        if key == 'image':
            path = filedialog.askopenfilename(filetypes=[(tr('图片'), '*.png *.jpg *.jpeg *.bmp *.gif *.webp')], parent=self)
            if not path:
                return
            with Image.open(path) as image:
                self.pending_image = image.convert('RGBA').copy()
        self.highlight_tool(key)
        self.draw_edit_overlay()

    def sync_format(self):
        if not self.editing:
            return
        style = self.text_editor.current_style() if self.text_editor else self.edit_style
        self.fmt_family.set(style.family)
        self.fmt_size.set(f'{style.size:g}')
        for key, variable in self.fmt_flags.items():
            variable.set(getattr(style, key))
        self.fmt_align.set(self.text_editor.frame.align if self.text_editor else self.edit_align)
        self.color_button.configure(fg=style.color, activeforeground=style.color)
        self.update_object_buttons()

    def format_changed(self, **changes):
        if self.text_editor:
            self.text_editor.apply(**changes)
            self.text_editor.text.focus_set()
        else:
            self.edit_style = replace(self.edit_style, **changes)
        self.sync_format()

    def size_changed(self):
        try:
            size = float(self.fmt_size.get())
        except ValueError:
            size = 0
        if not 1 <= size <= 500:
            self.sync_format()
            raise ValueError(tr('字号必须是 1–500 之间的数字'))
        self.format_changed(size=size)

    def pick_color(self):
        current = (self.text_editor.current_style() if self.text_editor else self.edit_style).color
        chosen = colorchooser.askcolor(color=current, parent=self)[1]
        if chosen:
            self.format_changed(color=chosen.lower())

    def align_changed(self):
        if self.text_editor:
            self.text_editor.set_align(self.fmt_align.get())
            self.text_editor.text.focus_set()
        else:
            self.edit_align = self.fmt_align.get()

    def toggle_boxes(self):
        self.preferences['edit_boxes'] = self.show_boxes.get()
        self.save_preferences()
        self.draw_edit_overlay()

    def update_object_buttons(self):
        if not self.editing:
            return
        item = self.selection[1] if self.selection else None
        enabled = {'delete': bool(item or (self.text_editor and self.text_editor.item)), 'replace': bool(item and item.kind == 'image')}
        for key, button in self.object_buttons.items():
            button.configure(state='normal' if enabled.get(key, bool(item)) else 'disabled')

    # ------------------------------------------------------------ page geometry

    def edit_info(self, page):
        data = self.doc.data()
        if self.edit_source is not data:
            # The document changed: cached objects and the selection refer to the old version.
            self.edit_pages, self.edit_source, self.selection = {}, data, None
        if page not in self.edit_pages:
            self.edit_pages[page] = editor.inspect(self.doc, page)
        return self.edit_pages[page]

    def page_scale(self, page):
        return self.positions[page][2] / self.edit_info(page).size[0]

    def to_canvas(self, page, x, y):
        info = self.edit_info(page)
        px, py, pw, ph = self.positions[page]
        scale = pw / info.size[0]
        dx, dy = info.to_display(x, y)
        return px + dx * scale, py + (info.size[1] - dy) * scale

    def to_display(self, page, cx, cy):
        info = self.edit_info(page)
        px, py, pw, ph = self.positions[page]
        scale = pw / info.size[0]
        return (cx - px) / scale, info.size[1] - (cy - py) / scale

    def to_user(self, page, cx, cy):
        return self.edit_info(page).to_user(*self.to_display(page, cx, cy))

    def user_box(self, page, rect):
        return self.edit_info(page).user_box(self.to_display(page, rect[0], rect[3]) + self.to_display(page, rect[2], rect[1]))

    def item_rect(self, page, item):
        points = [self.to_canvas(page, x, y) for x in (item.box[0], item.box[2]) for y in (item.box[1], item.box[3])]
        return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)

    def page_at(self, cx, cy):
        return next((i for i, (x, y, w, h) in self.positions.items() if x <= cx <= x + w and y <= cy <= y + h), None)

    def edit_hit(self, page, cx, cy):
        info = self.edit_info(page)
        width, height = info.size
        rank = {'text': 0, 'image': 1, 'form': 1, 'shading': 2, 'path': 2}
        best = None
        for item in info.items:
            x0, y0, x1, y1 = self.item_rect(page, item)
            if not (x0 - 3 <= cx <= x1 + 3 and y0 - 3 <= cy <= y1 + 3):
                continue
            area = (item.box[2] - item.box[0]) * (item.box[3] - item.box[1])
            if rank[item.kind] == 2 and area > 0.8 * width * height:
                continue
            if best is None or (rank[item.kind], area) < best[0]:
                best = ((rank[item.kind], area), item)
        return best[1] if best else None

    def handle_at(self, cx, cy):
        if not self.selection:
            return None
        x0, y0, x1, y1 = self.item_rect(*self.selection)
        corners = {'nw': (x0, y0), 'ne': (x1, y0), 'sw': (x0, y1), 'se': (x1, y1)}
        return next((name for name, (hx, hy) in corners.items() if abs(cx - hx) <= 6 and abs(cy - hy) <= 6), None)

    # ------------------------------------------------------------ drawing

    def draw_edit_overlay(self):
        canvas = self.canvas
        canvas.delete('edit-box', 'edit-select', 'edit-hover')
        if not (self.editing and self.doc) or getattr(self, 'home_frame', None):
            return
        top = canvas.canvasy(0)
        bottom = top + canvas.winfo_height()
        if self.show_boxes.get():
            for page, (x, y, w, h) in self.positions.items():
                if y + h < top or y > bottom:
                    continue
                for item in self.edit_info(page).items:
                    if item.kind in ('text', 'image', 'form'):
                        x0, y0, x1, y1 = self.item_rect(page, item)
                        canvas.create_rectangle(x0 - 2, y0 - 2, x1 + 2, y1 + 2, outline='#8a95a5', dash=(2, 2), tags=('edit', 'edit-box'))
        if self.selection:
            x0, y0, x1, y1 = self.item_rect(*self.selection)
            canvas.create_rectangle(x0, y0, x1, y1, outline=BLUE, width=2, tags=('edit', 'edit-select'))
            for hx, hy in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                canvas.create_rectangle(hx - 4, hy - 4, hx + 4, hy + 4, fill='white', outline=BLUE, tags=('edit', 'edit-select'))
        self.update_object_buttons()

    def edit_hover(self, event):
        if not self.doc or self.drag or getattr(self, 'home_frame', None):
            return
        canvas = self.canvas
        cx, cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
        canvas.delete('edit-hover')
        if self.edit_tool != 'edit':
            canvas.configure(cursor={'text': 'xterm'}.get(self.edit_tool, 'crosshair'))
            return
        handle = self.handle_at(cx, cy)
        if handle:
            canvas.configure(cursor='size_nw_se' if handle in ('nw', 'se') else 'size_ne_sw')
            return
        page = self.page_at(cx, cy)
        item = self.edit_hit(page, cx, cy) if page is not None else None
        if item and (not self.selection or self.selection[1] is not item):
            x0, y0, x1, y1 = self.item_rect(page, item)
            canvas.create_rectangle(x0 - 2, y0 - 2, x1 + 2, y1 + 2, outline=BLUE, tags=('edit', 'edit-hover'))
        canvas.configure(cursor='xterm' if item and item.kind == 'text' else 'fleur' if item else 'arrow')

    # ------------------------------------------------------------ mouse and keyboard
    # The canvas handlers of the reading tools (markup.py, advanced_tools.py) are taken over
    # while Edit PDF mode owns the pointer; comments and signatures keep their own handling.

    def edit_owns(self, event):
        if not (self.editing and self.doc) or self.mode not in (None, 'select') or getattr(self, 'home_frame', None):
            return False
        point = self.text_point(event)
        if point and (self.hit_comment(point) or any(a <= point[1] <= c and b <= point[2] <= d for item in self.doc.signatures(point[0]) for a, b, c, d in [item['rect']])):
            return False
        return True

    def click(self, event):
        if self.edit_owns(event):
            self.hide_markup_palette()
            self.clear_signature_selection()
            return self.guard(lambda: self.edit_press(event))
        return super().click(event)

    def drag_text(self, event):
        if self.drag is not None:
            return self.edit_drag(event)
        return super().drag_text(event)

    def release_text(self, event):
        if self.drag is not None:
            return self.edit_release(event)
        return super().release_text(event)

    def hover_text(self, event):
        if self.edit_owns(event):
            return self.guard(lambda: self.edit_hover(event))
        self.canvas.delete('edit-hover')
        return super().hover_text(event)

    def delete_selected_signature(self, event=None):
        if self.editing and self.selection:
            self.guard(self.delete_selected)
            return 'break'
        return super().delete_selected_signature(event)

    def activate_tab(self, key):
        # A text box belongs to the document it was opened on.
        self.finish_text_edit(redraw=False)
        self.selection = self.drag = None
        if key == 'home':
            self.exit_edit_mode(redraw=False)
        return super().activate_tab(key)

    def select_theme(self, key):
        self.exit_edit_mode(redraw=False)
        return super().select_theme(key)

    def insert_image(self):
        if self.editing:
            return self.choose_edit_tool('image')
        return super().insert_image()

    def toggle_panel(self, side):
        if self.editing and side == 'right':
            if self.format_panel.winfo_manager():
                self.format_panel.pack_forget()
            else:
                self.format_panel.pack(side='right', fill='y', before=self.center)
            return
        return super().toggle_panel(side)

    def page_tools_menu(self, event=None):
        """Organize pages / more tools as a real menu (the old borderless pop-up opened behind the window on Windows)."""
        self.require()
        menu = tk.Menu(self, tearoff=False)
        actions = [('旋转页面', 'rotate', self.rotate_options), ('删除页面', 'delete', self.delete), ('插入空白页', 'create', self.insert_blank_page),
                   ('提取页面', 'extract', self.extract), ('分割 PDF', 'split', self.split_pdf), ('合并文件', 'merge', self.merge), ('撤销', 'undo', self.undo),
                   None, ('编辑 PDF', 'edit', self.edit_toolbar), ('填写和签名', 'signature', self.signature), ('注释', 'comment', lambda: self.set_mode('comment')),
                   ('加密 PDF', 'lock', self.encrypt), ('解密另存', 'unlock', self.decrypt), ('导出 PNG', 'export', self.export), ('查找文字', 'search', self.search)]
        for entry in actions:
            if entry is None:
                menu.add_separator()
                continue
            label, key, action = entry
            menu.add_command(label=tr(label), image=self.dark_icon(key), compound='left', command=lambda f=action: self.guard(f))
        x, y = (event.x_root, event.y_root) if event else self.winfo_pointerxy()
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def edit_press(self, event):
        canvas = self.canvas
        canvas.focus_set()
        cx, cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
        self.drag = None
        self.finish_text_edit()
        page = self.page_at(cx, cy)
        if page is None:
            self.selection = None
            self.draw_edit_overlay()
            return
        self.page = page
        if self.edit_tool != 'edit':
            self.drag = {'kind': 'area', 'page': page, 'start': (cx, cy), 'rect': None}
            return
        handle = self.handle_at(cx, cy)
        if handle:
            self.drag = {'kind': 'resize', 'page': self.selection[0], 'item': self.selection[1], 'handle': handle, 'start': (cx, cy), 'rect': None}
        else:
            self.drag = {'kind': 'press', 'page': page, 'item': self.edit_hit(page, cx, cy), 'start': (cx, cy), 'rect': None}

    def edit_drag(self, event):
        drag = self.drag
        if not drag:
            return
        canvas = self.canvas
        cx, cy = canvas.canvasx(event.x), canvas.canvasy(event.y)
        sx, sy = drag['start']
        if drag['kind'] == 'press' and drag['item'] and max(abs(cx - sx), abs(cy - sy)) > 4:
            drag['kind'] = 'move'
        if drag['kind'] == 'move':
            x0, y0, x1, y1 = self.item_rect(drag['page'], drag['item'])
            rect = (x0 + cx - sx, y0 + cy - sy, x1 + cx - sx, y1 + cy - sy)
        elif drag['kind'] == 'resize':
            rect = self.resized_rect(drag, cx, cy, free=bool(event.state & 1))
        elif drag['kind'] == 'area':
            px, py, pw, ph = self.positions[drag['page']]
            cx, cy = min(max(cx, px), px + pw), min(max(cy, py), py + ph)
            rect = (min(sx, cx), min(sy, cy), max(sx, cx), max(sy, cy))
        else:
            return
        drag['rect'] = rect
        canvas.delete('edit-ghost', 'edit-hover')
        canvas.create_rectangle(*rect, outline=BLUE, dash=(4, 2), width=2, tags=('edit', 'edit-ghost'))

    def resized_rect(self, drag, cx, cy, free):
        x0, y0, x1, y1 = self.item_rect(drag['page'], drag['item'])
        handle = drag['handle']
        fx, fy = (x1 if 'w' in handle else x0), (y1 if 'n' in handle else y0)
        width, height = max(8, abs(cx - fx)), max(8, abs(cy - fy))
        if not free and drag['item'].kind == 'image' and x1 > x0 and y1 > y0:
            ratio = (x1 - x0) / (y1 - y0)
            width, height = (width, width / ratio) if width / height > ratio else (height * ratio, height)
        nx = fx - width if 'w' in handle else fx + width
        ny = fy - height if 'n' in handle else fy + height
        return min(fx, nx), min(fy, ny), max(fx, nx), max(fy, ny)

    def edit_release(self, event):
        drag, self.drag = self.drag, None
        self.canvas.delete('edit-ghost')
        if drag:
            canvas = self.canvas
            self.guard(lambda: self.finish_drag(drag, canvas.canvasx(event.x), canvas.canvasy(event.y)))

    def finish_drag(self, drag, cx, cy):
        page, item, kind = drag['page'], drag.get('item'), drag['kind']
        if kind == 'press':
            if item and item.kind == 'text':
                self.selection = None
                self.open_text_editor(page, item, cx, cy)
            else:
                self.selection = (page, item) if item else None
            self.draw_edit_overlay()
        elif kind == 'move':
            sx, sy = drag['start']
            (x0, y0), (x1, y1) = self.to_user(page, sx, sy), self.to_user(page, cx, cy)
            editor.move(self.doc, page, item.ids, x1 - x0, y1 - y0)
            self.reselect(page, None if item.kind == 'text' else item.ids)
        elif kind == 'resize' and drag['rect']:
            editor.fit(self.doc, page, item.ids, item.box, self.user_box(page, drag['rect']))
            self.reselect(page, item.ids)
        elif kind == 'area':
            self.area_action(page, drag['start'], drag['rect'])

    def area_action(self, page, start, rect):
        small = rect is None or (rect[2] - rect[0] < 12 and rect[3] - rect[1] < 12)
        tool = self.edit_tool
        if tool == 'text':
            if small:
                self.open_new_text(page, *start, None)
            else:
                self.open_new_text(page, rect[0], rect[1], (rect[2] - rect[0]) / self.page_scale(page))
        elif tool == 'image':
            self.place_image(page, start, None if small else rect)
        elif tool == 'link' and not small:
            target = simpledialog.askstring(tr('添加链接'), tr('网址（https://…）或页码：'), parent=self)
            if not target or not target.strip():
                return
            target = target.strip()
            if target.isdigit():
                target = int(target) - 1
                if not 0 <= target < len(self.doc):
                    raise ValueError(tr('页码超出范围'))
            elif not re.match(r'^[a-z][a-z0-9+.-]*:', target, re.I):
                target = 'https://' + target
            editor.add_link(self.doc, page, self.user_box(page, rect), target)
            self.refresh()
            self.status.set(tr('已添加链接'))
        elif tool == 'crop' and not small:
            answer = messagebox.askyesnocancel(tr('裁剪页面'), tr('将裁剪应用到所有页面？\n“是”= 所有页面，“否”= 仅当前页'), parent=self)
            if answer is None:
                return
            editor.crop(self.doc, range(len(self.doc)) if answer else [page], self.user_box(page, rect))
            self.highlight_tool('edit')
            self.refresh()

    def place_image(self, page, start, rect):
        image = self.pending_image
        if image is None:
            return self.choose_edit_tool('image')
        info = self.edit_info(page)
        ratio = image.width / image.height
        if rect is None:
            width = min(200, info.size[0] * 0.4)
            x, y = self.to_display(page, *start)
            box = (x, y - width / ratio, x + width, y)
        else:
            left, top = self.to_display(page, rect[0], rect[1])
            right, bottom = self.to_display(page, rect[2], rect[3])
            width, height = right - left, top - bottom
            width, height = (height * ratio, height) if width / height > ratio else (width, width / ratio)
            x, y = (left + right - width) / 2, (top + bottom - height) / 2
            box = (x, y, x + width, y + height)
        editor.add_image(self.doc, page, image, box, info)
        self.highlight_tool('edit')
        self.refresh()
        images = [item for item in self.edit_info(page).items if item.kind == 'image']
        if images:
            self.selection = (page, max(images, key=lambda item: item.ids))
            self.draw_edit_overlay()

    def edit_key(self, event):
        if not self.editing:
            return
        if event.keysym in ('Delete', 'BackSpace') and self.selection:
            self.guard(self.delete_selected)
        elif event.keysym == 'Escape':
            self.selection = None
            self.draw_edit_overlay()

    def arrow(self, event, dx, dy=0):
        """Arrow keys nudge the selected object in Edit PDF mode, otherwise turn pages."""
        if event.widget.winfo_class() in TYPING:
            return
        if self.editing and self.selection:
            step = 10 if event.state & 1 else 1
            page, item = self.selection
            a, b, c, d, _, _ = self.edit_info(page).matrix()
            editor.move(self.doc, page, item.ids, (a * dx + c * dy) * step, (b * dx + d * dy) * step)
            self.reselect(page, item.ids)
        elif dx:
            self.navigate(dx)

    # ------------------------------------------------------------ text editing

    def open_text_editor(self, page, item, cx=None, cy=None):
        info = self.edit_info(page)
        if abs((item.frame.angle - info.rotation + 180) % 360 - 180) > 0.5:
            # Text that is not upright on screen is edited in a dialog and keeps its angle.
            value = simpledialog.askstring(tr('编辑文字'), tr('文字：'), initialvalue=item.text().replace('\n', ' '), parent=self)
            if value is not None and value != item.text():
                editor.write_text(self.doc, page, [[(value, item.style())]] if value.strip() else [], item.frame, item.ids)
                self.refresh()
            return
        self.text_editor = InlineEditor(self, page, item, item.paragraphs, item.frame, item.style())
        self.text_editor.focus(cx, cy)
        self.sync_format()

    def open_new_text(self, page, cx, cy, width):
        info = self.edit_info(page)
        x, y = self.to_user(page, cx, cy)
        angle = math.radians(info.rotation)
        drop = self.edit_style.size * 0.8
        frame = Frame(x + drop * math.sin(angle), y - drop * math.cos(angle), info.rotation, width, self.edit_align, 1.2, width is not None)
        self.text_editor = InlineEditor(self, page, None, [[]], frame, self.edit_style)
        self.text_editor.focus()
        self.sync_format()

    def finish_text_edit(self, commit=True, redraw=True):
        """Write the open text box into the PDF. Returns True when the document changed."""
        current = self.text_editor
        if not current:
            return False
        self.text_editor = None
        paragraphs, frame = current.paragraphs(), current.frame
        changed = (paragraphs, frame) != current.initial
        current.destroy()
        if current.item is None and self.editing and self.edit_tool == 'text':
            self.highlight_tool('edit')
        if not any(text.strip() for runs in paragraphs for text, _ in runs):
            paragraphs = []
            changed = changed and current.item is not None
        if commit and changed and self.doc:
            editor.write_text(self.doc, current.page, paragraphs, frame, current.item.ids if current.item else ())
            if redraw:
                self.refresh()
            return True
        if redraw:
            self.draw_edit_overlay()
        self.sync_format()
        return False

    # ------------------------------------------------------------ object commands

    def reselect(self, page, ids):
        self.refresh()
        found = next((item for item in self.edit_info(page).items if ids and item.ids == ids), None)
        self.selection = (page, found) if found else None
        self.draw_edit_overlay()

    def delete_selected(self):
        if self.text_editor:
            current = self.text_editor
            self.finish_text_edit(commit=False, redraw=False)
            if current.item:
                editor.delete(self.doc, current.page, current.item.ids)
            self.refresh()
        elif self.selection:
            page, item = self.selection
            self.selection = None
            editor.delete(self.doc, page, item.ids)
            self.refresh()

    def turn_selected(self, degrees):
        if self.selection:
            page, item = self.selection
            editor.turn(self.doc, page, item.ids, item.box, degrees)
            self.reselect(page, item.ids)

    def flip_selected(self, horizontal):
        if self.selection:
            page, item = self.selection
            # On a page shown sideways, flipping across the screen is the other axis in the PDF.
            sideways = self.edit_info(page).rotation in (90, 270)
            editor.flip(self.doc, page, item.ids, item.box, horizontal != sideways)
            self.reselect(page, item.ids)

    def replace_selected(self):
        if not self.selection or self.selection[1].kind != 'image':
            return
        path = filedialog.askopenfilename(filetypes=[(tr('图片'), '*.png *.jpg *.jpeg *.bmp *.gif *.webp')], parent=self)
        if path:
            page, item = self.selection
            with Image.open(path) as image:
                editor.replace_image(self.doc, page, item, image.convert('RGBA').copy(), self.edit_info(page))
            self.selection = None
            self.refresh()

    def edit_undo(self):
        if self.text_editor:
            self.finish_text_edit(commit=False)
        else:
            self.undo()

    def edit_redo(self):
        self.finish_text_edit()
        self.redo()

    def insert_blank_page(self):
        self.require()
        editor.insert_blank(self.doc, self.page)
        self.refresh()

    # ------------------------------------------------------------ whole-document stamps

    def stamp_dialog(self, title, fields, apply):
        """Small form; fields are (key, label, default). apply receives the entered strings."""
        self.require()
        self.finish_text_edit()
        dialog = tk.Toplevel(self)
        dialog.title(tr(title))
        dialog.transient(self)
        dialog.resizable(False, False)
        body = ttk.Frame(dialog, padding=18)
        body.pack(fill='both', expand=True)
        values = {}
        for row, (key, label, default) in enumerate(fields):
            ttk.Label(body, text=tr(label)).grid(row=row, column=0, sticky='w', pady=5, padx=(0, 12))
            if isinstance(default, tuple):
                values[key] = tk.StringVar(value=tr(default[0]))
                ttk.Combobox(body, textvariable=values[key], values=[tr(v) for v in default], state='readonly', width=34).grid(row=row, column=1, sticky='ew')
            else:
                values[key] = tk.StringVar(value=default)
                ttk.Entry(body, textvariable=values[key], width=36).grid(row=row, column=1, sticky='ew')

        def submit():
            apply({key: variable.get() for key, variable in values.items()})
            dialog.destroy()
            self.refresh()
        ttk.Button(body, text=tr('应用'), style='Accent.TButton', command=lambda: self.guard(submit)).grid(row=len(fields) + 1, column=1, sticky='e', pady=(14, 0))
        return body, len(fields)

    def header_footer_dialog(self):
        aligns = ('居中', '左对齐', '右对齐')

        def apply(values):
            number = lambda key: float(values[key])
            align = {tr('左对齐'): 'left', tr('居中'): 'center', tr('右对齐'): 'right'}[values['align']]
            editor.header_footer(self.doc, values['header'], values['footer'], number('size'), number('margin'), align)
        body, rows = self.stamp_dialog('页眉和页脚', [('header', '页眉', ''), ('footer', '页脚', '{page} / {pages}'), ('size', '字号', '9'),
                                                 ('margin', '边距', '28'), ('align', '对齐', aligns)], apply)
        ttk.Label(body, text=tr('{page} 为页码，{pages} 为总页数'), foreground='#677589').grid(row=rows, column=0, columnspan=2, sticky='w', pady=(8, 0))

    def watermark_dialog(self):
        color = ['#d62027']

        def apply(values):
            if not values['text'].strip():
                raise ValueError(tr('请输入水印文字'))
            editor.watermark(self.doc, values['text'].strip(), float(values['size']), float(values['opacity']) / 100, float(values['angle']), color[0])
        body, rows = self.stamp_dialog('水印', [('text', '文字：', tr('机密')), ('size', '字号', '60'), ('opacity', '不透明度 %', '15'),
                                              ('angle', '角度', '45')], apply)
        swatch = tk.Button(body, text=tr('颜色'), fg=color[0], relief='solid', bd=1, bg='white')

        def pick():
            chosen = colorchooser.askcolor(color=color[0], parent=body)[1]
            if chosen:
                color[0] = chosen
                swatch.configure(fg=chosen)
        swatch.configure(command=pick)
        swatch.grid(row=rows, column=1, sticky='w', pady=(8, 0))
