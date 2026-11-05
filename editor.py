"""Acrobat-style object editing. PDFium finds and changes page objects; reportlab writes new text."""
import ctypes
import math
import os
import re
import secrets
import string
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Link
from pypdf.generic import NameObject, RectangleObject
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from home_thumbnails import PDFIUM_LOCK

KINDS = {1: 'text', 2: 'path', 3: 'image', 4: 'shading', 5: 'form'}
FONT_DIR = Path(os.environ.get('WINDIR', 'C:/Windows'))/'Fonts'
# Variants are ordered regular, bold, italic, bold italic.
STANDARD = {'Helvetica': ('Helvetica', 'Helvetica-Bold', 'Helvetica-Oblique', 'Helvetica-BoldOblique'),
            'Times': ('Times-Roman', 'Times-Bold', 'Times-Italic', 'Times-BoldItalic'),
            'Courier': ('Courier', 'Courier-Bold', 'Courier-Oblique', 'Courier-BoldOblique')}
TRUETYPE = {'Arial': ('arial.ttf', 'arialbd.ttf', 'ariali.ttf', 'arialbi.ttf'),
            'Times New Roman': ('times.ttf', 'timesbd.ttf', 'timesi.ttf', 'timesbi.ttf'),
            'Courier New': ('cour.ttf', 'courbd.ttf', 'couri.ttf', 'courbi.ttf'),
            'Calibri': ('calibri.ttf', 'calibrib.ttf', 'calibrii.ttf', 'calibriz.ttf'),
            'Cambria': ('cambria.ttc', 'cambriab.ttf', 'cambriai.ttf', 'cambriaz.ttf'),
            'Georgia': ('georgia.ttf', 'georgiab.ttf', 'georgiai.ttf', 'georgiaz.ttf'),
            'Verdana': ('verdana.ttf', 'verdanab.ttf', 'verdanai.ttf', 'verdanaz.ttf'),
            'Tahoma': ('tahoma.ttf', 'tahomabd.ttf', None, None),
            'Segoe UI': ('segoeui.ttf', 'segoeuib.ttf', 'segoeuii.ttf', 'segoeuiz.ttf'),
            'Microsoft YaHei': ('msyh.ttc', 'msyhbd.ttc', None, None),
            'SimSun': ('simsun.ttc', None, None, None),
            'SimHei': ('simhei.ttf', None, None, None),
            'Yu Gothic': ('YuGothM.ttc', 'YuGothB.ttc', None, None)}
CID = ('STSong-Light', 'HeiseiMin-W3')
SCREEN = {'Helvetica': 'Arial', 'Times': 'Times New Roman', 'Courier': 'Courier New', 'STSong-Light': 'SimSun', 'HeiseiMin-W3': 'MS Mincho'}
# Order matters: the first alias found in the normalized PDF font name wins.
ALIASES = (('yahei', 'Microsoft YaHei'), ('simsun', 'SimSun'), ('songti', 'SimSun'), ('simhei', 'SimHei'), ('stsong', 'STSong-Light'),
           ('yugoth', 'Yu Gothic'), ('heiseimin', 'HeiseiMin-W3'), ('mincho', 'HeiseiMin-W3'), ('couriernew', 'Courier New'),
           ('courier', 'Courier'), ('timesnewroman', 'Times New Roman'), ('times', 'Times'), ('arial', 'Arial'),
           ('helvetica', 'Helvetica'), ('calibri', 'Calibri'), ('cambria', 'Cambria'), ('georgia', 'Georgia'),
           ('verdana', 'Verdana'), ('tahoma', 'Tahoma'), ('segoeui', 'Segoe UI'))
CJK_RANGES = '\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef\u3000-\u303f\u3040-\u30ff'
CJK = re.compile(f'[{CJK_RANGES}]')
TOKEN = re.compile(rf'\s+|[{CJK_RANGES}]|[^\s{CJK_RANGES}]+')
NO_BREAK_BEFORE = set('，。、；：！？）」』】》〉,.;:!?)]}%')


@dataclass(frozen=True)
class Style:
    family: str = 'Helvetica'
    size: float = 12.0
    bold: bool = False
    italic: bool = False
    underline: bool = False
    color: str = '#000000'


@dataclass(frozen=True)
class Frame:
    """Where text is laid out: user-space origin of the first baseline, direction and box width."""
    x: float
    y: float
    angle: float = 0.0
    width: float = None
    align: str = 'left'
    leading: float = 1.2
    wrap: bool = False


