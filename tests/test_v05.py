import sys,tempfile,unittest
from pathlib import Path
from io import BytesIO
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Document
from signatures import SignatureStore
from PIL import Image,ImageDraw
from pypdf import PdfWriter,PdfReader
import requests
from cloud import Cloud

class NewFeatures(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
  writer=PdfWriter();writer.add_blank_page(width=400,height=500);self.source=self.root/'source.pdf';writer.write(self.source)
 def tearDown(self):self.temp.cleanup()
 def test_signature_is_visible_removable_and_survives_reopen(self):
  doc=Document(self.source);before=doc.render(0).tobytes();image=Image.new('RGBA',(200,60));ImageDraw.Draw(image).line((0,45,50,10,100,48,195,10),fill=(25,40,70,255),width=5)
  token=doc.add_signature(0,image,40,100,180,54);self.assertNotEqual(doc.render(0).tobytes(),before)
  output=self.root/'signed.pdf';doc.save(output);restored=Document(output);self.assertEqual(restored.signatures(0)[0]['id'],token)
  self.assertTrue(restored.delete_signature(0,token));self.assertEqual(restored.render(0).tobytes(),before);restored.undo();self.assertEqual(len(restored.signatures(0)),1)
 def test_signature_store_survives_restart_and_deletes(self):
  store=SignatureStore(self.root/'signatures');token=store.save('Example',Image.new('RGBA',(40,20),(0,0,0,255)))
  reopened=SignatureStore(self.root/'signatures');self.assertEqual(reopened.items[0]['name'],'Example');self.assertEqual(reopened.load(token).size,(40,20));reopened.remove(token);self.assertEqual(SignatureStore(self.root/'signatures').items,[])
 def test_user_permissions_and_encryption_preservation(self):
  for algorithm in ('AES-128','AES-256'):
   writer=PdfWriter(clone_from=self.source);mask=0xfffff0c0|(1<<2)|(1<<3)|(1<<5)|(1<<8)|(1<<10)
   writer.encrypt('open','owner',permissions_flag=mask,algorithm=algorithm);source=self.root/(algorithm+'.pdf');writer.write(source)
   user=Document(source,'open');self.assertFalse(user.source_reader._simplepdf_owner);user.ensure_allowed('print')
   for action in ('print_high','copy','security'):
    with self.assertRaises(ValueError):user.ensure_allowed(action)
   user.add_text(0,'Edit allowed',30,50);output=self.root/(algorithm+'-edited.pdf');user.save(output)
   reader=PdfReader(output);self.assertTrue(reader.is_encrypted);self.assertEqual(int(reader.decrypt('open')),1);self.assertEqual(int(reader.trailer['/Encrypt']['/P']) & 0xffffffff,mask)
   self.assertEqual(int(reader.decrypt('owner')),2);owner=Document(output,'owner');owner.ensure_allowed('print_high');owner.ensure_allowed('copy')
 def test_permissions_without_open_password(self):
  doc=Document(self.source);output=self.root/'permissions-only.pdf';doc.save(output,password='',owner_password='owner',permissions=0xfffff0c0)
  reader=Document(output);self.assertFalse(reader.source_reader._simplepdf_requires_password)
  with self.assertRaises(ValueError):reader.ensure_allowed('print')
 def test_rotation_and_highlight_color(self):
  doc=Document(self.source);doc.rotate(0,-90);self.assertEqual(doc.writer.pages[0].rotation % 360,270);doc.rotate(0,180);self.assertEqual(doc.writer.pages[0].rotation % 360,90)
  doc.highlight(0,(20,20,80,40),'#74baff');color=doc.writer.pages[0]['/Annots'][0].get_object()['/C'];self.assertAlmostEqual(float(color[0]),0x74/255)
 def test_cloud_error_has_action_without_secrets(self):
  response=requests.Response();response.status_code=403;response._content=b'{"error":{"errors":[{"reason":"accessNotConfigured"}],"message":"secret access token must not be echoed"}}'
  cloud=Cloud.__new__(Cloud)
  with self.assertRaises(ValueError) as result:cloud._check(response)
  self.assertIn('Drive API',str(result.exception));self.assertNotIn('secret',str(result.exception))
if __name__=='__main__':unittest.main()

