"""Close-time synchronization must never silently discard an open book."""
import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,desktop_features,i18n
from library import Library
from pypdf import PdfWriter,PdfReader
from tkinter import ttk

class CloseSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.directory=Path(self.temp.name)
        self.patches=[patch('app.Library',side_effect=lambda:Library(self.directory)),patch.object(desktop_features,'DATA_DIR',self.directory),patch.object(i18n,'DATA_DIR',self.directory),patch.object(i18n,'language','en'),patch.object(sys,'argv',['app.py'])]
        for p in self.patches:p.start()
        writer=PdfWriter();writer.add_blank_page(width=400,height=500);self.path=self.directory/'book.pdf';writer.write(self.path)
        self.w=app.App();self.w.withdraw();self.w.open(str(self.path));self.key=self.w.active_tab;self.w.note_cloud_synced(self.path,'simple PDF library')
    def tearDown(self):
        if self.w.winfo_exists():self.w.cancel_render_jobs();self.w.destroy()
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()
    def prompt(self):return next(x for x in self.w.winfo_children() if isinstance(x,app.tk.Toplevel) and x.title()=='Update cloud reading progress')
    def button(self,text):
        def walk(w):
            for child in w.winfo_children():yield child;yield from walk(child)
        return next(x for x in walk(self.prompt()) if isinstance(x,ttk.Button) and x.cget('text')==text)
    def test_cloud_cache_tab_origin_delete_and_transfer_progress(self):
        from library import make_bundle
        from cloud import Cloud,ProgressBody
        key,data=make_bundle(self.path,0,1);item={'id':'test-id','key':key+'.spr.zip','name':'book.pdf'}
        first,state=self.w.restore_cloud_copy(data,item,'simple PDF library');second,_=self.w.restore_cloud_copy(data,item,'simple PDF library');self.assertNotEqual(first,second);self.assertEqual(first.read_bytes(),self.path.read_bytes())
        self.assertEqual(self.w.tab_origin(first)[0],'☁ ');self.w.forget_cloud_item(item,'simple PDF library');self.assertTrue(first.exists());self.assertNotIn(str(first.resolve()),self.w.preferences['synced_files'])
        client=Cloud.__new__(Cloud)
        with patch.object(client,'_request') as request:client.delete(item);self.assertEqual(request.call_args.args[0],'DELETE');self.assertTrue(request.call_args.args[1].endswith('/test-id'))
        values=[];body=ProgressBody(b'12345678',lambda sent,total:values.append((sent,total)));self.assertEqual(body.read(3),b'123');body.read();self.assertEqual(values,[(0,8),(3,8),(8,8)])
        bar=ttk.Progressbar(self.w);label=app.tk.StringVar();self.w.begin_transfer(bar,label);self.w.transfer_events.put((4,8));self.w.poll_transfer_progress();self.assertEqual(float(bar.cget('value')),50);self.w.finish_transfer();self.assertEqual(float(bar.cget('value')),100);self.assertIn('confirmed',label.get())

    def test_cloud_location_survives_save_star_remove_recent_and_reopen(self):
        from library import make_bundle
        key,data=make_bundle(self.path,0,1);item={'id':'fake-cloud-id','key':key+'.spr.zip','name':self.path.name}
        cached,state=self.w.restore_cloud_copy(data,item,'simple PDF library')
        self.w.open(str(cached));self.w.doc.comment(0,'Cached edit',30,300);self.w.save()
        self.w.library.set_starred(cached,True);self.w.library.remove_recent(cached)
        self.assertTrue(cached.exists());self.assertEqual(self.w.record_location(cached),'Google Drive')
        self.assertEqual(self.w.record_location(self.path),str(self.path))
        self.assertEqual(self.w.record_location(str(cached).upper()),'Google Drive')
        self.assertNotIn(str(cached),self.w.tab_origin(cached)[1])
        self.w.destroy();self.w=app.App();self.w.withdraw();self.w.open(str(cached))
        self.assertTrue(self.w.library.is_starred(cached));self.assertEqual(self.w.record_location(cached),'Google Drive')
        self.assertEqual(self.w.cloud_source(cached)['id'],'fake-cloud-id');self.assertEqual(self.w.tab_origin(cached)[0],'☁ ')
        self.assertEqual(self.w.doc.writer.pages[0]['/Annots'][0].get_object()['/Contents'],'Cached edit')
        self.assertEqual(self.w.record_location(self.path),str(self.path))

    def test_home_recent_and_starred_use_provider_location_and_tab_cloud_icon(self):
        from library import make_bundle
        key,data=make_bundle(self.path,0,1);item={'id':'fake-cloud-id','key':key+'.spr.zip','name':self.path.name}
        cached,state=self.w.restore_cloud_copy(data,item,'simple PDF library')
        self.w.open(str(cached));self.w.library.set_starred(cached,True);self.w.refresh_tabs()
        icons=[child for frame in self.w.tab_content.winfo_children() for child in frame.winfo_children() if getattr(child,'_origin_icon',False)]
        self.assertEqual(len(icons),1);self.assertTrue(icons[0].cget('image'))
        labels=[child.cget('text') for child in icons[0].master.winfo_children() if isinstance(child,app.tk.Button) and child.cget('text') not in ('','×')]
        self.assertEqual(labels,[cached.name]);self.assertTrue(cached.exists())
        self.w.show_home();view=self.w.home_frame._library_view
        for choice in ('recent','starred'):
            view.choose_view(choice)
            index=next(index for index,record in enumerate(view.items) if record['path']==str(cached.resolve()))
            location=view.table.item(str(index),'values')[-1]
            self.assertEqual(location,'Google Drive');self.assertNotIn('cloud-cache',location)
        self.assertEqual(self.w.record_location(self.path),str(self.path));self.assertTrue(cached.exists())
    def test_cancel_and_no_sync_are_distinct(self):
        self.w.close_tab(self.key);self.button('Cancel, keep open').invoke();self.assertIn(self.key,self.w.sessions)
        self.w.close_tab(self.key);self.button('Close without syncing').invoke();self.assertNotIn(self.key,self.w.sessions)
    def test_failed_upload_keeps_book_open_and_can_retry(self):
        self.w.close_tab(self.key);client=Mock();client.upload.side_effect=ValueError('test upload failure')
        with patch('private_sync.Cloud',return_value=client),patch.object(self.w,'background',side_effect=lambda task,done:done(task())),patch('private_sync.messagebox.showerror') as error:
            self.button('Sync and close').invoke();self.assertIn('test upload failure',self.w.cloud_status_var.get())
        self.assertIn(self.key,self.w.sessions);self.assertEqual(str(self.button('Sync and close').cget('state')),'normal')
    def test_success_upload_closes_and_preserves_selected_folder(self):
        self.w.close_tab(self.key);client=Mock()
        with patch('private_sync.Cloud',return_value=client) as create,patch.object(self.w,'background',side_effect=lambda task,done:done(task())):
            self.button('Sync and close').invoke();create.assert_called_once_with('Google Drive','simple PDF library')
        self.assertNotIn(self.key,self.w.sessions);self.assertTrue(client.upload.called)
    def test_cancel_pending_upload_does_not_close_after_success(self):
        pending=[];self.w.close_tab(self.key)
        with patch.object(self.w,'background',side_effect=lambda task,done:pending.append(done)):self.button('Sync and close').invoke()
        self.button('Cancel, keep open').invoke();pending[0]({});self.assertIn(self.key,self.w.sessions)
    def test_cancel_application_exit_preserves_workspace(self):
        self.w.close();self.button('Cancel, keep open').invoke();self.assertTrue(self.w.winfo_exists());self.assertIn(self.key,self.w.sessions)
    def test_refresh_recognizes_older_synced_local_books(self):
        self.w.preferences['synced_files']={};key=next(iter(self.w.library.books));self.w.reconcile_cloud_books([{'key':key+'.spr.zip'}],'old library')
        self.assertEqual(self.w.sync_record(self.key)['folder'],'old library')

    def test_upload_snapshot_saves_bookmarks_edits_and_current_page(self):
        from io import BytesIO
        import json,zipfile
        from PIL import Image
        doc=self.w.doc;doc.checkpoint();doc.writer.add_blank_page(width=400,height=500);doc.writer.add_blank_page(width=400,height=500)
        doc.writer.add_outline_item('Saved chapter',2);doc.writer.add_metadata({'/Title':'Edited title'})
        doc.add_text(0,'Saved text',30,400,font='Helvetica')
        doc.comment(0,'Saved comment',30,300)
        for kind in ('marker','line','rectangle'):doc.draw_shape(0,[(50,100),(150,150)],kind,'#ffdf32',8)
        doc.add_signature(0,Image.new('RGBA',(40,15),'black'),200,100,40,15)
        self.w.refresh();self.w.goto_index(2);self.w.cancel_render_jobs()
        self.assertTrue(doc.dirty);self.assertEqual(len(PdfReader(self.path).pages),1)
        with patch.object(self.w,'save',wraps=self.w.save) as save:payload=self.w.prepare_cloud_upload();save.assert_called_once()
        self.assertFalse(doc.dirty)
        with zipfile.ZipFile(BytesIO(payload['data'])) as archive:
            manifest=json.loads(archive.read('progress.json'));reader=PdfReader(BytesIO(archive.read('book.pdf')))
        self.assertEqual(manifest['page'],2);self.assertEqual(payload['page_count'],3)
        self.assertEqual(len(reader.pages),3);self.assertEqual(reader.outline[0].title,'Saved chapter')
        self.assertEqual(reader.metadata.title,'Edited title');self.assertIn('Saved text',reader.pages[0].extract_text())
        types={str(item.get_object()['/Subtype']) for item in reader.pages[0]['/Annots']}
        self.assertEqual(types,{'/Text','/Ink','/Line','/Square','/Stamp'})

    def test_save_failure_cancels_bundle_before_networking(self):
        self.w.doc.comment(0,'Unsaved',30,300)
        with patch.object(self.w,'save',side_effect=PermissionError('Read only')),patch('private_sync.make_bundle') as bundle:
            with self.assertRaises(PermissionError):self.w.prepare_cloud_upload()
        self.assertTrue(self.w.doc.dirty);bundle.assert_not_called();self.assertFalse(self.w.cloud_busy)

    def test_upload_snapshot_preserves_password_protection(self):
        from io import BytesIO
        import zipfile
        encrypted=self.directory/'protected.pdf'
        self.w.doc.save(encrypted,password='open-password',owner_password='owner-password')
        with patch('app.simpledialog.askstring',return_value='owner-password'):self.w.open(str(encrypted))
        self.w.doc.comment(0,'Protected edit',30,300)
        payload=self.w.prepare_cloud_upload()
        with zipfile.ZipFile(BytesIO(payload['data'])) as archive:reader=PdfReader(BytesIO(archive.read('book.pdf')))
        self.assertTrue(reader.is_encrypted);self.assertTrue(reader.decrypt('open-password'))
        self.assertEqual(reader.pages[0]['/Annots'][0].get_object()['/Contents'],'Protected edit')

    def test_close_upload_saves_inactive_document_before_bundle(self):
        from io import BytesIO
        import zipfile
        first_doc=self.w.doc;first_doc.checkpoint();first_doc.writer.add_outline_item('Inactive chapter',0)
        other=self.directory/'other.pdf';writer=PdfWriter();writer.add_blank_page(width=400,height=500);writer.write(other)
        self.w.open(str(other));self.assertIsNot(self.w.doc,first_doc)
        self.w.sync_before_close(self.key,lambda:None);client=Mock()
        with patch('private_sync.Cloud',return_value=client),patch.object(self.w,'background',side_effect=lambda task,done:done(task())):
            self.button('Sync and close').invoke()
        self.assertFalse(first_doc.dirty)
        uploaded=client.upload.call_args.args[2]
        with zipfile.ZipFile(BytesIO(uploaded)) as archive:reader=PdfReader(BytesIO(archive.read('book.pdf')))
        self.assertEqual(reader.outline[0].title,'Inactive chapter')

    def test_cloud_page_metadata_roundtrip_and_legacy_unknown(self):
        from library import make_bundle
        from cloud import Cloud
        import json
        client=Cloud.__new__(Cloud);client.folder_name='simple PDF library'
        key,data=make_bundle(self.path,0,1)
        with patch.object(client,'books',return_value=[]),patch.object(client,'_folder',return_value='test-folder'),patch.object(client,'_request') as request:
            client.upload(key,'book.pdf',data)
        body=request.call_args.kwargs['data'];metadata=json.loads(body.split(b'\r\n\r\n',1)[1].split(b'\r\n--',1)[0])
        self.assertEqual(metadata['appProperties']['savedPage'],'1')
        files={'files':[{'id':'new','name':'new.spr.zip','description':'New.pdf','appProperties':{'savedPage':'3','pageCount':'8'}},
                        {'id':'old','name':'old.spr.zip','description':'Old.pdf'},
                        {'id':'bad','name':'bad.spr.zip','appProperties':{'savedPage':'bad','pageCount':'-2'}}]}
        response=Mock();response.json.return_value=files
        with patch.object(client,'_folder',return_value='test-folder'),patch.object(client,'_request',return_value=response) as request:
            books=client.books()
        self.assertIn('appProperties',request.call_args.kwargs['params']['fields'])
        self.assertEqual((books[0]['saved_page'],books[0]['page_count']),(3,8))
        self.assertIn('Page 3 / 8',self.w.cloud_book_label(books[0]))
        self.assertIsNone(books[1]['saved_page']);self.assertIn('Page —',self.w.cloud_book_label(books[1]))
        self.assertIsNone(books[2]['saved_page']);self.assertIsNone(books[2]['page_count'])

    def test_cloud_window_upload_saves_live_edits_and_refreshes_saved_page(self):
        from cloud import Cloud
        from io import BytesIO
        import json,time,zipfile
        doc=self.w.doc;doc.checkpoint();doc.writer.add_blank_page(width=400,height=500)
        doc.writer.add_outline_item('Uploaded chapter',1);doc.comment(0,'Uploaded comment',30,300)
        self.w.refresh();self.w.goto_index(1);self.w.cancel_render_jobs()
        client=Cloud.__new__(Cloud);client.provider='Google Drive';client.folder_name='simple PDF library'
        client.tokens={'access_token':'fixture-only'};self.w._cloud_signed_in=True
        stored=[];captured={};network_methods=[]
        def fake_request(method,url,**kwargs):
            network_methods.append(method);response=Mock()
            if method=='GET':response.json.return_value={'files':list(stored)}
            else:
                body=kwargs['data'].read();boundary=kwargs['content_type'].split('boundary=',1)[1].encode()
                metadata=json.loads(body.split(b'\r\n\r\n',1)[1].split(b'\r\n--'+boundary,1)[0])
                captured['metadata']=metadata
                captured['bundle']=body.split(b'Content-Type: application/zip\r\n\r\n',1)[1].rsplit(b'\r\n--'+boundary,1)[0]
                stored[:]=[{'id':'fake-upload','name':metadata['name'],'description':metadata['description'],
                            'modifiedTime':'2026-10-11T00:00:00Z','appProperties':metadata['appProperties']}]
                response.json.return_value=stored[0]
            return response
        def descendants(widget):return [item for child in widget.winfo_children() for item in [child,*descendants(child)]]
        with patch.object(client,'_folder',return_value='fake-folder'),patch.object(client,'_request',side_effect=fake_request),patch('private_sync.Cloud',return_value=client) as create,patch.object(self.w,'refresh_cloud_library'),patch.object(self.w,'background',wraps=self.w.background) as background,patch('app.messagebox.showerror') as error:
            create.validate_folder_name.side_effect=Cloud.validate_folder_name
            self.w.cloud_window()
            window=next(item for item in self.w.winfo_children() if isinstance(item,app.tk.Toplevel) and item.title()==i18n.tr('私人云端书库'))
            upload=window._cloud_view.sync_file
            upload.invoke()
            limit=time.monotonic()+5
            box=window._cloud_view.table
            while (self.w.cloud_busy or not box.get_children()) and time.monotonic()<limit:self.w.update();time.sleep(.01)
            error.assert_not_called();self.assertEqual(background.call_count,1)
            self.assertFalse(self.w.cloud_busy);self.assertEqual(len(box.get_children()),1);self.assertEqual(box.item(box.get_children()[0],'values')[1],'2 / 2')
            self.assertEqual(captured['metadata']['appProperties']['savedPage'],'2')
            bar=next(item for item in descendants(window) if isinstance(item,ttk.Progressbar));self.assertEqual(float(bar.cget('value')),100)
        # A new local document has no remote identity: create its own cloud
        # book directly rather than searching by hash and replacing a copy.
        self.assertFalse(doc.dirty);self.assertEqual(network_methods,['POST'])
        with zipfile.ZipFile(BytesIO(captured['bundle'])) as archive:
            manifest=json.loads(archive.read('progress.json'));reader=PdfReader(BytesIO(archive.read('book.pdf')))
        self.assertEqual(manifest['page'],1);self.assertEqual(reader.outline[0].title,'Uploaded chapter')
        self.assertEqual(reader.pages[0]['/Annots'][0].get_object()['/Contents'],'Uploaded comment')

    def test_cloud_window_save_failure_starts_no_upload(self):
        from cloud import Cloud
        self.w.doc.comment(0,'Unsaved comment',30,300);client=Mock(folder_name='simple PDF library')
        self.w._cloud_signed_in=True
        def descendants(widget):return [item for child in widget.winfo_children() for item in [child,*descendants(child)]]
        with patch('private_sync.Cloud',return_value=client) as create,patch.object(self.w,'refresh_cloud_library'),patch.object(self.w,'save',side_effect=PermissionError('Read only')),patch.object(self.w,'background') as background,patch('app.messagebox.showerror') as error:
            create.validate_folder_name.side_effect=Cloud.validate_folder_name
            self.w.cloud_window()
            window=next(item for item in self.w.winfo_children() if isinstance(item,app.tk.Toplevel) and item.title()==i18n.tr('私人云端书库'))
            upload=window._cloud_view.sync_file
            upload.invoke();error.assert_called_once();background.assert_not_called();client.upload.assert_not_called()
        self.assertTrue(self.w.doc.dirty);self.assertFalse(self.w.cloud_busy)

if __name__=='__main__':unittest.main()