@dataclass
class Item:
    kind: str
    ids: tuple
    box: tuple
    paragraphs: list = None
    frame: Frame = None

    def text(self):
        return '\n'.join(''.join(text for text, _ in paragraph) for paragraph in self.paragraphs or [])

    def style(self):
        return next((style for paragraph in self.paragraphs or [] for _, style in paragraph), Style())


@dataclass
class PageInfo:
    index: int
    box: tuple
    rotation: int
    items: list = field(default_factory=list)

    @property
    def size(self):
        l, b, r, t = self.box
        return (t - b, r - l) if self.rotation in (90, 270) else (r - l, t - b)

    def matrix(self):
        """Display space (x right, y up from the visible bottom-left corner) to PDF user space."""
        l, b, r, t = self.box
        return {0: (1, 0, 0, 1, l, b), 90: (0, 1, -1, 0, r, b), 180: (-1, 0, 0, -1, r, t), 270: (0, -1, 1, 0, l, t)}[self.rotation]

    def to_user(self, x, y):
        a, b, c, d, e, f = self.matrix()
        return a * x + c * y + e, b * x + d * y + f

    def to_display(self, x, y):
        a, b, c, d, e, f = self.matrix()
        x, y = x - e, y - f
        det = a * d - b * c
        return (d * x - c * y) / det, (-b * x + a * y) / det

    def display_box(self, box):
        points = [self.to_display(x, y) for x in (box[0], box[2]) for y in (box[1], box[3])]
        return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)

    def user_box(self, box):
        points = [self.to_user(x, y) for x in (box[0], box[2]) for y in (box[1], box[3])]
        return min(p[0] for p in points), min(p[1] for p in points), max(p[0] for p in points), max(p[1] for p in points)


class Fonts:
    """Fonts new text can be written with, plus per-character fallback for missing glyphs."""

    def __init__(self, directory=FONT_DIR):
        self.directory = Path(directory)
        self.resolved = {}
        self.loaded = {}

    def families(self):
        return list(STANDARD) + [name for name, files in TRUETYPE.items() if (self.directory/files[0]).exists()] + list(CID)

    def cjk_default(self):
        return next((name for name in ('Microsoft YaHei', 'SimSun', 'Yu Gothic') if name in self.families()), 'STSong-Light')

    def _truetype(self, family, file):
        if not file:
            return None
        path = self.directory/file
        if path not in self.loaded:
            name = 'SPR-' + re.sub(r'\W', '', family) + '-' + Path(file).stem
            try:
                if name not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(name, str(path), subfontIndex=0))
                self.loaded[path] = name
            except Exception:
                self.loaded[path] = None
        return self.loaded[path]

    def resolve(self, family, bold=False, italic=False):
        """reportlab font name plus whether bold / italic must be synthesized."""
        key = (family, bold, italic)
        if key in self.resolved:
            return self.resolved[key]
        result = None
        if family in STANDARD:
            result = (STANDARD[family][bold + 2 * italic], False, False)
        elif family in TRUETYPE and (self.directory/TRUETYPE[family][0]).exists():
            files = TRUETYPE[family]
            for variant, fake_bold, fake_italic in [(bold + 2 * italic, False, False), (int(bold), False, italic), (2 * italic, bold, False), (0, bold, italic)]:
                name = self._truetype(family, files[variant])
                if name:
                    result = (name, fake_bold, fake_italic)
                    break
        elif family in CID:
            if family not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(UnicodeCIDFont(family))
            result = (family, bold, italic)
        result = result or (STANDARD['Helvetica'][bold + 2 * italic], False, False)
        self.resolved[key] = result
        return result

    def covers(self, name, char):
        if name in CID:
            return True
        face = getattr(pdfmetrics.getFont(name), 'face', None)
        if hasattr(face, 'charToGlyph'):
            return ord(char) in face.charToGlyph or char.isspace()
        try:
            char.encode('cp1252')
            return True
        except UnicodeEncodeError:
            return False

    def fallbacks(self):
        available = self.families()
        return [name for name in ('Arial', 'Microsoft YaHei', 'SimSun', 'Yu Gothic') if name in available] + ['STSong-Light']

    def pieces(self, text, style):
        """Split text into (text, font, fake_bold, fake_italic) runs, switching font where glyphs are missing."""
        primary = self.resolve(style.family, style.bold, style.italic)
        result = []
        for char in text:
            choice = primary
            if not self.covers(primary[0], char):
                choice = next((found for found in (self.resolve(name, style.bold, style.italic) for name in self.fallbacks()) if self.covers(found[0], char)),
                              self.resolve('STSong-Light', style.bold, style.italic))
            if result and tuple(result[-1][1:]) == choice:
                result[-1][0] += char
            else:
                result.append([char, *choice])
        return [tuple(piece) for piece in result]


