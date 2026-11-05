"""Personal cloud state transfers contain JSON only and preserve PDF identity."""
import copy
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pypdf import PdfWriter,PdfReader
from core import Document
from cloud import Cloud
from cloud_state import capture_state,apply_state,validate_state,encode_state,decode_state,content_fingerprint
from library import make_bundle

class MemoryDrive:
    def __init__(self):self.files={};self.media={};self.calls=[];self.clock=0
    def request(self,method,url,**kwargs):
        self.calls.append((method,url,kwargs));response=Mock()
        if method=='GET':
            if kwargs.get('params',{}).get('alt')=='media':response.content=self.media[url.rsplit('/',1)[-1]]
            elif url.endswith('/files'):response.json.return_value={'files':copy.deepcopy(list(self.files.values()))}
            else:response.json.return_value=copy.deepcopy(self.files[url.rsplit('/',1)[-1]])
            return response
        self.clock+=1
        boundary=kwargs['content_type'].split('boundary=',1)[1].encode()
        raw=kwargs['data'];raw=raw.read() if hasattr(raw,'read') else raw
        parts=raw.split(b'--'+boundary)
        metadata=json.loads(parts[1].split(b'\r\n\r\n',1)[1].rstrip(b'\r\n'))
        media=parts[2].split(b'\r\n\r\n',1)[1][:-2]
        identity=url.rsplit('/',1)[-1] if method=='PATCH' else 'fixture-'+str(self.clock)
        previous=self.files.get(identity,{})
        properties={**previous.get('appProperties',{}),**metadata.get('appProperties',{})}
        value={**previous,**metadata,'id':identity,'appProperties':properties,'modifiedTime':f'2026-10-11T00:00:{self.clock:02d}Z'}
        self.files[identity]=value;self.media[identity]=media
        response.json.return_value=copy.deepcopy(value);return response

class CloudStateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.directory=Path(self.temp.name);self.path=self.directory/'fixture.pdf'
        writer=PdfWriter()
        for _ in range(3):writer.add_blank_page(width=400,height=500)
        writer.write(self.path);self.doc=Document(self.path)
        self.client=Cloud.__new__(Cloud);self.client.folder_name='simple PDF library';self.client.provider='Google Drive'
        self.drive=MemoryDrive();self.client._request=self.drive.request;self.client._folder=lambda create=False:'fixture-folder'
    def tearDown(self):self.temp.cleanup()
    def state(self,page=1):return capture_state(self.doc,page,1.25,'连续滚动',.4)
    def upload(self,page=0,item=None):
        key,data=make_bundle(self.path,page,1)
        return self.client.upload(key,self.path.name,data,item=item)
    def add_outline(self):
        self.doc.checkpoint();parent=self.doc.writer.add_outline_item('Chapter 中文',0)
        self.doc.writer.add_outline_item('Section 日本語',2,parent=parent)

    def test_nested_outline_json_roundtrip_apply_and_undo(self):
        self.add_outline();state=decode_state(encode_state(self.state()))
        target=Document(self.path);reading=apply_state(target,state)
        self.assertEqual(reading,{'page':1,'zoom':1.25,'view':'连续滚动','offset':.4})
        self.assertEqual(capture_state(target,1,1.25,'连续滚动',.4),state)
        self.assertTrue(target.dirty);self.assertEqual(len(target.history),1)
        apply_state(target,state);self.assertEqual(len(target.history),1)
        target.undo();self.assertEqual(capture_state(target,0,1,'单页')['bookmarks'],[])

    def test_apply_requires_permission_and_does_not_save_or_decrypt(self):
        self.add_outline();state=self.state();protected=self.directory/'protected.pdf'
        writer=PdfWriter(clone_from=self.path);writer.encrypt('open',owner_password='owner',permissions_flag=0,algorithm='AES-256');writer.write(protected)
        restricted=Document(protected,'open');before=restricted.data();disk=protected.read_bytes()
        with self.assertRaises(ValueError):apply_state(restricted,state)
        self.assertEqual(restricted.data(),before);self.assertFalse(restricted.dirty);self.assertEqual(restricted.history,[])
        owner=Document(protected,'owner');apply_state(owner,state)
        self.assertEqual(protected.read_bytes(),disk)
        owner.save(protected,preserve_original_security=True);reader=PdfReader(protected)
        self.assertTrue(reader.is_encrypted);self.assertTrue(reader.decrypt('open'));self.assertEqual(reader.outline[0].title,'Chapter 中文')

    def test_state_validation_rejects_invalid_pages_depth_and_json(self):
        for mutate in (lambda s:s.pop('bookmarks'),lambda s:s.update(version=True),lambda s:s.update(view=[]),lambda s:s.update(page=3),lambda s:s.update(zoom=float('nan')),
                       lambda s:s.update(offset=2),lambda s:s.update(page=True),
                       lambda s:s.update(bookmarks=[{'title':'Bad','page':10}])):
            state=self.state();mutate(state)
            with self.assertRaises(ValueError):validate_state(state)
        state=self.state();node={'title':'Deep','page':0,'children':[]};state['bookmarks']=[node]
        for _ in range(32):child={'title':'Deeper','page':0,'children':[]};node['children']=[child];node=child
        with self.assertRaises(ValueError):encode_state(state)
        with self.assertRaises(ValueError):decode_state(b'not JSON')
        with self.assertRaises(ValueError):decode_state(b' '*(1024*1024+1))
        with self.assertRaises(ValueError):validate_state(self.state(),page_count=2)

    def test_state_drops_untrusted_actions_without_copying_pdf_bytes(self):
        state=self.state();state['bookmarks']=[{'title':'Plain title','page':0,'children':[],
                                               'action':{'/S':'/JavaScript','/JS':'unsafe'},'pdf_bytes':'not used'}]
        encoded=encode_state(state)
        self.assertNotIn(b'JavaScript',encoded);self.assertNotIn(b'pdf_bytes',encoded);self.assertNotIn(b'%PDF',encoded)

    def test_content_fingerprint_ignores_outline_changes_and_reopen(self):
        before=content_fingerprint(self.doc);self.add_outline();self.assertEqual(content_fingerprint(self.doc),before)
        self.doc.save(self.path);self.assertEqual(content_fingerprint(Document(self.path)),before)
        self.doc.undo();self.assertEqual(content_fingerprint(self.doc),before)
        protected=self.directory/'protected.pdf';self.doc.save(protected,password='open',owner_password='owner')
        encrypted=Document(protected,'owner');original=content_fingerprint(encrypted)
        encrypted.checkpoint();encrypted.writer.add_outline_item('Encrypted bookmark',1)
        self.assertEqual(content_fingerprint(encrypted),original)
        encrypted.save(protected,preserve_original_security=True)
        self.assertEqual(content_fingerprint(Document(protected,'owner')),original)

    def test_content_fingerprint_detects_body_annotations_forms_and_metadata(self):
        from PIL import Image
        from reportlab.pdfgen import canvas
        original=content_fingerprint(Document(self.path))
        operations=[lambda d:d.comment(0,'Annotation',30,200),lambda d:d.add_text(0,'Body',30,200,font='Helvetica'),
                    lambda d:d.writer.pages[0].rotate(90),lambda d:d.writer.add_metadata({'/Title':'New metadata'}),
                    lambda d:d.add_signature(0,Image.new('RGBA',(40,15),'black'),40,100,40,15)]
        for operation in operations:
            document=Document(self.path);document.checkpoint();operation(document)
            self.assertNotEqual(content_fingerprint(document),original)
        form=self.directory/'form.pdf';drawing=canvas.Canvas(str(form));drawing.acroForm.textfield(name='answer',value='before',x=50,y=400);drawing.showPage();drawing.save()
        document=Document(form);original=content_fingerprint(document);document.fill_form({'answer':'after'})
        self.assertNotEqual(content_fingerprint(document),original)

    def test_state_upload_is_json_only_and_merges_with_stable_pdf_id(self):
        book=self.upload();book['page_count']=3;self.add_outline();progress=[]
        updated=self.client.sync_state(book,self.state(2),progress=lambda sent,total:progress.append((sent,total)))
        state_id=updated['state_id'];payload=self.drive.media[state_id]
        self.assertEqual(json.loads(payload)['page'],2);self.assertNotIn(self.path.read_bytes(),payload)
        self.assertEqual(self.drive.files[state_id]['mimeType'],'application/json')
        self.assertEqual(self.drive.files[state_id]['appProperties']['bookId'],book['id'])
        self.assertEqual(progress[-1][0],progress[-1][1])
        listed=self.client.books();self.assertEqual(len(listed),1);self.assertEqual(listed[0]['id'],book['id'])
        self.assertEqual(listed[0]['saved_page'],3);self.assertEqual(listed[0]['state_id'],state_id)
        restored=self.client.download_state(listed[0]);self.assertEqual(restored['bookmarks'][0]['title'],'Chapter 中文')
        second=self.client.sync_state(listed[0],self.state(1));self.assertEqual(second['state_id'],state_id)
        self.assertEqual(self.drive.calls[-1][0],'PATCH')

    def test_full_pdf_update_reuses_id_and_invalidates_old_sidecar(self):
        book=self.upload();book['page_count']=3;state=self.client.sync_state(book,self.state(2))
        old_id=book['id'];self.doc.comment(0,'New body annotation',30,200);self.doc.save(self.path)
        updated=self.upload(page=0,item=book)
        self.assertEqual(updated['id'],old_id);self.assertNotEqual(updated['sha256'],book['sha256'])
        self.assertEqual(self.drive.calls[-1][0],'PATCH');self.assertEqual(len(self.client.books()),1)
        current=self.client.books()[0];self.assertEqual(current['saved_page'],1);self.assertNotIn('state_id',current)
        self.assertIsNone(self.client.download_state(current));self.assertIn(state['state_id'],self.drive.files)

    def test_full_same_pdf_newer_progress_supersedes_sidecar(self):
        book=self.upload();book['page_count']=3;old_state=self.client.sync_state(book,self.state(2))
        refreshed=self.upload(page=1,item=book);self.assertEqual(refreshed['sha256'],book['sha256'])
        current=self.client.books()[0];self.assertEqual(current['saved_page'],2);self.assertNotIn('state_id',current)
        self.assertIsNone(self.client.download_state(old_state))

    def test_explicit_new_save_as_keeps_equal_byte_books_independent(self):
        self.doc.save(self.path)
        original=self.upload(page=0)
        original_metadata=copy.deepcopy(self.drive.files[original['id']])
        original_media=self.drive.media[original['id']]
        destination=self.directory/'Independent Save As.pdf'
        self.doc.save(destination)
        self.assertEqual(destination.read_bytes(),self.path.read_bytes())
        key,data=make_bundle(destination,2,1)
        saved_as=self.client.upload(key,destination.name,data,item={})
        self.assertNotEqual(saved_as['id'],original['id'])
        self.assertEqual(self.drive.calls[-1][0],'POST')
        self.assertEqual(self.drive.files[original['id']],original_metadata)
        self.assertEqual(self.drive.media[original['id']],original_media)
        listed={book['id']:book for book in self.client.books()}
        self.assertEqual(len(listed),2)
        self.assertEqual(listed[original['id']]['name'],self.path.name)
        self.assertEqual(listed[original['id']]['saved_page'],1)
        self.assertEqual(listed[saved_as['id']]['name'],destination.name)
        self.assertEqual(listed[saved_as['id']]['saved_page'],3)

    def test_omitted_identity_preserves_legacy_hash_matching(self):
        original=self.upload(page=0)
        repeated=self.upload(page=2)
        self.assertEqual(repeated['id'],original['id'])
        self.assertEqual(self.drive.calls[-1][0],'PATCH')
        self.assertEqual(len(self.client.books()),1)
        self.assertEqual(self.client.books()[0]['saved_page'],3)

    def test_legacy_zip_remains_readable_without_state_download(self):
        book=self.upload();self.drive.files[book['id']]['appProperties']={}
        current=self.client.books()[0];self.assertEqual(current['sha256'],book['sha256']);self.assertIsNone(self.client.download_state(current))
        self.assertFalse(any(kwargs.get('params',{}).get('alt')=='media' for _,_,kwargs in self.drive.calls))

    def test_wrong_sidecar_base_and_page_count_do_not_transfer(self):
        book=self.upload();book['page_count']=2;count=len(self.drive.calls)
        with self.assertRaises(ValueError):self.client.sync_state(book,self.state())
        self.assertEqual(len(self.drive.calls),count)
        book['page_count']=3;updated=self.client.sync_state(book,self.state())
        payload=json.loads(self.drive.media[updated['state_id']]);payload['base_sha256']='f'*64
        self.drive.media[updated['state_id']]=json.dumps(payload).encode()
        self.assertIsNone(self.client.download_state(updated))

    def test_metadata_sync_refuses_remote_pdf_changed_on_another_device(self):
        book=self.upload();book['page_count']=3
        self.drive.files[book['id']]['appProperties']['documentSha256']='f'*64
        before=len(self.drive.calls)
        with self.assertRaisesRegex(ValueError,'PDF'):self.client.sync_state(book,self.state())
        calls=self.drive.calls[before:];self.assertEqual(len(calls),1);self.assertEqual(calls[0][0],'GET')
        self.assertEqual(len(self.drive.files),1)

if __name__=='__main__':unittest.main()
