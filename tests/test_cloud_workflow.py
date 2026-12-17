"""Cloud workflows stay responsive and freeze the intended document.

All credentials, transport, profiles, PDFs and cached copies are test-only.
The real Tk controller and background thread run against a blocked fake client.
"""
from copy import deepcopy
from io import BytesIO
import hashlib
import json
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
import desktop_features
import i18n
from cloud import Cloud as RealCloud
from cloud_state import capture_state,outline_state
from core import Document
from library import Library,digest,make_bundle
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas


class FakeCloud:
    """A fake transport whose first transfer can be paused by the test."""
    def __init__(self):
        self.folder_name='simple PDF library';self.tokens={'access_token':'test-only'}
        self.calls=[];self.uploads=[];self.states=[];self.item=None
        self.block_kind=None;self.started=threading.Event();self.release=threading.Event();self.release.set()
        self.download_data=None;self.reading_state=None

    def pause_next(self,kind):
        self.block_kind=kind;self.started.clear();self.release.clear()

    def pause(self,kind,progress):
        if progress:progress(4,10)
        if self.block_kind==kind:
            self.started.set()
            if not self.release.wait(12):raise TimeoutError('Test did not release fake transport')
            self.block_kind=None
        if progress:progress(10,10)

    def upload(self,key,name,data,progress=None,item=None):
        self.calls.append('upload');self.uploads.append({'key':key,'name':name,'data':bytes(data),'item':deepcopy(item)})
        self.pause('file',progress)
        with zipfile.ZipFile(BytesIO(data)) as archive:manifest=json.loads(archive.read('progress.json'))
        self.item={'id':item['id'] if item and item.get('id') else 'test-cloud-book','key':key+'.spr.zip','name':name,
                   'sha256':key,'saved_page':manifest['page']+1,'page_count':4,'modified':'2026-10-11T00:00:00Z'}
        return deepcopy(self.item)

    def sync_state(self,item,state,progress=None):
        self.calls.append('sync_state');self.states.append({'item':deepcopy(item),'state':deepcopy(state)})
        self.pause('state',progress)
        self.item=deepcopy(item);self.item.update(state_id='test-sidecar',saved_page=state['page']+1,page_count=state['page_count'])
        return deepcopy(self.item)

    def books(self):self.calls.append('books');return [deepcopy(self.item)] if self.item else []
    def download(self,item):self.calls.append('download');return self.download_data
    def download_state(self,item):self.calls.append('download_state');return deepcopy(self.reading_state)
    def login(self):raise AssertionError('A workflow test must never log in')
    def logout(self):raise AssertionError('A workflow test must never change credentials')


class CloudWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.directory=Path(self.temporary.name)
        self.data=self.directory/'Data';self.data.mkdir()
        self.paths=[]
        for number in range(2):
            path=self.directory/f'Workflow book {number+1}.pdf'
            writer=canvas.Canvas(str(path),pagesize=(400,500));writer.setTitle(f'Isolated cloud workflow {number+1}')
            for page in range(4):writer.drawString(40,430,f'Book {number+1}, page {page+1}');writer.showPage()
            writer.save();self.paths.append(path)
        self.data.joinpath('preferences.json').write_text(json.dumps({'auto_ocr':False,'restore_position':True,'theme':'cupertino_light','prompt_close_sync':False,'cloud_folder':'simple PDF library'}),'utf-8')
        self.library=Library(self.data);self.client=FakeCloud();self.factory=Mock(return_value=self.client)
        self.factory.validate_folder_name.side_effect=RealCloud.validate_folder_name
        self.errors=Mock()
        self.patches=[patch('app.Library',return_value=self.library),patch.object(desktop_features,'DATA_DIR',self.data),patch.object(i18n,'DATA_DIR',self.data),patch.object(i18n,'language','en'),patch.object(sys,'argv',['app.py']),patch('private_sync.Cloud',self.factory),patch('cloud.Cloud',self.factory),patch('app.messagebox.showerror',self.errors)]
        for item in self.patches:item.start()
        self.w=app.App();self.w.geometry('1260x850')
        self.callback_errors=[];self.w.report_callback_exception=lambda kind,value,trace:self.callback_errors.append(f'{kind.__name__}: {value}')
        self.w.open(self.paths[0]);self.pump()
        # Opening re-fits the page 150 ms later. Let that finish, or the zoom changes under a test and counts as a new reading state.
        time.sleep(.2);self.pump()
        self.original_key=self.w.active_tab
        sha=digest(self.paths[0].read_bytes())
        self.book={'id':'stable-original-book','key':sha+'.spr.zip','name':self.paths[0].name,'sha256':sha,'page_count':4,'saved_page':1,'modified':'2026-10-11T00:00:00Z'}
        self.client.item=deepcopy(self.book)

    def tearDown(self):
        self.client.release.set()
        if not getattr(self.w,'_destroying',False):
            self.wait(lambda:not self.w.cloud_busy,timeout=3,require=False)
            self.w.cancel_render_jobs()
            if hasattr(self.w,'home_thumbnails'):
                self.w.home_thumbnails.close();self.w.home_thumbnails._executor.shutdown(wait=True,cancel_futures=True)
            self.w.destroy()
        for item in reversed(self.patches):item.stop()
        self.temporary.cleanup()

    def pump(self):
        self.w.update()
        self.assertFalse(self.callback_errors,'; '.join(self.callback_errors))
        self.assertFalse(self.errors.called,str(self.errors.call_args))

    def wait(self,predicate,timeout=5,require=True):
        deadline=time.perf_counter()+timeout
        while not predicate() and time.perf_counter()<deadline:
            self.w.update();threading.Event().wait(.01)
        self.w.update()
        if require:self.assertTrue(predicate(),'Workflow condition timed out')
        if require:self.pump()

    def complete(self):
        self.wait(lambda:not self.w.cloud_busy)
        self.assertFalse(self.w.cloud_busy_var.get())
        self.assertEqual(self.w.cloud_progress_var.get(),100)

    def baseline(self):
        snapshot=self.w._capture_sync_state()
        item=dict(self.book,body_hash=snapshot['body_hash'],state_hash=snapshot['state_hash'])
        self.w.note_cloud_synced(self.paths[0],'simple PDF library',item)
        self.client.item=deepcopy(item);return snapshot

    def reader_action(self,label):
        menu=self.w.reader_cloud_menu
        index=next(index for index in range(menu.index('end')+1) if menu.type(index)=='command' and menu.entrycget(index,'label')==i18n.tr(label))
        self.assertEqual(menu.entrycget(index,'state'),'normal');menu.invoke(index)

    def test_actual_reader_menu_runs_file_and_metadata_actions(self):
        self.assertTrue(self.w.reader_cloud_button.winfo_viewable())
        self.baseline();self.reader_action('同步 PDF 文件');self.complete()
        self.assertEqual(len(self.client.uploads),1)
        self.w.goto_index(2);self.reader_action('仅同步进度和书签');self.complete()
        self.assertEqual(len(self.client.states),1)
        self.assertEqual(self.client.states[0]['state']['page'],2)
        self.assertEqual(self.client.states[0]['item']['id'],'stable-original-book')

    def test_primary_reader_button_invokes_smart_sync_in_one_click(self):
        self.baseline();self.w.goto_index(2)
        self.assertIsInstance(self.w.reader_cloud_button,app.tk.Button)
        self.assertTrue(self.w.reader_cloud_options.winfo_viewable())
        self.w.reader_cloud_button.invoke();self.complete()
        self.assertEqual(self.client.uploads,[]);self.assertEqual(len(self.client.states),1)
        self.assertEqual(self.client.states[0]['state']['page'],2)

    def test_close_prompt_keeps_linked_folder_for_every_sync_mode(self):
        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        labels={'smart':'智能同步','file':'同步 PDF 文件','state':'仅同步进度和书签'}
        visible_beta=[dict(self.book,id='beta-library-book',name='Beta library only')]
        for mode,label in labels.items():
            with self.subTest(mode=mode):
                snapshot=self.w._capture_sync_state()
                linked=dict(self.book,body_hash=snapshot['body_hash'],state_hash=snapshot['state_hash'])
                self.w.note_cloud_synced(self.paths[0],'Alpha',linked)
                self.w.preferences.update(cloud_folder='Beta',prompt_close_sync=True)
                self.w.save_preferences();self.w.cloud_library_items=deepcopy(visible_beta)
                self.client.item=deepcopy(linked);self.client.calls.clear();self.client.uploads.clear();self.client.states.clear()
                self.w.goto_index((self.w.page+1)%4);self.pump()
                finish=Mock();self.w.sync_before_close(self.original_key,finish);self.pump()
                windows=[child for child in self.w.winfo_children() if isinstance(child,app.tk.Toplevel)]
                self.assertEqual(len(windows),1)
                prompt=windows[0];widgets=list(descendants(prompt))
                self.assertTrue(any(isinstance(widget,app.ttk.Label) and widget.cget('text')==i18n.tr('同步文件夹名称')+': Alpha' for widget in widgets))
                radio=next(widget for widget in widgets if isinstance(widget,app.ttk.Radiobutton) and widget.cget('text')==i18n.tr(label))
                radio.invoke()
                button=next(widget for widget in widgets if isinstance(widget,app.ttk.Button) and widget.cget('text')==i18n.tr('同步并关闭'))
                self.factory.reset_mock();button.invoke();self.complete()
                self.factory.assert_called_once_with('Google Drive','Alpha')
                self.assertEqual(self.client.calls,['upload' if mode=='file' else 'sync_state'])
                transfer=self.client.uploads[0] if mode=='file' else self.client.states[0]
                self.assertEqual(transfer['item']['id'],'stable-original-book')
                finish.assert_called_once_with();self.assertFalse(prompt.winfo_exists())
                self.assertEqual(self.w.sync_identity(self.paths[0],'Alpha')['id'],'stable-original-book')
                self.assertIsNone(self.w.sync_identity(self.paths[0],'Beta'))
                self.assertEqual(self.w.preferences['cloud_folder'],'Beta')
                self.assertEqual(self.w.cloud_library_items,visible_beta)
                saved=json.loads(self.data.joinpath('preferences.json').read_text('utf-8'))
                self.assertEqual(saved['cloud_folder'],'Beta')
                self.assertEqual(saved['synced_files'][str(self.paths[0].resolve())]['folder'],'Alpha')

    def test_background_completion_can_destroy_app_without_more_ui_work(self):
        self.baseline();self.w.goto_index(2);self.client.pause_next('state')
        def exit_after_sync():
            self.w.cancel_render_jobs()
            if hasattr(self.w,'home_thumbnails'):
                self.w.home_thumbnails.close();self.w.home_thumbnails._executor.shutdown(wait=True,cancel_futures=True)
            self.w.destroy()
        self.w.sync_reading_state(on_done=exit_after_sync);self.wait(self.client.started.is_set)
        self.client.release.set();deadline=time.perf_counter()+3
        while self.w.events.empty() and time.perf_counter()<deadline:threading.Event().wait(.01)
        self.assertFalse(self.w.events.empty(),'Real background completion was not queued')
        with patch.object(self.w,'refresh_tabs',wraps=self.w.refresh_tabs) as refresh,patch.object(self.w,'after',wraps=self.w.after) as schedule,patch.object(self.w,'poll_transfer_progress',wraps=self.w.poll_transfer_progress) as progress:
            self.w.poll()
            self.assertTrue(self.w._destroying);self.assertFalse(self.w.cloud_busy)
            with self.assertRaises(app.tk.TclError):self.w.winfo_exists()
            self.assertEqual(self.w.tk.splitlist(self.w.tk.call('after','info')),())
            self.w.poll()
            self.assertEqual(progress.call_count,1)
            refresh.assert_not_called();schedule.assert_not_called()
        self.assertFalse(self.callback_errors,'; '.join(self.callback_errors))
        self.assertFalse(self.errors.called,str(self.errors.call_args))
        self.assertEqual(len(self.client.states),1)

    def test_refresh_preserves_stable_identity_and_rejects_ambiguous_legacy_hash(self):
        path=str(self.paths[0].resolve());disk=self.paths[0].read_bytes()
        duplicate=dict(self.book,id='duplicate-same-hash-book')
        known=dict(self.book,folder='simple PDF library',body_hash='known-body',state_hash='known-state')
        changed=dict(self.book,sha256='a'*64,key='a'*64+'.spr.zip',name='A newer remote version',saved_page=4)
        cases=[
            ('stable_id_with_duplicate',known,[duplicate,deepcopy(self.book)],known),
            ('changed_remote_version',known,[changed],known),
            ('legacy_duplicate_hash',{'folder':'simple PDF library'},[deepcopy(self.book),duplicate],{'folder':'simple PDF library'}),
            ('unknown_duplicate_hash',None,[deepcopy(self.book),duplicate],None),
        ]
        self.library.remember(self.paths[0],0,1)
        for name,record,remote,expected in cases:
            with self.subTest(case=name):
                self.w.preferences['synced_files']={path:deepcopy(record)} if record is not None else {}
                with patch.object(self.client,'books',return_value=deepcopy(remote)):
                    self.w.refresh_cloud_library();self.complete()
                self.assertEqual(self.w.preferences['synced_files'].get(path),expected)
                saved=json.loads(self.data.joinpath('preferences.json').read_text('utf-8'))
                self.assertEqual(saved['synced_files'].get(path),expected)
                self.assertEqual(self.w.cloud_library_items,remote)
                self.assertEqual(self.paths[0].read_bytes(),disk)

    def test_background_transfer_survives_library_close_and_tab_switch(self):
        self.baseline();self.w.cloud_library_items=[deepcopy(self.book)]
        window=self.w.cloud_window();view=window._cloud_view
        self.client.pause_next('file');view.sync_file.invoke();self.wait(self.client.started.is_set)
        self.wait(lambda:self.w.cloud_progress_var.get()==40)
        self.assertTrue(self.w.reader_cloud_progress.winfo_viewable())
        heartbeat=[];self.w.after(0,lambda:heartbeat.append(True))
        next_button=next(button for button in self.w.tool_groups['navigation'].winfo_children() if getattr(button,'tool_label',None)==i18n.tr('下一页'))
        next_button.invoke();self.pump();self.assertEqual(self.w.page,1);self.assertTrue(heartbeat)
        self.assertTrue(self.w.images,'Page rendering must still run while transfer is blocked')
        window.destroy();self.pump();self.assertTrue(self.w.cloud_busy)
        self.w.open(self.paths[1]);other_key=self.w.active_tab;self.pump()
        self.assertNotEqual(other_key,self.original_key)
        self.client.release.set();self.complete()
        self.assertEqual(self.w.active_tab,other_key)
        self.assertEqual(self.w.sync_identity(self.paths[0])['id'],'stable-original-book')
        self.assertIsNone(self.w.sync_identity(self.paths[1]))
        with zipfile.ZipFile(BytesIO(self.client.uploads[0]['data'])) as archive:self.assertEqual(json.loads(archive.read('progress.json'))['page'],0)

    def test_background_progress_survives_reader_theme_rebuild(self):
        self.baseline();variables=(self.w.cloud_status_var,self.w.cloud_progress_var,self.w.cloud_busy_var,self.w.cloud_account_var)
        self.client.pause_next('state');self.reader_action('仅同步进度和书签');self.wait(self.client.started.is_set)
        self.wait(lambda:self.w.cloud_progress_var.get()==40)
        self.w.select_theme('cupertino_dark');self.pump()
        self.assertEqual((self.w.cloud_status_var,self.w.cloud_progress_var,self.w.cloud_busy_var,self.w.cloud_account_var),variables)
        self.assertTrue(self.w.cloud_busy_var.get());self.assertEqual(self.w.cloud_progress_var.get(),40)
        self.assertTrue(self.w.reader_cloud_progress.winfo_viewable())
        self.assertEqual(self.w.reader_cloud_menu.entrycget(1,'state'),'disabled')
        self.client.release.set();self.complete()
        self.assertEqual(self.w.reader_cloud_menu.entrycget(1,'state'),'normal')

    def test_state_only_excludes_pdf_body_marks_and_signatures_without_saving(self):
        baseline=self.baseline();doc=self.w.doc
        doc.add_text(0,'BODY_EDIT_NEVER_UPLOADED',40,290,font='Helvetica')
        doc.comment(0,'COMMENT_NEVER_UPLOADED',40,340)
        for kind in ('marker','line','rectangle'):doc.draw_shape(0,[(50,80),(150,120)],kind,'#ffdf32',8)
        doc.add_signature(0,Image.new('RGBA',(40,15),'black'),200,100,40,15)
        doc.checkpoint();parent=doc.writer.add_outline_item('Metadata Chapter',1);doc.writer.add_outline_item('Metadata Child',2,parent=parent)
        self.w.goto_index(2)
        disk=self.paths[0].read_bytes();memory=doc.data();history=tuple(doc.history);future=tuple(doc.future)
        with patch.object(self.w,'save',side_effect=AssertionError('Metadata-only sync must not save')),patch.object(doc,'save',side_effect=AssertionError('Metadata-only sync must not save PDF')),patch('private_sync.make_bundle',side_effect=AssertionError('No PDF bundle for metadata-only')):
            self.w.sync_reading_state();self.complete()
        self.assertEqual(self.client.uploads,[]);self.assertEqual(len(self.client.states),1)
        state=self.client.states[0]['state'];encoded=json.dumps(state).encode('utf-8')
        self.assertEqual(set(state),{'version','page','page_count','zoom','view','offset','bookmarks'})
        self.assertEqual(state['bookmarks'][0]['children'][0]['title'],'Metadata Child')
        self.assertNotIn(b'%PDF',encoded);self.assertNotIn(b'BODY_EDIT_NEVER_UPLOADED',encoded);self.assertNotIn(b'COMMENT_NEVER_UPLOADED',encoded)
        self.assertEqual(doc.data(),memory);self.assertEqual(self.paths[0].read_bytes(),disk)
        self.assertTrue(doc.dirty);self.assertEqual(tuple(doc.history),history);self.assertEqual(tuple(doc.future),future)
        self.assertEqual(self.w.sync_identity(self.paths[0])['body_hash'],baseline['body_hash'])

    def test_edited_hash_still_updates_same_cloud_book(self):
        self.baseline();before=digest(self.paths[0].read_bytes())
        self.w.doc.comment(0,'A new saved annotation',40,340)
        self.w.sync_pdf_file();self.complete()
        self.assertNotEqual(self.client.uploads[0]['key'],before)
        self.assertEqual(self.client.uploads[0]['item']['id'],'stable-original-book')
        self.assertEqual(self.w.sync_identity(self.paths[0])['id'],'stable-original-book')
        self.assertFalse(self.w.doc.dirty)

    def test_state_only_with_unknown_body_baseline_still_requires_full_smart_sync(self):
        self.w.note_cloud_synced(self.paths[0],'simple PDF library',self.book)
        self.w.doc.comment(0,'Body edit with unknown legacy baseline',40,340)
        self.w.sync_reading_state();self.complete()
        self.assertTrue(self.w.doc.dirty)
        self.assertIsNone(self.w.sync_identity(self.paths[0]).get('body_hash'))
        self.w.sync_now();self.complete()
        self.assertEqual(len(self.client.states),1);self.assertEqual(len(self.client.uploads),1)

    def test_smart_sync_unchanged_is_noop(self):
        self.baseline();self.client.calls.clear();self.w.sync_now();self.pump()
        self.assertFalse(self.w.cloud_busy);self.assertEqual(self.client.calls,[])
        self.assertIn(i18n.tr('没有更改，无需同步'),self.w.cloud_status_var.get())

    def test_smart_sync_page_and_bookmark_changes_are_metadata_only(self):
        self.baseline();doc=self.w.doc;disk=self.paths[0].read_bytes()
        doc.checkpoint();doc.writer.add_outline_item('A bookmark-only edit',2);self.w.goto_index(2)
        with patch.object(doc,'save',side_effect=AssertionError('Bookmark/page smart sync must not save body')):
            self.w.sync_now();self.complete()
        self.assertEqual(self.client.uploads,[]);self.assertEqual(len(self.client.states),1)
        self.assertEqual(self.client.states[0]['state']['page'],2)
        self.assertEqual(self.paths[0].read_bytes(),disk);self.assertTrue(doc.dirty)

    def test_smart_sync_comment_change_uploads_full_pdf(self):
        self.baseline();self.w.doc.comment(0,'A smart-sync body edit',40,340)
        self.w.sync_now();self.complete()
        self.assertEqual(len(self.client.uploads),1);self.assertEqual(self.client.states,[])
        with zipfile.ZipFile(BytesIO(self.client.uploads[0]['data'])) as archive:reader=PdfReader(BytesIO(archive.read('book.pdf')))
        self.assertEqual(reader.pages[0]['/Annots'][0].get_object()['/Contents'],'A smart-sync body edit')

    def test_stale_full_job_does_not_mark_new_edit_uploaded(self):
        self.baseline();doc=self.w.doc;doc.comment(0,'First captured edit',40,340)
        self.client.pause_next('file');self.w.sync_now();self.wait(self.client.started.is_set)
        doc.comment(0,'Edit made during upload',40,300)
        self.client.release.set();self.complete();self.assertTrue(doc.dirty)
        self.w.sync_now();self.complete();self.assertEqual(len(self.client.uploads),2)
        with zipfile.ZipFile(BytesIO(self.client.uploads[1]['data'])) as archive:reader=PdfReader(BytesIO(archive.read('book.pdf')))
        contents=[str(item.get_object().get('/Contents','')) for item in reader.pages[0]['/Annots']]
        self.assertIn('Edit made during upload',contents)

    def test_stale_state_job_does_not_mark_new_page_uploaded(self):
        self.baseline();self.w.goto_index(1)
        self.client.pause_next('state');self.w.sync_now();self.wait(self.client.started.is_set)
        self.w.goto_index(2);self.client.release.set();self.complete()
        self.w.sync_now();self.complete()
        self.assertEqual([entry['state']['page'] for entry in self.client.states],[1,2])
        self.assertEqual(self.client.uploads,[])

    def test_auto_sync_skips_unassociated_files_and_persists_option(self):
        self.w.set_auto_sync(True)
        with patch('private_sync.time.monotonic',return_value=100),patch.object(self.w,'sync_now') as sync:
            self.w._cloud_auto_tick()
            with patch('private_sync.time.monotonic',return_value=140):self.w._cloud_auto_tick()
            sync.assert_not_called()
        self.assertTrue(json.loads(self.data.joinpath('preferences.json').read_text('utf-8'))['cloud_auto_sync'])

    def test_auto_sync_waits_while_busy_then_schedules_associated_book(self):
        self.baseline();self.w.set_auto_sync(True)
        with patch.object(self.w,'sync_now') as sync:
            self.w.cloud_busy=True
            with patch('private_sync.time.monotonic',return_value=100):self.w._cloud_auto_tick()
            with patch('private_sync.time.monotonic',return_value=140):self.w._cloud_auto_tick()
            sync.assert_not_called();self.w.cloud_busy=False
            with patch('private_sync.time.monotonic',return_value=200):self.w._cloud_auto_tick()
            with patch('private_sync.time.monotonic',return_value=231):self.w._cloud_auto_tick()
            sync.assert_called_once_with(self.original_key,automatic=True)

    def test_auto_sync_considers_associated_inactive_tab_only(self):
        self.baseline();self.w.open(self.paths[1]);self.pump();other_key=self.w.active_tab
        self.assertNotEqual(other_key,self.original_key);self.w.set_auto_sync(True)
        with patch.object(self.w,'sync_now') as sync:
            with patch('private_sync.time.monotonic',return_value=100):self.w._cloud_auto_tick()
            with patch('private_sync.time.monotonic',return_value=131):self.w._cloud_auto_tick()
            sync.assert_called_once_with(self.original_key,automatic=True)
        self.assertEqual(self.w.active_tab,other_key)

    def test_auto_sync_skips_known_signed_out_account(self):
        self.baseline();self.w.set_auto_sync(True);self.w._cloud_signed_in=True
        self.client.logout=Mock(return_value=None)
        with patch('private_sync.time.monotonic',return_value=100):self.w._cloud_auto_tick()
        self.w.cloud_logout();self.client.logout.assert_called_once()
        self.assertFalse(self.w._cloud_signed_in)
        with patch.object(self.w,'sync_now') as sync:
            with patch('private_sync.time.monotonic',return_value=140):self.w._cloud_auto_tick()
            sync.assert_not_called()
        self.assertEqual(self.w._cloud_auto_candidates,{})

    def auto_close_enabled(self):
        self.w.set_auto_sync(True);self.w._cloud_signed_in=True;self.w.preferences['prompt_close_sync']=True

    def test_auto_close_syncs_page_without_prompt(self):
        self.baseline();self.auto_close_enabled();self.w.goto_index(2)
        with patch.object(self.w,'sync_before_close') as prompt:
            self.w.close_tab(self.original_key);self.wait(lambda:self.original_key not in self.w.sessions);prompt.assert_not_called()
        self.assertEqual(len(self.client.states),1);self.assertEqual(self.client.states[0]['state']['page'],2)
        self.assertEqual(self.client.uploads,[])

    def test_auto_close_saves_bookmarks_locally_and_sends_only_state(self):
        self.baseline();self.auto_close_enabled();doc=self.w.doc
        doc.checkpoint();doc.writer.add_outline_item('Saved before silent close',2)
        self.w.close_tab(self.original_key);self.wait(lambda:self.original_key not in self.w.sessions)
        self.assertEqual(PdfReader(self.paths[0]).outline[0].title,'Saved before silent close')
        self.assertEqual(self.client.states[0]['state']['bookmarks'][0]['title'],'Saved before silent close')
        self.assertEqual(self.client.uploads,[]);self.assertFalse(doc.dirty)

    def test_auto_close_waits_for_upload_and_syncs_later_edits(self):
        self.baseline();self.auto_close_enabled();doc=self.w.doc;doc.comment(0,'First edit',50,300)
        self.client.pause_next('file');self.w.sync_now();self.wait(self.client.started.is_set)
        doc.comment(0,'Edit while closing',60,280)
        with patch.object(self.w,'sync_before_close') as prompt:
            self.w.close_tab(self.original_key);self.pump();self.assertIn(self.original_key,self.w.sessions)
            self.client.release.set();self.wait(lambda:self.original_key not in self.w.sessions);prompt.assert_not_called()
        self.assertEqual(len(self.client.uploads),2)
        self.assertIn('Edit while closing',[str(ref.get_object().get('/Contents','')) for ref in PdfReader(self.paths[0]).pages[0]['/Annots']])

    def test_auto_close_failure_keeps_file_open_and_retry_can_close(self):
        self.baseline();self.auto_close_enabled();self.w.goto_index(1)
        original=self.client.sync_state;self.client.sync_state=Mock(side_effect=ValueError('simulated transport failure'))
        self.w.close_tab(self.original_key);self.wait(lambda:not self.w.cloud_busy and self.w._auto_close_request is None)
        self.assertIn(self.original_key,self.w.sessions);self.assertIn('simulated transport failure',self.w.cloud_status_var.get())
        self.client.sync_state=original;self.w.close_tab(self.original_key);self.wait(lambda:self.original_key not in self.w.sessions)

    def test_auto_exit_syncs_every_linked_tab_and_preserves_workspace(self):
        self.baseline();self.auto_close_enabled();self.w.goto_index(1)
        self.w.open(self.paths[1]);second=self.w.active_tab;snapshot=self.w._capture_sync_state()
        item=dict(self.book,id='stable-second-book',name=self.paths[1].name,body_hash=snapshot['body_hash'],state_hash=snapshot['state_hash'])
        self.w.note_cloud_synced(self.paths[1],'simple PDF library',item);self.w.goto_index(3)
        self.w.home_thumbnails.close();self.w.home_thumbnails._executor.shutdown(wait=True,cancel_futures=True)
        with patch.object(self.w,'sync_before_close') as prompt:
            self.w.close();deadline=time.perf_counter()+5
            while not getattr(self.w,'_destroying',False) and time.perf_counter()<deadline:self.w.update();threading.Event().wait(.01)
            self.assertTrue(self.w._destroying);prompt.assert_not_called()
        self.assertEqual({entry['item']['id'] for entry in self.client.states},{'stable-original-book','stable-second-book'})
        saved=json.loads(self.data.joinpath('preferences.json').read_text('utf-8'))['last_workspace']
        self.assertEqual([item['path'] for item in saved['files']],[str(path.resolve()) for path in self.paths])
        self.assertEqual([item['page'] for item in saved['files']],[1,3]);self.assertEqual(saved['active'],str(self.paths[1].resolve()))
        self.assertFalse(self.callback_errors);self.assertFalse(self.errors.called)

    def test_auto_close_signed_out_retains_file_without_prompt_or_network(self):
        self.baseline();self.auto_close_enabled();self.w.goto_index(1);self.w._cloud_signed_in=False;self.client.calls.clear()
        with patch.object(self.w,'sync_before_close') as prompt:
            self.w.close_tab(self.original_key);prompt.assert_not_called()
        self.assertIn(self.original_key,self.w.sessions);self.assertEqual(self.client.calls,[])
        self.assertIn('Not signed in',self.w.cloud_status_var.get())
    def test_auto_close_unchanged_signed_out_book_needs_no_network(self):
        self.baseline();self.auto_close_enabled();self.w._cloud_signed_in=False;self.client.calls.clear()
        self.w.close_tab(self.original_key);self.wait(lambda:self.original_key not in self.w.sessions)
        self.assertEqual(self.client.calls,[])

    def test_auto_exit_keeps_unlinked_unsaved_confirmation(self):
        self.auto_close_enabled();self.w.doc.comment(0,'Unsaved local edit',40,300)
        with patch('private_sync.messagebox.askyesno',return_value=False) as confirm:
            self.w.close();confirm.assert_called_once()
        self.assertTrue(self.w.doc.dirty);self.assertFalse(getattr(self.w,'_destroying',False));self.assertFalse(self.w.cloud_busy)
    def test_auto_exit_final_audit_failure_keeps_reader_open(self):
        self.baseline();self.auto_close_enabled();self.w.goto_index(1)
        original=self.w._capture_sync_state
        def capture(key=None):
            request=getattr(self.w,'_auto_close_request',None)
            if request and request['exit'] and not request['keys']:raise OSError('simulated final state failure')
            return original(key)
        with patch.object(self.w,'_capture_sync_state',side_effect=capture):
            self.w.close();self.wait(lambda:getattr(self.w,'_auto_close_request',None) is None and not self.w.cloud_busy)
        self.assertIn(self.original_key,self.w.sessions);self.assertFalse(getattr(self.w,'_destroying',False))
        self.assertIn('simulated final state failure',self.w.cloud_status_var.get());self.assertEqual(len(self.client.states),1)
    def test_auto_sync_ui_explains_silent_close_and_retains_manual_preference(self):
        self.baseline();self.auto_close_enabled();self.w.cloud_library_items=[self.book]
        view=self.w.cloud_window()._cloud_view;self.pump()
        self.assertEqual(str(view.prompt_check.cget('state')),'disabled')
        self.assertEqual(view.prompt_check.cget('text'),i18n.tr('已开启自动同步，关闭时不再询问'))
        self.w.set_auto_sync(False);view.refresh_controls()
        self.assertEqual(str(view.prompt_check.cget('state')),'normal');self.assertTrue(self.w.preferences['prompt_close_sync'])

    def test_recent_cloud_caches_deduplicate_identity_and_remove_all_aliases(self):
        self.baseline();caches=[]
        for index in range(2):
            directory=self.data/f'cloud-cache-{index}';directory.mkdir();path=directory/self.paths[0].name
            path.write_bytes(self.paths[0].read_bytes()+f'\n% cache {index}'.encode());caches.append(path)
            self.w.preferences.setdefault('cloud_sources',{})[str(path.resolve())]=dict(self.book,folder='simple PDF library')
            self.w.note_cloud_synced(path,'simple PDF library',self.book);self.library.remember(path,index+1,1)
        rows=self.w.recent_items();self.assertEqual(len(rows),1);self.assertEqual(rows[0]['path'],str(caches[-1].resolve()))
        self.assertEqual(self.w.record_location(rows[0]['path']),'Google Drive')
        self.library.set_starred(self.paths[0],True);self.w.remove_recent_record(caches[-1])
        self.assertEqual(self.w.recent_items(),[]);self.assertTrue(self.library.is_starred(self.paths[0]))
        self.assertTrue(all(path.is_file() for path in [self.paths[0],*caches]))

    def test_independent_save_as_does_not_relink_by_equal_hash_on_refresh(self):
        self.baseline();copy=self.directory/'Independent copy.pdf';copy.write_bytes(self.paths[0].read_bytes())
        self.w.inherit_sync_marker(self.paths[0],copy);self.library.remember(copy,2,1)
        self.w.reconcile_cloud_books([self.book],'simple PDF library')
        self.assertIsNone(self.w.sync_identity(copy));self.assertEqual(len(self.w.recent_items()),2)

    def protected_download(self,permissions=None):
        original=Document(self.paths[0]);original.comment(0,'Original encrypted annotation',40,340)
        original.draw_shape(0,[(50,80),(150,120)],'rectangle','#197fc9',3)
        original.add_signature(0,Image.new('RGBA',(40,15),'black'),200,100,40,15)
        parent=original.writer.add_outline_item('Original chapter',0);original.writer.add_outline_item('Original child',1,parent=parent)
        path=self.directory/'Protected workflow.pdf'
        original.save(path,password='open-password',owner_password='owner-password',permissions=permissions)
        key,data=make_bundle(path,0,1)
        item={'id':'protected-stable-book','key':key+'.spr.zip','name':path.name,'sha256':key,'saved_page':4,'page_count':4}
        state={'version':1,'page':3,'page_count':4,'zoom':1.1,'view':'连续滚动','offset':.4,
               'bookmarks':[{'title':'Remote chapter','page':1,'children':[{'title':'Remote child','page':2,'children':[{'title':'Remote grandchild','page':3,'children':[]}]}]}]}
        state.update(book_id=item['id'],base_sha256=key)
        self.client.item=deepcopy(item);self.client.download_data=data;self.client.reading_state=state
        return path,item,state

    def test_open_download_applies_nested_bookmarks_and_preserves_encryption_annotations(self):
        path,item,state=self.protected_download();source_bytes=path.read_bytes()
        self.w.cloud_library_items=[item];window=self.w.cloud_window();view=window._cloud_view
        view.show_books([item]);view.table.selection_set('0');self.pump()
        with patch('app.simpledialog.askstring',return_value='owner-password'):
            view.open_button.invoke();self.complete()
        doc=self.w.doc;cached=doc.path
        self.assertNotEqual(cached,path);self.assertEqual(self.w.page,3)
        self.assertEqual(outline_state(doc),state['bookmarks'])
        reader=PdfReader(cached);self.assertTrue(reader.is_encrypted);self.assertTrue(reader.decrypt('open-password'))
        self.assertEqual(reader.outline[0].title,'Remote chapter')
        types={str(ref.get_object()['/Subtype']) for ref in reader.pages[0]['/Annots']}
        self.assertEqual(types,{'/Text','/Square','/Stamp'})
        self.assertEqual(reader.pages[0]['/Annots'][0].get_object()['/Contents'],'Original encrypted annotation')
        self.assertEqual(path.read_bytes(),source_bytes)
        self.assertEqual(self.w.sync_identity(cached)['id'],'protected-stable-book')
        self.assertNotEqual(digest(cached.read_bytes()),item['sha256'])
        self.assertFalse(doc.dirty)
        for config in self.data.rglob('*.json'):
            text=config.read_text('utf-8');self.assertNotIn('owner-password',text);self.assertNotIn('open-password',text)

    def test_password_cancel_keeps_downloaded_cache_and_pending_state(self):
        path,item,state=self.protected_download();original_doc=self.w.doc
        with patch('app.simpledialog.askstring',return_value=None):self.w.open_cloud_book(item);self.complete()
        self.assertIs(self.w.doc,original_doc)
        pending=list(self.data.glob('cloud-cache/**/reading-state.json'))
        self.assertEqual(len(pending),1)
        self.assertEqual(json.loads(pending[0].read_text('utf-8'))['bookmarks'],state['bookmarks'])
        self.assertTrue(next(pending[0].parent.glob('*.pdf')).is_file())

    def test_permission_denied_bookmarks_still_open_saved_page_with_warning(self):
        path,item,state=self.protected_download(permissions=0)
        with patch('app.simpledialog.askstring',return_value='open-password'):self.w.open_cloud_book(item);self.complete()
        self.assertEqual(self.w.page,3)
        self.assertEqual(outline_state(self.w.doc)[0]['title'],'Original chapter')
        self.assertTrue(self.w.doc.source_reader.is_encrypted)
        self.assertFalse(self.w.doc.dirty)
        self.assertTrue((self.w.doc.path.parent/'reading-state.json').is_file())
        self.assertIn(i18n.tr('书签未应用'),self.w.cloud_status_var.get())


if __name__=='__main__':unittest.main()