FONTS = Fonts()


def screen_family(family):
    return SCREEN.get(family, family)


def match_font(name, weight=0, italic_angle=0, flags=0, sample=''):
    clean = re.sub(r'^[A-Z]{6}\+', '', name or '')
    key = re.sub(r'[^a-z0-9]', '', clean.lower())
    bold = any(word in key for word in ('bold', 'black', 'heavy', 'demi')) or weight >= 600
    italic = 'italic' in key or 'oblique' in key or abs(italic_angle) > 1
    available = FONTS.families()
    family = next((found for alias, found in ALIASES if alias in key and found in available), None)
    if family is None:
        if CJK.search(sample):
            family = FONTS.cjk_default()
        elif flags > 0 and flags & 1:
            family = 'Courier'
        else:
            family = 'Times' if flags > 0 and flags & 2 else 'Helvetica'
    return family, bold, italic


# ---------------------------------------------------------------- reading page objects

@dataclass
class _Fragment:
    id: int
    text: str
    style: Style
    angle: float
    u: float
    v: float
    end: float
    box: tuple


@dataclass
class _Line:
    fragments: list
    angle: float
    u: float
    v: float
    end: float
    size: float
    runs: list
    justified: bool


def _bounds(obj):
    values = [ctypes.c_float() for _ in range(4)]
    raw.FPDFPageObj_GetBounds(obj, *values)
    l, b, r, t = (v.value for v in values)
    return l, b, r, t


def _object_text(obj, textpage):
    size = raw.FPDFTextObj_GetText(obj, textpage, None, 0)
    if size <= 2:
        return ''
    buffer = ctypes.create_string_buffer(size)
    raw.FPDFTextObj_GetText(obj, textpage, ctypes.cast(buffer, ctypes.POINTER(raw.FPDF_WCHAR)), size)
    return buffer.raw[:size - 2].decode('utf-16-le', 'replace')


def _font_name(font):
    for getter in ('FPDFFont_GetBaseFontName', 'FPDFFont_GetFontName', 'FPDFFont_GetFamilyName'):
        function = getattr(raw, getter, None)
        length = function(font, None, 0) if function else 0
        if length:
            buffer = ctypes.create_string_buffer(length)
            function(font, buffer, length)
            return buffer.value.decode('utf-8', 'replace')
    return ''


def _fragment(index, obj, textpage, box):
    mode = raw.FPDFTextObj_GetTextRenderMode(obj)
    if mode == 3:  # invisible OCR layer
        return None
    text = _object_text(obj, textpage)
    if not text.strip():
        return None
    m = raw.FS_MATRIX()
    raw.FPDFPageObj_GetMatrix(obj, m)
    angle = math.atan2(m.b, m.a)
    cos, sin = math.cos(angle), math.sin(angle)
    scale = -m.c * sin + m.d * cos
    if scale <= 0:  # mirrored text stays an untouched object
        return None
    size = ctypes.c_float()
    raw.FPDFTextObj_GetFontSize(obj, size)
    font = raw.FPDFTextObj_GetFont(obj)
    flags = raw.FPDFFont_GetFlags(font)
    italic_angle = ctypes.c_int()
    raw.FPDFFont_GetItalicAngle(font, italic_angle)
    family, bold, italic = match_font(_font_name(font), raw.FPDFFont_GetWeight(font), italic_angle.value, flags, text)
    bold = bold or mode == 2 or (flags > 0 and bool(flags & 262144))
    italic = italic or abs((m.c * cos + m.d * sin) / scale) > 0.1
    rgba = [ctypes.c_uint() for _ in range(4)]
    raw.FPDFPageObj_GetFillColor(obj, *rgba)
    color = '#%02x%02x%02x' % tuple(min(255, v.value) for v in rgba[:3])
    style = Style(family, round(size.value * scale, 2), bold, italic, False, color)
    corners = [(x, y) for x in (box[0], box[2]) for y in (box[1], box[3])]
    return _Fragment(index, text, style, round(math.degrees(angle), 1) % 360, m.e * cos + m.f * sin,
                     -m.e * sin + m.f * cos, max(x * cos + y * sin for x, y in corners), box)


