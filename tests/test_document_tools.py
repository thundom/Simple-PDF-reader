import unittest,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from reportlab.pdfgen import canvas
from pypdf import PdfReader
from pypdf.generic import ContentStream,NameObject
from core import Document
from document_tools import add_ocr_layer,characters,select_characters,remove_watermarks

class DocumentToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.path=self.root/'scan.pdf';Image.new('RGB',(600,800),'white').save(self.path,'PDF')
    def tearDown(self):self.temp.cleanup()
    def test_ocr_layer_is_invisible_selectable_persistent_and_undoable(self):
        doc=Document(self.path);before=doc.render(0).tobytes()
        self.assertEqual(add_ocr_layer(doc,0,[dict(text='Simple',x=60,y=70,width=90,height=20)],(600,800),'en-US'),1)
        self.assertEqual(doc.render(0).tobytes(),before)
        values=characters(doc,0);self.assertEqual(''.join(v[0] for v in values),'Simple')
        self.assertEqual(len(select_characters(values,(0,0,600,800))),6)
        saved=self.root/'searchable.pdf';doc.save(saved);self.assertIn('Simple',PdfReader(saved).pages[0].extract_text())
        doc.highlight_rects(0,[v[1] for v in values]);self.assertEqual(len(doc.writer.pages[0]['/Annots']),1)
        doc.undo();self.assertFalse(doc.writer.pages[0].get('/Annots'));self.assertIn('Simple',doc.writer.pages[0].extract_text())
    def test_removes_only_exact_watermark_text_and_tagged_watermarks(self):
        path=self.root/'marked.pdf';c=canvas.Canvas(str(path));c.drawString(30,700,'Keep body');c.drawString(30,650,'DRAFT');c.save();doc=Document(path)
        page=doc.writer.pages[0];data=page.get_contents().get_data()+b'\n/Artifact <</Subtype /Watermark>> BDC\nBT /F1 12 Tf 30 600 Td (Tagged) Tj ET\nEMC\n'
        from pypdf.generic import DecodedStreamObject
        stream=DecodedStreamObject();stream.set_data(data);page.replace_contents(stream)
        self.assertEqual(remove_watermarks(doc,[0],'DRAFT',True),2)
        text=page.extract_text();self.assertIn('Keep body',text);self.assertNotIn('DRAFT',text);self.assertNotIn('Tagged',text)
        doc.undo();self.assertIn('DRAFT',doc.writer.pages[0].extract_text())
    def test_decryption_requires_owner_password_and_output_is_unencrypted(self):
        doc=Document(self.path);encrypted=self.root/'locked.pdf';doc.save(encrypted,password='open',owner_password='owner')
        user=Document(encrypted,'open')
        with self.assertRaises(ValueError):user.ensure_allowed('security')
        owner=Document(encrypted,'owner');owner.ensure_allowed('security');target=self.root/'unlocked.pdf';owner.save(target);self.assertFalse(PdfReader(target).is_encrypted)
    def test_indirect_annotation_arrays_are_preserved(self):
        from pypdf.generic import ArrayObject
        doc=Document(self.path);doc.comment(0,'Keep comment',20,20);page=doc.writer.pages[0]
        page[NameObject('/Annots')]=doc.writer._add_object(ArrayObject(page['/Annots']))
        self.assertEqual(remove_watermarks(doc,[0],'',True),0)
        self.assertEqual(len(page['/Annots']),1)

if __name__=='__main__':unittest.main()
