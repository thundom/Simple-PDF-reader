"""Certificate signatures and Office conversion.

Certificates, PDFs and preferences are all generated in temporary folders; no
network, real certificate store entry or Office program is used.
"""
import logging
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import cert_sign
import core
import i18n
from core import Document
from PIL import Image,ImageDraw
from pypdf import PdfReader,PdfWriter
from reportlab.pdfgen import canvas

logging.disable(logging.CRITICAL)


def make_pdf(path,pages=2):
    c=canvas.Canvas(str(path),pagesize=(595,842))
    for number in range(pages):c.drawString(72,760,f'Agreement page {number+1}');c.showPage()
    c.save();return Path(path)


class CertificateSignatures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.dir=Path(cls.temp.name)
        cls.pfx=cert_sign.create_identity(cls.dir/'me.pfx','pw-1','张伟 Test','a@example.com','Example Org')
        cls.signer,cls.name=cert_sign.load_identity(cls.pfx,'pw-1')
        cls.plain=make_pdf(cls.dir/'plain.pdf')
        cls.signed=cls.dir/'signed.pdf'
        ink=Image.new('RGBA',(400,150),(0,0,0,0));ImageDraw.Draw(ink).line([(10,100),(120,30),(380,40)],fill='#172844',width=6)
        cert_sign.sign(cls.plain.read_bytes(),cls.signed,cls.signer,0,(300,80,510,144),['数字签名：'+cls.name,'日期：2026-12-12 10:00'],ink,reason='同意')
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_identity_needs_its_password_and_carries_the_name(self):
        self.assertEqual(self.name,'张伟 Test')
        for wrong in ('','nope'):
            with self.assertRaises(ValueError):cert_sign.load_identity(self.pfx,wrong)
        with self.assertRaises(ValueError):cert_sign.load_identity(self.plain,'pw-1')
        with self.assertRaises(ValueError):cert_sign.create_identity(self.dir/'x.pfx','','Name')
        with self.assertRaises(ValueError):cert_sign.create_identity(self.dir/'x.pfx','pw','  ')
        self.assertFalse((self.dir/'x.pfx').exists())

    def test_signature_is_valid_and_reports_signer_reason_and_trust(self):
        report=cert_sign.report(self.signed.read_bytes())
        self.assertEqual(len(report),1)
        self.assertEqual((report[0]['state'],report[0]['signer'],report[0]['reason'],report[0]['trusted']),('valid','张伟 Test','同意',False))
        self.assertIsNotNone(report[0]['time'])
        self.assertEqual(cert_sign.report(self.plain.read_bytes()),[])
        self.assertEqual(len(PdfReader(self.signed).pages),2)

    def test_changing_the_file_makes_the_signature_invalid(self):
        data=self.signed.read_bytes();bad=bytearray(data);bad[data.index(b'stream')+12]^=1
        self.assertEqual([item['state'] for item in cert_sign.report(bytes(bad))],['invalid'])
        writer=PdfWriter(clone_from=BytesIO(data));out=BytesIO();writer.write(out)
        self.assertEqual([item['state'] for item in cert_sign.report(out.getvalue())],['invalid'])

    def test_second_signature_keeps_the_first_one_valid(self):
        target=self.dir/'twice.pdf'
        name=cert_sign.sign(self.signed.read_bytes(),target,self.signer,1,(72,80,282,144),['Digitally signed by '+self.name])
        self.assertEqual(name,'Signature2')
        self.assertEqual([(item['field'],item['state']) for item in cert_sign.report(target.read_bytes())],[('Signature1','changed'),('Signature2','valid')])

    def test_encrypted_file_stays_encrypted_when_signed(self):
        writer=PdfWriter(clone_from=str(self.plain));writer.encrypt('open',owner_password='own',algorithm='AES-256')
        source=self.dir/'locked.pdf'
        with open(source,'wb') as out:writer.write(out)
        target=self.dir/'locked-signed.pdf'
        cert_sign.sign(source.read_bytes(),target,self.signer,0,(300,80,510,144),['x'],password='open')
        self.assertTrue(PdfReader(target).is_encrypted)
        self.assertEqual([item['state'] for item in cert_sign.report(target.read_bytes(),'open')],['valid'])

    def test_document_counts_signatures_and_draws_them(self):
        self.assertEqual(Document(self.plain).digital_signatures,0)
        document=Document(self.signed)
        self.assertEqual(document.digital_signatures,1)
        # Unchanged: the bytes to sign are the file itself, so an added signature keeps the first one valid.
        self.assertEqual(document.signing_data(),self.signed.read_bytes())
        picture=document.render(0,1).convert('L').crop((300,842-144,510,842-80))
        self.assertLess(picture.getextrema()[0],120)
        empty=Document(self.plain).render(0,1).convert('L').crop((300,842-144,510,842-80))
        self.assertGreater(empty.getextrema()[0],240)
        # Changed: the current state is serialized instead, and the unsaved flag is left as it was.
        document.rotate(1,90);self.assertTrue(document.dirty)
        self.assertNotEqual(document.signing_data(),self.signed.read_bytes());self.assertTrue(document.dirty)

    def test_signing_strings_are_translated(self):
        import ast
        tree=ast.parse((ROOT/'cert_sign_ui.py').read_text('utf-8'))
        texts={node.args[0].value for node in ast.walk(tree) if isinstance(node,ast.Call) and getattr(node.func,'id','')=='tr' and node.args and isinstance(node.args[0],ast.Constant)}
        import cert_sign_ui
        texts|=set(cert_sign_ui.STATES.values())|{'姓名','电子邮件（可选）','组织（可选）','证书密码','确认证书密码','无法打开证书文件；请检查文件和密码','证书不在有效期内','无法为这个加密文件签名；请先去掉加密','请填写姓名','请为证书设置密码'}
        self.assertEqual(sorted(text for text in texts if text not in i18n.CATALOG),[])