def add_run(runs, text, style):
    if runs and runs[-1][1] == style:
        runs[-1] = (runs[-1][0] + text, style)
    elif text:
        runs.append((text, style))


def _make_line(fragments):
    runs, gaps = [], []
    for k, fragment in enumerate(fragments):
        text = fragment.text
        if k:
            previous = fragments[k - 1]
            gap = fragment.u - previous.end
            gaps.append(gap / fragment.style.size)
            if gap > 0.15 * fragment.style.size and not previous.text.endswith(' ') and not text.startswith(' '):
                add_run(runs, ' ', previous.style)
        add_run(runs, text, fragment.style)
    if runs:
        runs[-1] = (runs[-1][0].rstrip(), runs[-1][1])
        if not runs[-1][0]:
            runs.pop()
    first = fragments[0]
    return _Line(fragments, first.angle, first.u, first.v, max(f.end for f in fragments),
                 max(f.style.size for f in fragments), runs, bool(gaps) and sum(gaps) / len(gaps) > 0.45)


def _lines(fragments):
    clusters = []
    for fragment in sorted(fragments, key=lambda f: (f.angle, -f.v)):
        head = clusters[-1][0] if clusters else None
        if head and head.angle == fragment.angle and abs(head.v - fragment.v) < 0.35 * max(head.style.size, fragment.style.size):
            clusters[-1].append(fragment)
        else:
            clusters.append([fragment])
    lines = []
    for cluster in clusters:
        cluster.sort(key=lambda f: f.u)
        current = [cluster[0]]
        for fragment in cluster[1:]:
            previous = current[-1]
            size = max(previous.style.size, fragment.style.size)
            if -0.5 * size < fragment.u - previous.end < 1.2 * size:
                current.append(fragment)
            else:
                lines.append(_make_line(current))
                current = [fragment]
        lines.append(_make_line(current))
    return [line for line in lines if line.runs]


def _join(paragraph, runs):
    if paragraph and runs:
        tail, head = paragraph[-1][0], runs[0][0]
        if not (tail.endswith(('-', ' ')) or CJK.match(tail[-1]) or CJK.match(head[0])):
            add_run(paragraph, ' ', paragraph[-1][1])
    for text, style in runs:
        add_run(paragraph, text, style)


def _stretched(line):
    """True when words were spread out: wide gaps, or ink wider than the text's natural width."""
    natural = sum(_width(piece[0], piece[1], style.size) for text, style in line.runs for piece in FONTS.pieces(text, style))
    ink = line.end - line.u
    return line.justified or natural < ink - max(1.0, 0.01 * ink)


def _text_item(lines):
    first = lines[0]
    angle = math.radians(first.angle)
    cos, sin = math.cos(angle), math.sin(angle)
    u0, u1 = min(line.u for line in lines), max(line.end for line in lines)
    width, size = u1 - u0, first.size
    pitch = (first.v - lines[-1].v) / (len(lines) - 1) if len(lines) > 1 else size * 1.2
    spread = lambda values: max(values) - min(values)
    left = spread([line.u for line in lines])
    if len(lines) == 1:
        align = 'left'
    elif left < 1.5 and spread([line.end for line in lines[:-1]]) < 1.5 and any(_stretched(line) for line in lines[:-1]):
        align = 'justify'
    else:
        options = [(left, 0, 'left'), (spread([line.end for line in lines]), 1, 'right'), (spread([(line.u + line.end) / 2 for line in lines]), 2, 'center')]
        align = min(options)[2]
    reflow = align == 'justify' or (align == 'left' and len(lines) > 1 and width >= 15 * size
                                    and all(line.end - line.u >= 0.8 * width for line in lines[:-1]))
    if reflow:
        paragraph = []
        for line in lines:
            _join(paragraph, line.runs)
        paragraphs = [paragraph]
    else:
        paragraphs = [list(line.runs) for line in lines]
    fragments = [f for line in lines for f in line.fragments]
    box = (min(f.box[0] for f in fragments), min(f.box[1] for f in fragments), max(f.box[2] for f in fragments), max(f.box[3] for f in fragments))
    frame = Frame(u0 * cos - first.v * sin, u0 * sin + first.v * cos, first.angle, width, align, pitch / size, reflow)
    return Item('text', tuple(sorted(f.id for f in fragments)), box, paragraphs, frame)


