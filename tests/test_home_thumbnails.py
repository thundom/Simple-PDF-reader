"""First-page content, changed-file cache identity and bounded worker lifetime."""
from pathlib import Path
import sys,tempfile,threading,unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reportlab.pdfgen import canvas
from pypdf import PdfReader,PdfWriter
from PIL import Image
from home_thumbnails import HomeThumbnails,load_thumbnail


class HomeThumbnailTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.directory=Path(self.temp.name)
        self.pdf=self.directory/'pages.pdf';self.cache=self.directory/'thumbnails'
        self.make_pdf(self.pdf,(1,0,0),pagesize=(200,400))

    def tearDown(self):self.temp.cleanup()

    def make_pdf(self,path,color,pagesize):
        pdf=canvas.Canvas(str(path),pagesize=pagesize)
        for value in (color,(0,0,1)):
            pdf.setFillColorRGB(*value);pdf.rect(0,0,*pagesize,fill=1,stroke=0);pdf.showPage()
        pdf.save()

    def test_first_page_aspect_ratio_and_disk_cache_invalidation(self):
        image=load_thumbnail(self.pdf,self.cache)
        self.assertEqual(image.size,(54,108));self.assertEqual(image.getpixel((20,30)),(255,0,0))
        self.assertEqual(len(list(self.cache.glob('*.png'))),1)
        with patch('home_thumbnails.pdfium.PdfDocument',side_effect=AssertionError('cached preview should not render')):
            cached=load_thumbnail(self.pdf,self.cache)
        self.assertEqual(cached.tobytes(),image.tobytes())
        self.make_pdf(self.pdf,(0,1,0),pagesize=(400,200))
        changed=load_thumbnail(self.pdf,self.cache)
        self.assertEqual(changed.size,(88,44));self.assertEqual(changed.getpixel((20,20)),(0,255,0))
        self.assertEqual(len(list(self.cache.glob('*.png'))),2)

    def test_missing_unreadable_and_password_protected_use_placeholder(self):
        self.assertIsNone(load_thumbnail(self.directory/'missing.pdf',self.cache))
        invalid=self.directory/'invalid.pdf';invalid.write_bytes(b'not a PDF')
        self.assertIsNone(load_thumbnail(invalid,self.cache))
        writer=PdfWriter();writer.append(PdfReader(self.pdf));writer.encrypt('required-password')
        protected=self.directory/'locked.pdf';writer.write(protected)
        self.assertIsNone(load_thumbnail(protected,self.cache))

    def test_queue_is_bounded_deduplicated_and_closed(self):
        entered=threading.Event();release=threading.Event()
        def slow(*args):
            entered.set();release.wait(5);return Image.new('RGB',(54,108),'red')
        with patch('home_thumbnails.load_thumbnail',side_effect=slow):
            service=HomeThumbnails(self.directory,max_pending=2)
            try:
                first=service.submit(self.pdf);self.assertTrue(entered.wait(2))
                self.assertIs(first,service.submit(self.pdf))
                second=service.submit(self.directory/'second.pdf')
                excess=service.submit(self.directory/'third.pdf')
                self.assertTrue(excess.done());self.assertIsNone(excess.result())
                service.close();self.assertTrue(second.cancelled())
                closed=service.submit(self.pdf);self.assertTrue(closed.done());self.assertIsNone(closed.result())
                release.set();self.assertEqual(first.result(timeout=3).size,(54,108))
            finally:
                release.set();service.close()


if __name__=='__main__':unittest.main()
