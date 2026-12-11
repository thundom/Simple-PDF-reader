"""Persist a real multi-tab workspace and keep Recent identities independent."""
import json,sys,tempfile,time,tkinter as tk,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,desktop_features,i18n
from library import Library
from pypdf import PdfWriter

class SessionRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name).resolve();self.data=self.path/'Data';self.data.mkdir()
        self.paths=[]
        for number in range(3):
            path=self.path/f'Book {number}.pdf';writer=PdfWriter()
            for _ in range(5):writer.add_blank_page(width=400+number,height=600)
            writer.write(path);self.paths.append(path)
        (self.data/'preferences.json').write_text(json.dumps({'auto_ocr':False,'reopen_last':False,'restore_position':True}),'utf-8')
        self.patches=[patch('app.Library',side_effect=lambda:Library(self.data)),patch.object(desktop_features,'DATA_DIR',self.data),patch.object(i18n,'DATA_DIR',self.data),patch.object(i18n,'language','en'),patch.object(sys,'argv',['app.py'])]
        for item in self.patches:item.start()
        self.windows=[];self.w=self.create()
    def create(self):
        window=app.App();window.geometry('1100x760');window.update();self.windows.append(window);return window
    def tearDown(self):
        for window in self.windows:
            try:exists=window.tk.call('winfo','exists','.')
            except tk.TclError:exists=False
            if exists:
                window.cancel_render_jobs();window.destroy()
        for item in reversed(self.patches):item.stop()
        self.temp.cleanup()
    def pump(self,window,seconds=.35):
        end=time.monotonic()+seconds
        while time.monotonic()<end:window.update();time.sleep(.01)
    def prepare(self,home=False):
        for index,path in enumerate(self.paths):
            self.w.open(path);self.w.view.set('单页');self.w.fit_width=False;self.w.fit_mode=None
            self.w.scale=1+index*.1;self.w.goto_index(index+1);self.w.update()
        self.w.activate_tab(list(self.w.sessions)[1])
        if home:self.w.show_home()
        self.w.preferences['reopen_last']=True;self.w.close()
    def test_startup_restores_all_files_order_pages_and_active_tab(self):
        self.prepare();saved=json.loads((self.data/'preferences.json').read_text('utf-8'))['last_workspace']
        self.assertEqual([item['path'] for item in saved['files']],[str(path.resolve()) for path in self.paths])
        restored=self.create();self.pump(restored)
        self.assertEqual([state['doc'].path for state in restored.sessions.values()],self.paths)
        self.assertEqual([state['page'] for state in restored.sessions.values()],[1,2,3])
        self.assertEqual([round(state['scale'],1) for state in restored.sessions.values()],[1,1.1,1.2])
        self.assertEqual(restored.doc.path,self.paths[1]);self.assertEqual(restored.page,2)
        self.assertNotIn('password',json.dumps(saved).lower())
    def test_home_active_and_closed_files_are_respected(self):
        for path in self.paths:self.w.open(path)
        self.w.close_tab(list(self.w.sessions)[1]);self.w.show_home();self.w.preferences['reopen_last']=True;self.w.close()
        restored=self.create();self.pump(restored)
        self.assertEqual([state['doc'].path for state in restored.sessions.values()],[self.paths[0],self.paths[2]])
        self.assertEqual(restored.active_tab,'home');self.assertIsNone(restored.doc)
    def test_empty_snapshot_does_not_reopen_old_recent_files(self):
        self.w.open(self.paths[0]);self.w.close_tab(self.w.active_tab);self.w.preferences['reopen_last']=True;self.w.close()
        restored=self.create();self.pump(restored)
        self.assertEqual(restored.sessions,{});self.assertEqual(restored.active_tab,'home')
    def test_missing_and_corrupt_files_are_skipped_without_stopping(self):
        self.prepare();self.paths[0].unlink();self.paths[1].write_bytes(b'not a PDF')
        with patch('app.messagebox.showerror') as errors:
            restored=self.create();self.pump(restored);errors.assert_not_called()
        self.assertEqual([state['doc'].path for state in restored.sessions.values()],[self.paths[2]])
    def test_explicit_startup_file_activates_after_restoring_others(self):
        self.prepare()
        with patch.object(sys,'argv',['app.py',str(self.paths[0])]):restored=self.create();self.pump(restored)
        self.assertEqual(len(restored.sessions),3);self.assertEqual(restored.doc.path,self.paths[0])
    def test_restore_position_option_can_start_all_files_at_first_page(self):
        self.prepare();prefs=json.loads((self.data/'preferences.json').read_text('utf-8'));prefs['restore_position']=False
        (self.data/'preferences.json').write_text(json.dumps(prefs),'utf-8')
        restored=self.create();self.pump(restored)
        self.assertEqual(len(restored.sessions),3);self.assertEqual([state['page'] for state in restored.sessions.values()],[0,0,0])
    def test_recent_save_keeps_one_row_and_distinct_same_content_copy(self):
        library=self.w.library;source=self.paths[0];copy=self.path/'Independent.pdf';copy.write_bytes(source.read_bytes())
        library.remember(source,1,1);library.remember(copy,3,1.4)
        self.assertEqual(len(library.books),2);self.assertEqual(library.state(source)['page'],1);self.assertEqual(library.state(copy)['page'],3)
        source.write_bytes(source.read_bytes()+b'\n% new saved revision')
        library.remember(source,4,1.5);library.remember(source,2,1.2)
        self.assertEqual(len(library.books),2);self.assertEqual(len(self.w.recent_items()),2)
        self.assertEqual(Library(self.data).state(source)['page'],2);self.assertEqual(Library(self.data).state(copy)['page'],3)
    def test_old_duplicate_paths_merge_latest_progress_on_load(self):
        path=str(self.paths[0].resolve());records={'old':{'path':path,'page':1,'updated':1},'new':{'path':path,'page':4,'updated':5}}
        (self.data/'library.json').write_text(json.dumps(records),'utf-8');library=Library(self.data)
        self.assertEqual(len(library.books),1);self.assertEqual(library.state(path)['page'],4)
    def test_old_profile_seeds_restoration_from_available_recent_files(self):
        # Separate timestamps: a coarse system clock would otherwise leave the order to chance.
        for index,path in enumerate(self.paths):
            with patch('library.time.time',return_value=1_700_000_000+index):self.w.library.remember(path,index+1,1)
        prefs=json.loads((self.data/'preferences.json').read_text('utf-8')) if (self.data/'preferences.json').exists() else {}
        prefs.update(reopen_last=True,auto_ocr=False);prefs.pop('last_workspace',None)
        (self.data/'preferences.json').write_text(json.dumps(prefs),'utf-8')
        restored=self.create();self.pump(restored)
        self.assertEqual([state['doc'].path for state in restored.sessions.values()],self.paths)
        self.assertEqual(restored.doc.path,self.paths[-1])

if __name__=='__main__':unittest.main()