def _blocks(fragments):
    blocks = []
    for line in sorted(_lines(fragments), key=lambda line: (line.angle, -line.v, line.u)):
        target = None
        for block in reversed(blocks[-12:]):
            last = block[-1]
            size = max(last.size, line.size)
            pitch = last.v - line.v
            if last.angle != line.angle or not 0.6 * size < pitch < 1.75 * size or not 0.75 < line.size / last.size < 1.34:
                continue
            if len(block) > 1 and abs(pitch - (block[-2].v - last.v)) > 0.3 * size:
                continue
            u0, u1 = min(l.u for l in block), max(l.end for l in block)
            if min(line.end, u1) <= max(line.u, u0):
                continue
            tolerance = 1.5 * size
            if abs(line.u - u0) < tolerance or abs(line.end - u1) < tolerance or abs((line.u + line.end - u0 - u1) / 2) < tolerance:
                target = block
                break
        if target:
            target.append(line)
        else:
            blocks.append([line])
    return [_text_item(block) for block in blocks]


def inspect(doc, index):
    """Editable objects of one page: text blocks first, then images, forms and vector graphics."""
    # PDFium is not thread-safe and home thumbnails render on worker threads.
    with PDFIUM_LOCK, pdfium.PdfDocument(doc.data()) as pdf:
        return _inspect_page(pdf, index)


def _inspect_page(pdf, index):
    page = pdf[index]
    textpage = raw.FPDFText_LoadPage(page.raw)
    try:
        rect = raw.FS_RECTF()
        if raw.FPDF_GetPageBoundingBox(page.raw, rect):
            box = (rect.left, rect.bottom, rect.right, rect.top)
        else:
            width, height = page.get_size()
            box = (0, 0, width, height)
        info = PageInfo(index, box, raw.FPDFPage_GetRotation(page.raw) % 4 * 90)
        fragments = []
        for i in range(raw.FPDFPage_CountObjects(page.raw)):
            obj = raw.FPDFPage_GetObject(page.raw, i)
            kind = KINDS.get(raw.FPDFPageObj_GetType(obj))
            if kind == 'text':
                fragment = _fragment(i, obj, textpage, _bounds(obj))
                if fragment:
                    fragments.append(fragment)
            elif kind:
                info.items.append(Item(kind, (i,), _bounds(obj)))
        info.items[:0] = _blocks(fragments)
        return info
    finally:
        raw.FPDFText_ClosePage(textpage)
        page.close()


def page_info(page, index):
    """Geometry of a pypdf page, for drawing upright in what the reader sees."""
    crop, media = page.cropbox, page.mediabox
    box = (max(float(crop.left), float(media.left)), max(float(crop.bottom), float(media.bottom)),
           min(float(crop.right), float(media.right)), min(float(crop.top), float(media.top)))
    return PageInfo(index, box, (page.rotation or 0) % 360)


# ---------------------------------------------------------------- laying out new text

@dataclass
class _Atom:
    text: str
    style: Style
    pieces: list
    width: float
    space: bool
    cjk: bool
    breakable: bool


@dataclass
class LaidLine:
    pieces: list
    width: float
    size: float


def _width(text, font, size):
    return pdfmetrics.stringWidth(text, font, size)


def _atoms(runs):
    atoms = []
    for text, style in runs:
        for match in TOKEN.finditer(text):
            token = match.group()
            space = token.isspace()
            cjk = bool(CJK.match(token))
            previous = atoms[-1] if atoms else None
            breakable = not space and token[0] not in NO_BREAK_BEFORE and (previous is None or previous.space or previous.cjk or cjk)
            pieces = FONTS.pieces(token, style)
            atoms.append(_Atom(token, style, pieces, sum(_width(p[0], p[1], style.size) for p in pieces), space, cjk, breakable))
    return atoms


def _wrap(atoms, limit):
    lines, line, width = [], [], 0.0
    for atom in atoms:
        if limit and atom.breakable and any(not a.space for a in line) and width + atom.width > limit + 0.01:
            lines.append(line)
            line, width = [], 0.0
        if atom.space and not line and lines:
            continue
        line.append(atom)
        width += atom.width
    lines.append(line)
    return lines


