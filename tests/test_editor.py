import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas
import editor
from core import Document
from editor import Frame, Style
from sample_pdf import build


def items(doc, index, kind=None):
    found = editor.inspect(doc.pdfium(), index).items
    return [item for item in found if kind is None or item.kind == kind]


def block(doc, index, text):
    return next(item for item in items(doc, index, 'text') if text in item.text())


def page_text(doc, index):
    return PdfReader(BytesIO(doc.data())).pages[index].extract_text()


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = build(self.root/'sample.pdf')
        self.doc = Document(self.source)

    def tearDown(self):
        self.doc._pdf and self.doc._pdf[1].close()
        self.temp.cleanup()

    def test_blocks_follow_the_layout(self):
        letter = block(self.doc, 0, 'We are writing')
        self.assertEqual(letter.frame.align, 'justify')
        self.assertTrue(letter.frame.wrap)
        self.assertEqual(len(letter.paragraphs), 1)
        self.assertIn('acknowledge receipt of your excess', letter.text())
        address = block(self.doc, 0, 'Harbor & Pine Insurance Ltd')
        self.assertEqual(address.frame.align, 'right')
        self.assertEqual(address.text().splitlines(), ['Harbor & Pine Insurance Ltd', 'ACN 000 000 000 (sample)', 'trading as Harbor & Pine'])
        self.assertTrue(address.style().bold)
        claim = block(self.doc, 0, 'C100000001')
        self.assertNotIn('Claim number', claim.text())
        heading = block(self.doc, 1, 'Red bold heading')
        self.assertEqual((heading.style().family, heading.style().bold, heading.style().color), ('Helvetica', True, '#d91a1a'))
        self.assertEqual(block(self.doc, 1, 'courier_text').style().family, 'Courier')
        chinese = block(self.doc, 0, '这是一段')
        self.assertEqual(chinese.style().family, 'Microsoft YaHei' if 'Microsoft YaHei' in editor.FONTS.families() else 'STSong-Light')
        self.assertEqual(len(items(self.doc, 0, 'image')), 1)

    def test_replace_text_in_place(self):
        claim = block(self.doc, 0, 'C100000001')
        editor.write_text(self.doc, 0, [[('C999999999', claim.style())]], claim.frame, claim.ids)
        text = page_text(self.doc, 0)
        self.assertIn('C999999999', text)
        self.assertNotIn('C100000001', text)
        self.assertIn('Policy number', text)
        moved = block(self.doc, 0, 'C999999999')
        self.assertAlmostEqual(moved.frame.x, claim.frame.x, delta=0.5)
        self.assertAlmostEqual(moved.frame.y, claim.frame.y, delta=0.5)
        self.doc.undo()
        self.assertIn('C100000001', page_text(self.doc, 0))

    def test_rich_runs_wrap_and_cjk_fallback(self):
        letter = block(self.doc, 0, 'We are writing')
        style = letter.style()
        runs = [('We confirm that your ', style), ('updated excess payment', Style(style.family, style.size, bold=True)),
                (' of $1,000.00 has been received. 我们已收到付款。', style)]
        editor.write_text(self.doc, 0, [runs], letter.frame, letter.ids)
        edited = block(self.doc, 0, 'We confirm')
        self.assertEqual(edited.frame.align, 'justify')
        self.assertIn('updated excess payment of $1,000.00', edited.text())
        text = page_text(self.doc, 0)
        self.assertIn('We confirm that your updated excess', text)
        self.assertIn('我们已收到', text)
        self.assertTrue(any(s.bold for p in edited.paragraphs for _, s in p))
        right = max(item.box[2] for item in items(self.doc, 0, 'text') if item.box[1] > 330 and item.box[3] < 380)
        self.assertLess(right, letter.frame.x + letter.frame.width + 2)

    def test_chinese_block_edit(self):
        chinese = block(self.doc, 0, '这是一段')
        editor.write_text(self.doc, 0, [[('修改后的中文内容。', chinese.style())]], chinese.frame, chinese.ids)
        text = page_text(self.doc, 0)
        self.assertIn('修改后的中文内容', text)
        self.assertNotIn('请点击这段文字', text)

    def test_repeated_edits_keep_their_own_fonts(self):
        # Each edit embeds a font subset; a later edit regenerates the page and must not mix them up.
        for find, replacement in (('C100000001', 'C2026 已修改'), ('We are writing', '新的段落 New paragraph'), ('Dear Alex', '尊敬的客户')):
            found = block(self.doc, 0, find)
            editor.write_text(self.doc, 0, [[(replacement, found.style())]], found.frame, found.ids)
        text = page_text(self.doc, 0)
        for expected in ('C2026 已修改', '新的段落 New paragraph', '尊敬的客户', '这是一段用于测试'):
            self.assertIn(expected, text)

    @unittest.skipUnless((editor.FONT_DIR/'arial.ttf').exists(), 'needs Arial')
    def test_existing_duplicate_subsets_survive_edits(self):
        from pypdf import PdfWriter
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        pdfmetrics.registerFont(TTFont('SubsetArial', str(editor.FONT_DIR/'arial.ttf')))
        pages = []
        # Non-ASCII characters get per-subset codes, so a mixed-up subset changes the extracted text.
        for text, y in (('Ä Alpha', 700), ('Ω Omega', 600)):
            out = BytesIO()
            c = canvas.Canvas(out, pagesize=(400, 800))
            c.setFont('SubsetArial', 14)
            c.drawString(40, y, text)
            if y == 700:
                c.setFont('Helvetica', 12)
                c.drawString(40, 300, 'Edit me')
            c.showPage()
            c.save()
            pages.append(PdfReader(out).pages[0])
        writer = PdfWriter()
        writer.add_page(pages[0])
        writer.pages[0].merge_page(pages[1])  # two different AAAAAA+ArialMT subsets on one page
        writer.pages[0].replace_contents(writer.pages[0].get_contents())  # in one content stream
        merged = self.root/'merged.pdf'
        with open(merged, 'wb') as out:
            writer.write(out)
        doc = Document(merged)
        target = block(doc, 0, 'Edit me')
        editor.write_text(doc, 0, [[('Edited', target.style())]], target.frame, target.ids)
        text = page_text(doc, 0)
        for expected in ('Ä Alpha', 'Ω Omega', 'Edited'):
            self.assertIn(expected, text)
        doc._pdf[1].close()

    def test_delete_text_block(self):
        bullets = block(self.doc, 1, 'First bullet')
        editor.write_text(self.doc, 1, [], bullets.frame, bullets.ids)
        self.assertNotIn('bullet', page_text(self.doc, 1))
        self.assertIn('Red bold heading', page_text(self.doc, 1))

    def test_move_resize_rotate_and_delete_objects(self):
        photo = items(self.doc, 1, 'image')[0]
        editor.move(self.doc, 1, photo.ids, 10, -20)
        moved = items(self.doc, 1, 'image')[0]
        self.assertAlmostEqual(moved.box[0], photo.box[0] + 10, delta=0.1)
        self.assertAlmostEqual(moved.box[1], photo.box[1] - 20, delta=0.1)
        editor.fit(self.doc, 1, moved.ids, moved.box, (100, 100, 190, 160))
        fitted = items(self.doc, 1, 'image')[0]
        self.assertEqual([round(v) for v in fitted.box], [100, 100, 190, 160])
        editor.turn(self.doc, 1, fitted.ids, fitted.box, -90)
        turned = items(self.doc, 1, 'image')[0]
        self.assertAlmostEqual(turned.box[2] - turned.box[0], 60, delta=0.1)
        editor.delete(self.doc, 1, turned.ids)
        self.assertEqual(items(self.doc, 1, 'image'), [])
        self.assertIn('Text inside a shaded box', page_text(self.doc, 1))

    def test_add_and_replace_image_link_crop(self):
        info = editor.inspect(self.doc.pdfium(), 0)
        editor.add_image(self.doc, 0, Image.new('RGBA', (60, 30), (0, 120, 200, 255)), (300, 100, 360, 130), info)
        added = [item for item in items(self.doc, 0, 'image') if abs(item.box[0] - 300) < 0.5]
        self.assertEqual(len(added), 1)
        editor.replace_image(self.doc, 0, added[0], Image.new('RGB', (10, 10), 'red'), info)
        self.assertEqual(len(items(self.doc, 0, 'image')), 2)
        editor.add_link(self.doc, 0, (60, 690, 150, 705), 'https://example.com/')
        editor.add_link(self.doc, 0, (60, 620, 150, 635), 1)
        annotations = [a.get_object() for a in self.doc.writer.pages[0]['/Annots']]
        self.assertEqual([a['/Subtype'] for a in annotations], ['/Link', '/Link'])
        self.assertEqual(annotations[0]['/A']['/URI'], 'https://example.com/')
        editor.crop(self.doc, [1], (50, 300, 545, 800))
        self.assertEqual([float(v) for v in self.doc.writer.pages[1].cropbox], [50, 300, 545, 800])
        self.assertEqual(self.doc.page_sizes()[1], (495, 500))

    def test_header_footer_and_watermark(self):
        editor.header_footer(self.doc, header='Sample header', footer='Page {page} of {pages}', align='right')
        editor.watermark(self.doc, 'DRAFT 草稿')
        for index in range(2):
            text = page_text(self.doc, index)
            self.assertIn('Sample header', text)
            self.assertIn(f'Page {index + 1} of 2', text)
            self.assertIn('DRAFT', text)

    def test_rotated_page_text_stays_upright(self):
        path = self.root/'rotated.pdf'
        c = canvas.Canvas(str(path), pagesize=(400, 600))
        c.drawString(50, 500, 'Rotated source')
        c.showPage()
        c.save()
        doc = Document(path)
        doc.writer.pages[0].rotate(90)
        doc._data = None
        info = editor.inspect(doc.pdfium(), 0)
        self.assertEqual((info.rotation, info.size), (90, (600, 400)))
        x, y = info.to_user(40, 360)
        self.assertEqual(tuple(round(v) for v in info.to_display(x, y)), (40, 360))
        editor.write_text(doc, 0, [[('Upright note', Style())]], Frame(x, y, info.rotation))
        note = next(item for item in editor.inspect(doc.pdfium(), 0).items if 'Upright note' in item.text())
        self.assertEqual(note.frame.angle, 90)
        left, bottom, right, top = editor.inspect(doc.pdfium(), 0).display_box(note.box)
        self.assertGreater(right - left, top - bottom)
        doc._pdf[1].close()

    def test_layout_alignment(self):
        style = Style('Helvetica', 10)
        words = [('alpha beta gamma delta epsilon zeta eta theta iota kappa', style)]
        lines = editor.layout([words], Frame(0, 0, 0, 120, 'justify', 1.2, True))
        self.assertGreater(len(lines), 2)
        for line in lines[:-1]:
            self.assertAlmostEqual(line.pieces[-1][0] + line.pieces[-1][2], 120, delta=0.01)
        right = editor.layout([[('short', style)], [('much longer line', style)]], Frame(0, 0, 0, None, 'right'))
        self.assertAlmostEqual(right[0].pieces[-1][0] + right[0].pieces[-1][2], right[1].pieces[-1][0] + right[1].pieces[-1][2], delta=0.01)
        mixed = editor.FONTS.pieces('Total 合计', Style('Helvetica', 10))
        self.assertEqual(mixed[0][1], 'Helvetica')
        self.assertNotEqual(mixed[-1][1], 'Helvetica')


if __name__ == '__main__':
    unittest.main()
