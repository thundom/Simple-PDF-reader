"""Fictional two-page letter used to exercise the Edit PDF mode.

Run directly to write edit-sample.pdf: python tests/sample_pdf.py [output]
"""
import sys
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.lib.utils import ImageReader

FONTS = Path('C:/Windows/Fonts')


def cjk_font():
    """Embedded Microsoft YaHei when available, otherwise the built-in CID font."""
    if (FONTS/'msyh.ttc').exists():
        if 'SampleYaHei' not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont('SampleYaHei', str(FONTS/'msyh.ttc'), subfontIndex=0))
        return 'SampleYaHei'
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    return 'STSong-Light'


def logo():
    image = Image.new('RGB', (520, 170), 'white')
    draw = ImageDraw.Draw(image)
    try: font = ImageFont.truetype(str(FONTS/'arialbd.ttf'), 130)
    except OSError: font = ImageFont.load_default()
    draw.text((18, 8), 'H&P', fill=(214, 32, 39), font=font)
    return image


def photo():
    image = Image.new('RGB', (360, 240))
    draw = ImageDraw.Draw(image)
    for y in range(240):
        draw.line((0, y, 360, y), fill=(40 + y // 3, 110 + y // 4, 190 - y // 4))
    draw.ellipse((230, 40, 300, 110), fill=(255, 214, 90))
    draw.polygon([(0, 240), (120, 120), (220, 240)], fill=(46, 92, 60))
    draw.polygon([(140, 240), (260, 140), (360, 240)], fill=(32, 70, 48))
    return image


def words(c, font, size, x, y, text, width=None):
    """Draw word by word like many real PDF producers; optionally justify to width."""
    parts = text.split(' ')
    if width is None:
        gap = pdfmetrics.stringWidth(' ', font, size)
    else:
        used = sum(pdfmetrics.stringWidth(p, font, size) for p in parts)
        gap = (width - used) / max(1, len(parts) - 1)
    c.setFont(font, size)
    for part in parts:
        c.drawString(x, y, part)
        x += pdfmetrics.stringWidth(part, font, size) + gap


def build(path):
    cjk = cjk_font()
    c = canvas.Canvas(path if hasattr(path, 'write') else str(path), pagesize=(595.28, 841.89))
    c.setTitle('Edit PDF sample (fictional)')
    c.setAuthor('Navo PDF Reader & Editor tests')
    # Page 1: letter layout similar to a typical claims receipt.
    c.drawImage(ImageReader(logo()), 400, 735, width=150, height=49)
    right = 550
    c.setFont('Helvetica-Bold', 8.5)
    for i, line in enumerate(['Harbor & Pine Insurance Ltd', 'ACN 000 000 000 (sample)', 'trading as Harbor & Pine']):
        c.drawRightString(right, 712 - i * 10.5, line)
    c.setFont('Helvetica', 8.5)
    for i, line in enumerate(['PO Box 1234', 'Sampletown NSW 2000']):
        c.drawRightString(right, 672 - i * 10.5, line)
    for i, line in enumerate(['Telephone: 1300 000 000', 'Facsimile: 1300 000 001', 'Email: claims@example.com']):
        c.drawRightString(right, 636 - i * 12.5, line)
    c.drawRightString(right, 588, 'www.example.com')
    c.setFont('Helvetica', 11)
    c.drawString(60, 695, '5 November 2026')
    for i, line in enumerate(['ALEX SAMPLE', '12 EXAMPLE STREET', 'SAMPLETOWN VIC 3000']):
        c.drawString(90, 625 - i * 13, line)
    for i, (label, value) in enumerate([('Claim number:', 'C100000001'), ('Policy number:', 'P200000002'), ('Registration number:', 'ABC123')]):
        c.setFont('Helvetica-Bold', 11); c.drawString(60, 470 - i * 17, label)
        c.setFont('Helvetica', 11); c.drawString(190, 470 - i * 17, value)
    words(c, 'Helvetica', 11, 60, 400, 'Dear Alex,')
    words(c, 'Helvetica', 11, 60, 368, 'We are writing with regard to your claim for accidental damage and acknowledge receipt', width=475)
    words(c, 'Helvetica', 11, 60, 354, 'of your excess payment with amount of $1,000.00.')
    words(c, 'Helvetica', 11, 60, 300, 'Yours sincerely,')
    words(c, 'Helvetica', 11, 60, 250, 'Harbor & Pine Claims Team')
    c.setFont(cjk, 12)
    c.drawString(60, 200, '这是一段用于测试编辑功能的中文文本。')
    c.drawString(60, 183, '请点击这段文字并直接修改内容。')
    c.setFont('Helvetica-Oblique', 7.5)
    c.setFillColorRGB(.45, .45, .45)
    c.drawString(60, 60, 'Fictional sample document generated for testing Navo PDF Reader & Editor. Not a real company or claim.')
    c.showPage()
    # Page 2: fonts, colours, vector shapes and a movable photo.
    c.setFillColorRGB(.13, .2, .36)
    c.setFont('Times-Bold', 22)
    c.drawString(60, 770, 'Edit test - page 2')
    c.setFillColorRGB(0, 0, 0)
    c.setFont('Times-Roman', 12)
    for i, line in enumerate(['Times paragraph line one: click to edit this text in place.',
                              'Line two keeps the same font size and colour after editing.',
                              'Line three tests multi-line paragraph grouping.']):
        c.drawString(60, 735 - i * 15, line)
    c.setFont('Helvetica', 11)
    for i, line in enumerate(['- First bullet item', '- Second bullet item', '- Third bullet item']):
        c.drawString(72, 670 - i * 16, line)
    c.setFillColorRGB(.85, .1, .1)
    c.setFont('Helvetica-Bold', 16)
    c.drawString(60, 600, 'Red bold heading')
    c.setFillColorRGB(.1, .35, .8)
    c.setFont('Courier', 11)
    c.drawString(60, 578, 'courier_text = "blue monospace line"')
    c.setFillColorRGB(.86, .92, 1)
    c.setStrokeColorRGB(.3, .45, .7)
    c.rect(60, 420, 220, 120, fill=1)
    c.setFillColorRGB(.13, .2, .36)
    c.setFont('Helvetica', 10)
    c.drawString(72, 520, 'Text inside a shaded box')
    c.line(60, 400, 535, 400)
    c.drawImage(ImageReader(photo()), 315, 420, width=180, height=120)
    c.saveState(); c.translate(560, 300); c.rotate(90)
    c.setFont('Helvetica', 9); c.drawString(0, 0, 'Rotated side label')
    c.restoreState()
    c.setFillColorRGB(0, 0, 0)
    c.setFont(cjk, 14)
    c.drawString(60, 360, '第二页的中文标题')
    c.showPage()
    c.save()
    return path


def build_bytes():
    out = BytesIO()
    build(out)
    return out.getvalue()


if __name__ == '__main__':
    target = Path(sys.argv[1] if len(sys.argv) > 1 else 'edit-sample.pdf')
    print(Path(build(target)).resolve())