def _place(atoms, width, align, justify):
    while atoms and atoms[-1].space:
        atoms = atoms[:-1]
    natural = sum(atom.width for atom in atoms)
    gaps = [k for k, atom in enumerate(atoms) if atom.space and k > 0]
    per_space = per_atom = 0.0
    if justify and width and natural < width:
        if gaps:
            per_space = (width - natural) / len(gaps)
        elif len(atoms) > 1:
            per_atom = (width - natural) / (len(atoms) - 1)
    offset = 0.0
    if width and align == 'right':
        offset = width - natural
    elif width and align == 'center':
        offset = (width - natural) / 2
    pieces, x = [], offset
    for k, atom in enumerate(atoms):
        style = atom.style
        for text, font, fake_bold, fake_italic in atom.pieces:
            w = _width(text, font, style.size)
            key = (font, style.size, style.color, fake_bold, fake_italic, style.underline)
            if pieces and pieces[-1][3:] == list(key) and abs(pieces[-1][0] + pieces[-1][2] - x) < 0.001:
                pieces[-1][1] += text
                pieces[-1][2] += w
            else:
                pieces.append([x, text, w, *key])
            x += w
        x += per_space if k in gaps else per_atom
    return LaidLine([tuple(p) for p in pieces], x - offset - (per_atom if atoms else 0), max((a.style.size for a in atoms), default=0))


def layout(paragraphs, frame, base_size=12):
    lines, size = [], base_size
    for runs in paragraphs:
        size = next((style.size for _, style in runs), size)
        wrapped = _wrap(_atoms(runs), frame.width if frame.wrap else None)
        for k, atoms in enumerate(wrapped):
            line = _place(atoms, frame.width, frame.align, frame.align == 'justify' and k < len(wrapped) - 1)
            line.size = line.size or size
            lines.append(line)
    if not frame.width and frame.align in ('right', 'center') and lines:
        widest = max(line.width for line in lines)
        for line in lines:
            shift = widest - line.width if frame.align == 'right' else (widest - line.width) / 2
            line.pieces = [(p[0] + shift, *p[1:]) for p in line.pieces]
    return lines


def draw(c, lines, frame):
    angle = math.radians(frame.angle)
    cos, sin = math.cos(angle), math.sin(angle)
    drop = 0.0
    c.saveState()
    for k, line in enumerate(lines):
        if k:
            drop += line.size * frame.leading
        if not line.pieces:
            continue
        origin = lambda x: (frame.x + x * cos + drop * sin, frame.y + x * sin - drop * cos)
        # One text object per line keeps words together for search and copy in other readers.
        c.setLineWidth(line.size * 0.035)
        t = c.beginText()
        previous = None
        for x, text, width, font, size, color, fake_bold, fake_italic, underline in line.pieces:
            skew = 0.21 if fake_italic else 0.0
            if previous and previous[0] == skew:
                t.moveCursor(x - previous[1], 0)
            else:
                t.setTextTransform(cos, sin, skew * cos - sin, skew * sin + cos, *origin(x))
            previous = (skew, x)
            t.setFont(font, size)
            t.setFillColor(HexColor(color))
            t.setStrokeColor(HexColor(color))
            t.setTextRenderMode(2 if fake_bold else 0)
            t.textOut(text)
        c.drawText(t)
        for x, text, width, font, size, color, fake_bold, fake_italic, underline in line.pieces:
            if underline:
                px, py = origin(x)
                c.setStrokeColor(HexColor(color))
                c.setLineWidth(size * 0.06)
                ux, uy = px + size * 0.12 * sin, py - size * 0.12 * cos
                c.line(ux, uy, ux + width * cos, uy + width * sin)
    c.restoreState()


# ---------------------------------------------------------------- changing the document

# When PDFium rewrites a page it tells fonts apart by name without the subset tag, so two embedded
# subsets of e.g. MicrosoftYaHei would be merged and text drawn with the wrong glyphs. Embedded
# fonts written by the editor, or found twice on a page, therefore get unique names.

def _page_fonts(page):
    resources = page.get('/Resources')
    fonts = resources.get_object().get('/Font') if resources else None
    return list(fonts.get_object().values()) if fonts else []


def _font_parts(font):
    return [font] + [descendant.get_object() for descendant in font.get('/DescendantFonts', [])]


