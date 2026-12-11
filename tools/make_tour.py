"""Regenerate the welcome-tour screenshots in assets/tour/<language>/.

    python tools/make_tour.py            (all three languages)

Starts the real app on sample books with a throwaway profile, stages each step,
and saves a cropped screenshot with the relevant control outlined.
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parent.parent
SIZE = (660, 380)
ACCENT = '#f15a24'
# A public folder, so no user name shows in the Location column.
BOOKS = Path(os.environ.get('PUBLIC', 'C:/Users/Public'))/'Documents'/'Sample books'
TITLES = {'Field Guide to Quiet Reading': '#ef5b2b', 'Garden Notes': '#487865', 'Weekend Recipes': '#197fc9'}
TEXT = ['Reading well is mostly a matter of attention. A good chair helps, and so does a window, but the habit that matters is returning to the page each day and picking up exactly where you stopped.',
        'This guide collects small practices: keeping a bookmark for every chapter, marking a sentence worth remembering, and writing one line in the margin when an idea surprises you.',
        'None of it needs an account or a connection. The book stays on your own computer, and your notes stay inside the book.']


def sample_books():
    from reportlab.lib.pagesizes import A5
    from reportlab.pdfgen import canvas
    BOOKS.mkdir(parents=True, exist_ok=True)
    width, height = A5
    paths = []
    for title, color in TITLES.items():
        path = BOOKS/(title + '.pdf')
        page = canvas.Canvas(str(path), pagesize=A5)
        for number in range(1, 9):
            page.setFillColor('#222222');page.setFont('Helvetica-Bold', 17);page.drawString(40, height - 70, f'Chapter {number}')
            page.setStrokeColor(color);page.setLineWidth(2);page.line(40, height - 80, 110, height - 80)
            page.setFont('Helvetica', 10.5)
            y = height - 115
            for paragraph in TEXT * 2:
                line = ''
                for word in paragraph.split():
                    if page.stringWidth(line + ' ' + word, 'Helvetica', 10.5) > width - 80:
                        page.drawString(40, y, line);y -= 15;line = word
                    else:
                        line = (line + ' ' + word).strip()
                page.drawString(40, y, line);y -= 23
            page.bookmarkPage(f'c{number}');page.addOutlineEntry(f'Chapter {number}', f'c{number}');page.showPage()
        page.save();paths.append(path)
    return paths


def run(language):
    sys.path.insert(0, str(ROOT));os.chdir(ROOT)
    import tkinter as tk
    from PIL import Image, ImageDraw, ImageGrab
    import app, desktop_features, i18n, themes
    from i18n import tr
    from library import Library
    ctypes.windll.user32.SetProcessDPIAware()
    out = ROOT/'assets'/'tour'/language
    out.mkdir(parents=True, exist_ok=True)
    paths = sample_books()
    data = Path(tempfile.mkdtemp())/'Data';data.mkdir()
    (data/'preferences.json').write_text(json.dumps({'auto_ocr': False, 'check_updates': False, 'theme': 'orange'}), 'utf-8')
    cloud = Mock();cloud.return_value.tokens = {}
    for item in (patch('app.Library', return_value=Library(data)), patch.object(desktop_features, 'DATA_DIR', data), patch.object(i18n, 'DATA_DIR', data),
                 patch.object(i18n, 'language', language), patch.object(sys, 'argv', ['app.py']), patch('private_sync.Cloud', cloud)):
        item.start()
    w = app.App();w.geometry('1000x660+30+20')

    def pump(seconds=.8):
        end = time.time() + seconds
        while time.time() < end:
            w.update();time.sleep(.02)

    def box(widget):
        return (widget.winfo_rootx(), widget.winfo_rooty(), widget.winfo_rootx() + widget.winfo_width(), widget.winfo_rooty() + widget.winfo_height())

    def find(root, text):
        for child in root.winfo_children():
            try:
                if child.cget('text') == text and child.winfo_viewable():
                    return child
            except tk.TclError:
                pass
            found = find(child, text)
            if found:
                return found

    def shot(name, window, crop=None, marks=(), image=None):
        """crop is relative to the window's client area; marks are widgets or screen boxes to outline."""
        window.lift();window.attributes('-topmost', True);pump(.5)
        x, y = window.winfo_rootx(), window.winfo_rooty()
        left, top, right, bottom = crop or (0, 0, window.winfo_width(), window.winfo_height())
        image = image or ImageGrab.grab((x + left, y + top, x + right, y + bottom))
        window.attributes('-topmost', False)
        draw = ImageDraw.Draw(image)
        for mark in marks:
            a, b, c, d = mark if isinstance(mark, tuple) else box(mark)
            a, b, c, d = max(a - x - left - 3, 2), max(b - y - top - 3, 2), min(c - x - left + 3, image.width - 3), min(d - y - top + 3, image.height - 3)
            if c > a and d > b:
                draw.rounded_rectangle((a, b, c, d), radius=8, outline=ACCENT, width=4)
        scale = min(SIZE[0] / image.width, SIZE[1] / image.height, 1)
        if scale < 1:
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
        image.convert('RGB').quantize(160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(out/f'{name}.png', optimize=True)
        print(language, name, image.size, (out/f'{name}.png').stat().st_size // 1024, 'KB')

    for path in paths[1:]:
        w.open(str(path));pump(.4);w.navigate(2);pump(.3)
    w.open(str(paths[0]));pump(1)
    # 1. Home: where to open a file and continue a book.
    w.show_home();pump(2.5)
    shot('1-open', w, marks=[m for m in (find(w.home_frame, tr('打开 PDF')),) if m])
    # 2. Reading: pages and bookmarks on the left, page controls above.
    w.select_tab(next(key for key, state in w.sessions.items() if state['doc'].path == paths[0])) if hasattr(w, 'select_tab') else w.open(str(paths[0]))
    pump(1.2)
    shot('2-read', w, crop=(0, 0, 660, 380), marks=[w.left_panel])
    # 3. The tools panel.
    top, bottom = w.right_panel.winfo_rooty() - w.winfo_rooty(), w.right_panel.winfo_rooty() - w.winfo_rooty() + w.right_panel.winfo_height()
    last = find(w.right_panel, tr('保护'))
    if last:
        bottom = last.winfo_rooty() - w.winfo_rooty() + last.winfo_height() + 16
    height = bottom - top + 20
    shot('3-tools', w, crop=(w.winfo_width() - round(height * SIZE[0] / SIZE[1]), top - 10, w.winfo_width(), bottom + 10),
         marks=[(w.right_panel.winfo_rootx(), w.right_panel.winfo_rooty(), w.right_panel.winfo_rootx() + w.right_panel.winfo_width(), w.winfo_rooty() + bottom)])
    # 4. Highlighting: a mark on the page and the palette that sets its color.
    try:
        w.doc.highlight(w.page, (40, 468, 379, 482));w.doc.highlight(w.page, (40, 453, 379, 467));w.refresh();pump(.8)
        w.highlight_options();pump(1)
        palette = next((child for child in w.winfo_children() if isinstance(child, tk.Toplevel) and child.winfo_viewable()), None)
        shot('4-highlight', w, crop=(w.winfo_width() - 760, 150, w.winfo_width(), 588), marks=[mark for mark in (find(w.right_panel, tr('区域高亮')),) if mark])
        w.mode = None
        if palette:
            palette.destroy()
    except Exception as error:
        print('highlight step failed:', error)
    w.doc.dirty = False
    # 5. Merging.
    w.merge();pump(.6);w.merge_window.merge_add_paths([str(path) for path in paths[1:]]);pump(.6)
    shot('5-merge', w.merge_window, marks=[w.merge_window.merge_go])
    w.merge_window.destroy();pump(.3)
    # 6. Themes: four of them side by side.
    tiles = []
    for key in ('orange', 'forest', 'lavender', 'midnight'):
        w.select_theme(key);pump(.9);w.lift();w.attributes('-topmost', True);pump(.3)
        x, y = w.winfo_rootx(), w.winfo_rooty()
        tiles.append(ImageGrab.grab((x, y, x + 660, y + 380)));w.attributes('-topmost', False)
    sheet = Image.new('RGB', (660 * 2 + 12, 380 * 2 + 12), '#ffffff')
    for number, tile in enumerate(tiles):
        sheet.paste(tile, ((number % 2) * 672, (number // 2) * 392))
    w.select_theme('orange');pump(.6)
    shot('6-theme', w, image=sheet)
    # 7. The cloud library and its sign-in button.
    try:
        window = w.cloud_window();pump(1)
        shot('7-cloud', window, marks=[m for m in (find(window, tr('登录')),) if m])
        window.destroy()
    except Exception as error:
        print('cloud step failed:', error)
    for state in w.sessions.values():
        state['doc'].dirty = False
    w.cancel_render_jobs();w.home_thumbnails.close();w.destroy()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        run(sys.argv[1])
    else:
        for language in ('en', 'zh', 'ja'):
            subprocess.run([sys.executable, '-W', 'ignore', __file__, language], check=True)
        shutil.rmtree(BOOKS, ignore_errors=True)