class OfficeConversion(unittest.TestCase):
    def test_office_is_used_first_then_libreoffice_then_a_clear_message(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'letter.docx';source.write_bytes(b'x');target=Path(folder)/'letter.pdf'
            def fake(command,**options):
                Path(options['env']['SPR_TARGET']).write_bytes(b'%PDF-1.4 from word')
                self.assertEqual(options['env']['SPR_SOURCE'],str(source.resolve()))
                self.assertNotIn(str(source),' '.join(command))
            with patch.object(core,'office_program',return_value='Word.Application'),patch('core.subprocess.run',side_effect=fake) as run:
                core.convert_to_pdf(source,target)
            self.assertEqual(run.call_count,1);self.assertEqual(target.read_bytes(),b'%PDF-1.4 from word')
            target.unlink()
            # Office absent and no LibreOffice either.
            with patch.object(core,'office_program',return_value=None),patch('core.shutil.which',return_value=None),patch('core.Path.is_file',return_value=False):
                with self.assertRaises(ValueError) as caught:core.convert_to_pdf(source,target)
            self.assertIn('Microsoft Office',str(caught.exception));self.assertIn(str(caught.exception),i18n.CATALOG)
            # Office present but it produced nothing: fall through rather than report success.
            with patch.object(core,'office_program',return_value='Word.Application'),patch('core.subprocess.run'):
                self.assertFalse(core.office_convert(source,target))
            self.assertFalse(target.exists())

    def test_each_office_format_has_one_program(self):
        seen=[suffix for suffixes,_ in core.OFFICE.values() for suffix in suffixes]
        self.assertEqual(len(seen),len(set(seen)))
        for suffix in ('.doc','.docx','.xls','.xlsx','.ppt','.pptx','.rtf'):self.assertIn(suffix,seen)


if __name__=='__main__':unittest.main()