def _embedded(font):
    for part in _font_parts(font):
        descriptor = part.get('/FontDescriptor')
        if descriptor and any(key in descriptor.get_object() for key in ('/FontFile', '/FontFile2', '/FontFile3')):
            return True
    return False


def _plain_name(font):
    return re.sub(r'^/([A-Z]{6}\+)?', '', str(font.get('/BaseFont', '')))


def _rename_font(font):
    tag = ''.join(secrets.choice(string.ascii_uppercase) for _ in range(6))
    for part in _font_parts(font):
        descriptor = part.get('/FontDescriptor')
        for owner, key in ((part, '/BaseFont'), (descriptor.get_object() if descriptor else None, '/FontName')):
            if owner is not None and key in owner:
                owner[NameObject(key)] = NameObject(f'/{tag}+{_plain_name({"/BaseFont": owner[key]})}_{tag}')


def _distinct_fonts(data, index):
    """Rename embedded fonts that share a name on this page; returns data unchanged when none do."""
    def duplicates(page):
        seen, found = {}, []
        for ref in _page_fonts(page):
            font = ref.get_object()
            key = (_plain_name(font), str(font.get('/Subtype')))
            number = getattr(ref, 'idnum', id(font))
            if key in seen and seen[key] != number and _embedded(font):
                found.append(font)
            seen.setdefault(key, number)
        return found
    if not duplicates(PdfReader(BytesIO(data)).pages[index]):
        return data
    writer = PdfWriter(clone_from=BytesIO(data))
    for font in duplicates(writer.pages[index]):
        _rename_font(font)
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


def _overlay(page, paint):
    stream = BytesIO()
    c = canvas.Canvas(stream, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
    paint(c)
    c.save()
    overlay = PdfReader(stream).pages[0]
    for ref in _page_fonts(overlay):
        if _embedded(ref.get_object()):
            _rename_font(ref.get_object())
    page.merge_page(overlay)


def _change(data, index, ids, action):
    data = _distinct_fonts(data, index)
    with PDFIUM_LOCK:
        return _change_locked(data, index, ids, action)


def _change_locked(data, index, ids, action):
    pdf = pdfium.PdfDocument(data)
    try:
        page = pdf[index]
        handles = [raw.FPDFPage_GetObject(page.raw, i) for i in ids]
        if not all(handles):
            raise ValueError('页面对象已变化，请重试')
        for handle in handles:
            action(page, handle)
        if not raw.FPDFPage_GenerateContent(page.raw):
            raise ValueError('无法写入页面内容')
        page.close()
        out = BytesIO()
        pdf.save(out)
        return out.getvalue()
    finally:
        pdf.close()


def _remove(page, handle):
    if raw.FPDFPage_RemoveObject(page.raw, handle):
        raw.FPDFPageObj_Destroy(handle)


def _commit(doc, data, index, paint=None):
    writer = PdfWriter(clone_from=BytesIO(data))
    if paint:
        _overlay(writer.pages[index], paint)
    doc.replace(writer)
    doc.ocr_cache.pop(index, None)  # the page text changed under any reading OCR


def write_text(doc, index, paragraphs, frame, remove=()):
    """Replace the objects in remove (if any) with paragraphs of styled runs laid out in frame."""
    doc.ensure_allowed('modify')
    data = _change(doc.data(), index, remove, _remove) if remove else doc.data()
    paint = (lambda c: draw(c, layout(paragraphs, frame), frame)) if any(paragraphs) else None
    _commit(doc, data, index, paint)


def delete(doc, index, ids):
    doc.ensure_allowed('modify')
    _commit(doc, _change(doc.data(), index, ids, _remove), index)


def transform(doc, index, ids, matrix):
    doc.ensure_allowed('modify')
    _commit(doc, _change(doc.data(), index, ids, lambda page, handle: raw.FPDFPageObj_Transform(handle, *matrix)), index)


def move(doc, index, ids, dx, dy):
    transform(doc, index, ids, (1, 0, 0, 1, dx, dy))


def fit(doc, index, ids, old, new):
    sx = (new[2] - new[0]) / (old[2] - old[0]) if old[2] - old[0] > 0.01 else 1
    sy = (new[3] - new[1]) / (old[3] - old[1]) if old[3] - old[1] > 0.01 else 1
    transform(doc, index, ids, (sx, 0, 0, sy, new[0] - old[0] * sx, new[1] - old[1] * sy))


def turn(doc, index, ids, box, degrees):
    """Rotate counter-clockwise (negative for clockwise) around the centre of box."""
    angle = math.radians(degrees)
    cos, sin = round(math.cos(angle), 9), round(math.sin(angle), 9)
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    transform(doc, index, ids, (cos, sin, -sin, cos, cx - cx * cos + cy * sin, cy - cx * sin - cy * cos))


def flip(doc, index, ids, box, horizontal):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    transform(doc, index, ids, (-1, 0, 0, 1, 2 * cx, 0) if horizontal else (1, 0, 0, -1, 0, 2 * cy))


def _paint_image(image, box, info):
    def paint(c):
        c.saveState()
        c.transform(*info.matrix())
        c.drawImage(ImageReader(image), box[0], box[1], box[2] - box[0], box[3] - box[1], mask='auto')
        c.restoreState()
    return paint


def add_image(doc, index, image, box, info):
    """Place image upright in display-space box (x0, y0, x1, y1, y up)."""
    doc.ensure_allowed('modify')
    _commit(doc, doc.data(), index, _paint_image(image, box, info))


def replace_image(doc, index, item, image, info):
    doc.ensure_allowed('modify')
    _commit(doc, _change(doc.data(), index, item.ids, _remove), index, _paint_image(image, info.display_box(item.box), info))


def add_link(doc, index, box, target):
    """Link a user-space box to a URL or a zero-based page index."""
    doc.ensure_allowed('annotate')
    if isinstance(target, int):
        annotation = Link(rect=box, border=[0, 0, 0], target_page_index=target)
    else:
        annotation = Link(rect=box, border=[0, 0, 0], url=target)
    doc.checkpoint()
    doc.writer.add_annotation(index, annotation)


def crop(doc, indices, box):
    doc.ensure_allowed('modify')
    doc.checkpoint()
    doc.ocr_cache.clear()
    for i in indices:
        page = doc.writer.pages[i]
        media = page.mediabox
        l, b = max(box[0], float(media.left)), max(box[1], float(media.bottom))
        r, t = min(box[2], float(media.right)), min(box[3], float(media.top))
        if r - l >= 1 and t - b >= 1:
            page.cropbox = RectangleObject([l, b, r, t])


def insert_blank(doc, index):
    doc.ensure_allowed('assemble')
    page = doc.writer.pages[index]
    doc.checkpoint()
    doc.ocr_cache.clear()
    doc.writer.insert_blank_page(float(page.mediabox.width), float(page.mediabox.height), index + 1)


def header_footer(doc, header='', footer='', size=9, margin=28, align='center', color='#000000'):
    """Stamp header / footer text on every page; {page} and {pages} become page numbers."""
    doc.ensure_allowed('modify')
    doc.checkpoint()
    total = len(doc)
    style = Style('Helvetica', size, color=color)
    for i, page in enumerate(doc.writer.pages):
        info = page_info(page, i)
        width, height = info.size

        def paint(c, i=i, info=info, width=width, height=height):
            c.saveState()
            c.transform(*info.matrix())
            for text, y in ((header, height - margin - size * 0.75), (footer, margin)):
                value = ' '.join(text.replace('{page}', str(i + 1)).replace('{pages}', str(total)).split())
                if value:
                    frame = Frame(margin, y, 0, width - 2 * margin, align)
                    draw(c, layout([[(value, style)]], frame), frame)
            c.restoreState()
        _overlay(page, paint)


def watermark(doc, text, size=60, opacity=0.15, angle=45, color='#d62027'):
    doc.ensure_allowed('modify')
    doc.checkpoint()
    style = Style('Helvetica', size, bold=True, color=color)
    lines = layout([[(text, style)]], Frame(0, 0))
    span = lines[0].width
    a = math.radians(angle)
    for i, page in enumerate(doc.writer.pages):
        info = page_info(page, i)
        width, height = info.size
        x = width / 2 - span / 2 * math.cos(a) + size * 0.35 * math.sin(a)
        y = height / 2 - span / 2 * math.sin(a) - size * 0.35 * math.cos(a)

        def paint(c, info=info, frame=Frame(x, y, angle)):
            c.saveState()
            c.transform(*info.matrix())
            c.setFillAlpha(opacity)
            c.setStrokeAlpha(opacity)
            draw(c, lines, frame)
            c.restoreState()
        _overlay(page, paint)
