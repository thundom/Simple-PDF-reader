"""Find bar, PDF links, night pages, zoom range, folder progress sync and speed-ups.

Everything runs against temporary folders and generated PDFs. No network,
browser or real preferences are touched.
"""
import ast
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import app
import desktop_features
import i18n
import links
from bookmarks import outline_entries
from core import Document
from find_ui import find_in_pages
from library import Library
from progress_sync import ProgressFolder,SUBFOLDER,book_id,clean_record
from reportlab.pdfgen import canvas

URL='https://example.com/guide?page=2'
UNSAFE='file:///C:/Windows/System32/calc.exe'


def make_pdf(path,pages=6,title='Upgrade sample'):
    """Six pages with searchable words, a web link, an unsafe link and an internal link."""
    c=canvas.Canvas(str(path),pagesize=(400,500));c.setTitle(title)
    for number in range(pages):
        c.bookmarkPage(f'page{number}')
        c.drawString(40,440,f'Page {number+1} of the sample')
        if number in (0,2,4):c.drawString(40,400,'A needle here and another Needle there')
        if number==0:
            c.drawString(40,300,'Web link');c.linkURL(URL,(40,290,160,315))
            c.drawString(40,250,'Jump to four');c.linkRect('','page3',(40,240,160,265))
            c.drawString(40,200,'Unsafe');c.linkURL(UNSAFE,(40,190,160,215))
        c.showPage()
    c.save();return path


class CoreUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.directory=Path(self.temporary.name)
        self.path=make_pdf(self.directory/'sample.pdf');self.doc=Document(self.path)

    def tearDown(self):self.temporary.cleanup()

    def test_find_reports_every_match_with_page_rectangles(self):
        hits=find_in_pages(self.doc,'needle',range(len(self.doc)))
        self.assertEqual([page for page,_ in hits],[0,0,2,2,4,4])
        for page,rects in hits:
            width,height=self.doc.page_sizes()[page]
            for left,bottom,right,top in rects:
                self.assertTrue(0<=left<right<=width and 0<=bottom<top<=height)
        self.assertEqual(len(find_in_pages(self.doc,'needle',range(len(self.doc)),match_case=True)),3)
        self.assertEqual(find_in_pages(self.doc,'absent-word',range(len(self.doc))),[])
        self.assertEqual(find_in_pages(self.doc,'',range(len(self.doc))),[])
        self.assertEqual(find_in_pages(self.doc,'needle',[99,-1]),[])

    def test_find_uses_reading_ocr_words_on_image_pages(self):
        self.doc.ocr_cache[1]={'words':[{'text':'Scanned','x':100,'y':100,'width':200,'height':40},{'text':'other','x':10,'y':10,'width':50,'height':20}],'text':'','image_size':(800,1000),'language':'en-US'}
        hits=find_in_pages(self.doc,'scanned',[1])
        self.assertEqual(len(hits),1)
        left,bottom,right,top=hits[0][1][0]
        self.assertAlmostEqual(left,50);self.assertAlmostEqual(right,150);self.assertAlmostEqual(top,450);self.assertAlmostEqual(bottom,430)

    def test_links_are_classified_and_unsafe_schemes_blocked(self):
        found=links.page_links(self.doc,0)
        self.assertEqual(sorted(link['kind'] for link in found),['page','url','url'])
        self.assertEqual(next(link for link in found if link['kind']=='page')['page'],3)
        self.assertEqual(links.link_at(self.doc,0,60,300)['url'],URL)
        self.assertIsNone(links.link_at(self.doc,0,300,60))
        self.assertEqual(links.page_links(self.doc,1),[])
        self.assertTrue(links.safe_url(URL));self.assertTrue(links.safe_url('mailto:reader@example.com'))
        for bad in (UNSAFE,'javascript:alert(1)','ms-settings:privacy','\\\\server\\share\\run.exe','','http://[bad'):
            self.assertFalse(links.safe_url(bad),bad)
        with patch('links.urllib.request.urlopen') as network:
            self.assertEqual(links.check_url(UNSAFE),(False,'unsupported'))
            self.assertEqual(links.check_url('mailto:reader@example.com'),(True,'mailto'))
            network.assert_not_called()

    def test_link_targets_follow_page_edits(self):
        self.doc.delete(1)
        self.assertEqual(next(link for link in links.page_links(self.doc,0) if link['kind']=='page')['page'],2)
        self.doc.delete(2)
        self.assertIsNone(next(link for link in links.page_links(self.doc,0) if link['kind']=='page')['page'])

    def test_web_link_check_reads_status_without_real_network(self):
        import urllib.error
        answer=Mock();answer.__enter__=Mock(return_value=SimpleNamespace(status=200));answer.__exit__=Mock(return_value=False)
        with patch('links.urllib.request.urlopen',return_value=answer):self.assertEqual(links.check_url(URL),(True,'200'))
        gone=urllib.error.HTTPError(URL,404,'Not Found',{},None)
        with patch('links.urllib.request.urlopen',side_effect=gone):self.assertEqual(links.check_url(URL),(False,'404'))
        wall=urllib.error.HTTPError(URL,403,'Forbidden',{},None)
        with patch('links.urllib.request.urlopen',side_effect=wall):self.assertEqual(links.check_url(URL),(True,'403'))
        with patch('links.urllib.request.urlopen',side_effect=OSError('offline')):self.assertFalse(links.check_url(URL)[0])

    def test_book_id_survives_edits_and_differs_between_books(self):
        first=book_id(self.doc)
        self.doc.highlight(0,(10,10,60,30));saved=self.directory/'renamed copy.pdf';self.doc.save(saved)
        self.assertEqual(book_id(Document(saved)),first)
        other=Document(make_pdf(self.directory/'other.pdf',pages=5,title='A different book'))
        self.assertNotEqual(book_id(other),first)
        self.assertRegex(first,r'^[a-z]+-[0-9a-f]{40}$')

    def test_progress_folder_roundtrip_conflicts_and_validation(self):
        folder=self.directory/'Synced';folder.mkdir();book=book_id(self.doc)
        laptop=ProgressFolder(folder,'Laptop');tablet=ProgressFolder(folder,'Tablet')
        self.assertIsNone(laptop.read(book))
        laptop.write(book,2,.25,6,'sample.pdf')
        record=tablet.read(book,6)
        self.assertEqual((record['page'],record['offset'],record['device']),(2,.25,'Laptop'))
        # A sync client's conflict copy with a newer time wins.
        conflict=dict(record,page=4,device='Tablet',updated=record['updated']+50)
        (folder/SUBFOLDER/(book+'-Tablet.json')).write_text(json.dumps(conflict),'utf-8')
        self.assertEqual(laptop.read(book,6)['page'],4)
        # A page beyond this copy of the book, junk and oversized files are ignored.
        self.assertEqual(laptop.read(book,3)['page'],2)
        (folder/SUBFOLDER/(book+'-junk.json')).write_text('{not json','utf-8')
        (folder/SUBFOLDER/(book+'-huge.json')).write_text(json.dumps(dict(conflict,updated=9e12,name='x'*20000)),'utf-8')
        self.assertEqual(laptop.read(book,6)['page'],4)
        self.assertIsNone(laptop.read('../../escape'))
        with self.assertRaises(ValueError):laptop.write('..\\escape',0,0,1,'x')
        with self.assertRaises(OSError):ProgressFolder(self.directory/'missing').write(book,0,0,1,'x')
        self.assertEqual(sorted(path.suffix for path in (folder/SUBFOLDER).iterdir()),['.json']*4)
        for bad in ({},{'version':2,'page':1,'updated':1},{'version':1,'page':-1,'updated':1},{'version':1,'page':1,'offset':2,'updated':1},{'version':1,'page':'x','updated':1},{'version':1,'page':1,'updated':float('nan')},'text',None):
            self.assertIsNone(clean_record(bad),bad)

    def test_library_hashes_a_file_once_per_change(self):
        library=Library(self.directory/'Data');original=Path.read_bytes;reads=[]
        def counting(path):
            if path.name=='sample.pdf':reads.append(path.name)
            return original(path)
        with patch.object(Path,'read_bytes',counting):
            key=library.remember(self.path,1,1.0,'连续滚动',.1)
            for _ in range(5):self.assertEqual(library.remember(self.path,1,1.0,'连续滚动',.1),key)
            library.remember(self.path,2,1.0,'连续滚动',.3);library.state(self.path)
            self.assertEqual(len(reads),1)
            self.doc.highlight(0,(10,10,60,30));self.doc.save(self.path)
            changed=library.remember(self.path,2,1.0,'连续滚动',.3)
        self.assertEqual(len(reads),2);self.assertNotEqual(changed,key)
        self.assertEqual(library.state(self.path)['page'],2)
        self.assertEqual(Library(self.directory/'Data').state(self.path)['page'],2)

    def test_unchanged_position_is_not_rewritten_but_still_refreshes_later(self):
        library=Library(self.directory/'Data')
        with patch.object(library,'_write',wraps=library._write) as write:
            library.remember(self.path,1,1.0,'单页',0);library.remember(self.path,1,1.0,'单页',0)
            self.assertEqual(write.call_count,1)
            with patch('library.time.time',return_value=time.time()+60):library.remember(self.path,1,1.0,'单页',0)
            self.assertEqual(write.call_count,2)

    def test_outline_is_parsed_once_until_the_document_changes(self):
        first=outline_entries(self.doc)
        with patch('bookmarks.PdfReader',side_effect=AssertionError('outline parsed again')):
            self.assertIs(outline_entries(self.doc),first)
        self.doc.checkpoint();self.doc.writer.add_outline_item('New chapter',2)
        self.assertEqual([item['title'] for item in outline_entries(self.doc)],['New chapter'])
        self.doc.undo();self.assertEqual(outline_entries(self.doc),[])

    def test_every_new_interface_string_is_translated(self):
        missing=[]
        for name in ('find_ui.py','links.py','progress_sync.py'):
            for node in ast.walk(ast.parse((ROOT/name).read_text('utf-8'))):
                if isinstance(node,ast.Call) and getattr(node.func,'id','')=='tr' and node.args and isinstance(node.args[0],ast.Constant):
                    text=node.args[0].value
                    if text not in i18n.CATALOG or not all(i18n.CATALOG[text]):missing.append(text)
        for text in ('返回上一位置','夜间阅读（页面反色）','实际大小','检查文档链接','阅读进度同步文件夹…','选择…','停用'):
            if text not in i18n.CATALOG:missing.append(text)
        self.assertEqual(missing,[])

    def test_modules_have_the_names_they_use(self):
        self.assertTrue(hasattr(app,'os'),'app.default_app needs os.startfile')
        source=(ROOT/'build_msi.py').read_text('utf-8')
        self.assertIn('from version import VERSION',source)
        from version import VERSION
        self.assertIn(f'Version **{VERSION}**',(ROOT/'README.md').read_text('utf-8'))


class ReaderUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.directory=Path(self.temporary.name)
        self.data=self.directory/'Data';self.data.mkdir();self.synced=self.directory/'Synced';self.synced.mkdir()
        self.path=make_pdf(self.directory/'sample.pdf')
        self.data.joinpath('preferences.json').write_text(json.dumps({'auto_ocr':False,'restore_position':True,'theme':'cupertino_light','check_updates':False}),'utf-8')
        self.library=Library(self.data);self.errors=Mock()
        cloud=Mock();cloud.return_value.tokens={}
        self.patches=[patch('app.Library',return_value=self.library),patch.object(desktop_features,'DATA_DIR',self.data),patch.object(i18n,'DATA_DIR',self.data),patch.object(i18n,'language','en'),patch.object(sys,'argv',['app.py']),patch('private_sync.Cloud',cloud),patch('app.messagebox.showerror',self.errors)]
        for item in self.patches:item.start()
        self.w=app.App();self.w.geometry('1260x850')
        self.callback_errors=[];self.w.report_callback_exception=lambda kind,value,trace:self.callback_errors.append(f'{kind.__name__}: {value}')
        self.w.open(str(self.path));self.pump()

    def tearDown(self):
        if not getattr(self.w,'_destroying',False):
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

    def wait(self,predicate,timeout=8):
        deadline=time.perf_counter()+timeout
        while not predicate() and time.perf_counter()<deadline:self.w.update();time.sleep(.01)
        self.assertTrue(predicate(),'Condition timed out');self.pump()

    def pointer(self,page,x,y):
        """A mouse event at a PDF point of a page that is on screen."""
        sx,sy=self.w.screen_point(page,x,y)
        return SimpleNamespace(x=int(sx-self.w.canvas.canvasx(0)),y=int(sy-self.w.canvas.canvasy(0)),x_root=0,y_root=0,state=0,widget=self.w.canvas)

    def test_find_bar_counts_highlights_and_steps_through_matches(self):
        self.w.search();self.pump()
        self.assertTrue(self.w.find_bar.winfo_exists())
        self.w.find_text.set('needle');self.w.find_restart()
        self.wait(lambda:self.w.find_state and not self.w.find_state['pending'])
        self.assertEqual(self.w.find_state['total'],6)
        self.assertEqual(self.w.find_state['current'],(0,0))
        self.assertEqual(self.w.find_count.get(),'1 of 6')
        self.assertTrue(self.w.canvas.find_withtag('find_mark'))
        seen=[]
        for _ in range(6):
            self.w.find_step(1);self.pump();seen.append(self.w.find_state['current'])
        self.assertEqual(seen,[(0,1),(2,0),(2,1),(4,0),(4,1),(0,0)])
        self.w.find_step(-1);self.pump()
        self.assertEqual(self.w.find_state['current'],(4,1));self.assertEqual(self.w.page,4)
        self.assertEqual(self.w.find_count.get(),'6 of 6')
        self.w.find_case.set(True);self.w.find_restart()
        self.wait(lambda:not self.w.find_state['pending'])
        self.assertEqual(self.w.find_state['total'],3)
        self.w.find_text.set('absent-word');self.w.find_restart()
        self.wait(lambda:not self.w.find_state['pending'])
        self.assertEqual(self.w.find_count.get(),i18n.tr('未找到。扫描 PDF 请先运行 OCR。'))
        self.assertFalse(self.w.canvas.find_withtag('find_mark'))
        self.w.hide_find_bar();self.pump()
        self.assertIsNone(self.w.find_bar);self.assertIsNone(self.w.find_state)

    def test_find_works_in_single_page_layout_and_survives_zoom(self):
        self.w.view.set('单页');self.w.change_view();self.pump()
        self.w.goto_index(1);self.pump()
        self.w.search();self.w.find_text.set('needle');self.w.find_restart()
        self.wait(lambda:not self.w.find_state['pending'])
        self.assertEqual(self.w.find_state['current'],(2,0));self.assertEqual(self.w.page,2)
        self.assertEqual(list(self.w.positions),[2])
        self.w.zoom(.5);self.pump()
        self.assertTrue(self.w.canvas.find_withtag('find_mark'))
        self.w.find_step(1);self.w.find_step(1);self.pump()
        self.assertEqual(self.w.page,4)

    def test_internal_link_click_jumps_and_back_returns(self):
        self.assertEqual(self.w.page,0)
        event=self.pointer(0,60,250)
        self.w.hover_text(event)
        self.assertEqual(self.w.canvas.cget('cursor'),'hand2')
        self.assertEqual(self.w.status.get(),'Go to page 4')
        self.w.click(event);self.w.release_text(event);self.pump()
        self.assertEqual(self.w.page,3)
        self.assertTrue(self.w.go_back());self.pump()
        self.assertEqual(self.w.page,0)
        self.assertFalse(self.w.go_back())

    def test_dragging_from_a_link_selects_instead_of_following_it(self):
        start=self.pointer(0,60,250);end=self.pointer(0,150,300)
        with patch('advanced_tools.MarkupFeatures.show_markup_palette'):
            self.w.click(start);self.w.drag_text(end);self.w.release_text(end);self.pump()
        self.assertEqual(self.w.page,0)

    def test_web_link_asks_first_and_unsafe_link_never_opens(self):
        event=self.pointer(0,60,300)
        with patch('webbrowser.open') as browser:
            with patch('links.messagebox.askyesno',return_value=False) as ask:
                self.w.click(event);self.w.release_text(event);self.pump()
                self.assertIn(URL,ask.call_args[0][1]);browser.assert_not_called()
            with patch('links.messagebox.askyesno',return_value=True):
                self.w.click(event);self.w.release_text(event);self.pump()
                browser.assert_called_once_with(URL)
            browser.reset_mock();unsafe=self.pointer(0,60,200)
            with patch('links.messagebox.askyesno',return_value=True) as ask:
                self.w.click(unsafe);self.w.release_text(unsafe);self.w.update()
                ask.assert_not_called();browser.assert_not_called()
        self.assertTrue(self.errors.called);self.assertIn('calc.exe',self.errors.call_args[0][1]);self.errors.reset_mock()

    def test_link_checker_lists_every_link_and_checks_web_only_on_request(self):
        with patch('links.check_url',return_value=(False,'404')) as check:
            window=self.w.check_links();self.pump()
            rows=window._link_rows
            self.assertEqual([row['status'] for row in rows],['unchecked','ok','blocked'])
            check.assert_not_called()
            button=next(child for frame in window.winfo_children() for child in frame.winfo_children() if isinstance(child,app.ttk.Button))
            with patch('links.messagebox.askyesno',return_value=True):button.invoke()
            self.wait(lambda:rows[0]['status']=='broken')
            check.assert_called_once_with(URL)
            self.assertIn('404',window._link_table.item('0','values')[2])
        window.destroy()

    def test_night_pages_invert_the_rendered_page(self):
        def corner():return tuple(int(v) for v in self.w.tk.call(str(self.w.images[0]),'get',3,3))
        self.assertEqual(corner(),(255,255,255))
        self.w.toggle_night();self.pump()
        self.assertEqual(corner(),(0,0,0));self.assertTrue(self.w.night_var.get())
        saved=json.loads(self.data.joinpath('preferences.json').read_text('utf-8'))
        self.assertTrue(saved['night_pages'])
        self.w.toggle_night();self.pump()
        self.assertEqual(corner(),(255,255,255))

    def test_zoom_range_and_actual_size(self):
        self.w.zoom(99);self.pump();self.assertEqual(self.w.scale,app.MAX_ZOOM)
        self.w.zoom(-99);self.pump();self.assertEqual(self.w.scale,app.MIN_ZOOM)
        self.w.actual_size();self.pump();self.assertEqual(self.w.scale,1.0)
        self.assertFalse(self.w.fit_width)

    def test_progress_folder_writes_and_offers_another_devices_position(self):
        self.w.set_progress_folder(str(self.synced));self.pump()
        book=book_id(self.w.doc);store=ProgressFolder(self.synced,'This PC')
        self.w.preferences['progress_device']='This PC'
        self.w.goto_index(2);self.w.remember();self.pump()
        record=store.read(book,6)
        self.assertEqual((record['page'],record['name'],record['page_count']),(2,'sample.pdf',6))
        modified=(self.synced/SUBFOLDER/(book+'.json')).stat().st_mtime_ns
        self.w.remember();self.w.remember()
        self.assertEqual((self.synced/SUBFOLDER/(book+'.json')).stat().st_mtime_ns,modified)
        # Nothing is offered for this device's own record.
        self.assertIsNone(self.w.pull_progress());self.assertIsNone(self.w.progress_strip)
        tablet=ProgressFolder(self.synced,'Tablet')
        with patch('progress_sync.time.time',return_value=time.time()+30):tablet.write(book,4,.2,6,'sample.pdf')
        offer=self.w.pull_progress();self.pump()
        self.assertEqual((offer['page'],offer['device']),(4,'Tablet'))
        self.assertTrue(self.w.progress_strip.winfo_exists())
        # The other device's record is kept until the reader actually moves.
        self.w.remember();self.assertEqual(store.read(book,6)['device'],'Tablet')
        self.w.accept_progress_offer();self.pump()
        self.assertEqual(self.w.page,4);self.assertIsNone(self.w.progress_strip)
        self.assertIsNone(self.w.pull_progress())
        self.assertTrue(self.w.go_back());self.pump();self.assertEqual(self.w.page,2)

    def test_progress_offer_can_be_dismissed_and_follows_its_tab(self):
        self.w.preferences.update(progress_folder=str(self.synced),progress_device='This PC')
        book=book_id(self.w.doc);ProgressFolder(self.synced,'Tablet').write(book,5,0,6,'sample.pdf')
        self.w.pull_progress();self.pump()
        self.assertTrue(self.w.progress_strip.winfo_exists())
        self.w.show_home();self.pump();self.assertIsNone(self.w.progress_strip)
        self.w.cycle_tabs(1);self.pump();self.assertTrue(self.w.progress_strip.winfo_exists())
        self.w.dismiss_progress_offer();self.pump()
        self.assertIsNone(self.w.progress_strip);self.assertEqual(self.w.page,0)
        self.w.cycle_tabs(1);self.w.cycle_tabs(1);self.pump();self.assertIsNone(self.w.progress_strip)

    def test_reopening_a_book_offers_the_newer_remote_position(self):
        self.w.preferences.update(progress_folder=str(self.synced),progress_device='This PC')
        book=book_id(self.w.doc);self.w.close_tab(self.w.active_tab);self.pump()
        with patch('progress_sync.time.time',return_value=time.time()+120):ProgressFolder(self.synced,'Tablet').write(book,3,.5,6,'sample.pdf')
        self.w.open(str(self.path));self.pump()
        self.assertTrue(self.w.progress_strip and self.w.progress_strip.winfo_exists())
        self.assertEqual(self.w.page,0)
        self.w.accept_progress_offer();self.pump();self.assertEqual(self.w.page,3)

    def test_missing_progress_folder_never_interrupts_reading(self):
        self.w.preferences['progress_folder']=str(self.directory/'unplugged drive')
        self.assertIsNone(self.w.progress_store())
        self.w.goto_index(1);self.w.remember();self.w.progress_tick();self.pump()
        self.assertFalse(self.w.push_progress());self.assertIsNone(self.w.pull_progress())
        with self.assertRaises(ValueError):self.w.set_progress_folder(str(self.directory/'nope'))

    # ---- interface polish and right-panel tools ----
    def panel_dialog(self,action):
        import tkinter as tk
        before=set(self.w.winfo_children());self.w.guard(action);self.pump()
        return next(c for c in self.w.winfo_children() if c not in before and isinstance(c,tk.Toplevel))

    def test_every_icon_name_in_use_draws_something(self):
        import re
        import ui
        root=Path(app.__file__).parent;names=set()
        for name in ('app.py','workspace_ui.py','desktop_features.py','cloud_ui.py','editing_features.py','markup.py','advanced_tools.py'):
            text=(root/name).read_text('utf-8')
            names.update(re.findall(r"""(?:get_icon|tool_button)\([^)]*?,\s*'([a-z-]+)'""",text))
            names.update(re.findall(r"""\bicon\([\w.]+,\s*'([a-z-]+)'""",text))
        names.update(self.w.tool_buttons);names.update(('saveas','upload','cloud','info'))
        self.assertGreater(len(names),12)
        blank=[name for name in sorted(names) if ui.icon_image(name,'#000000',24).getbbox() is None]
        self.assertEqual(blank,[])
        self.assertEqual(ui.icon_image('open','#123456',32).size,(32,32))

    def test_checkboxes_and_radios_use_drawn_indicators(self):
        from tkinter import ttk
        style=ttk.Style(self.w)
        for name in ('TCheckbutton','TRadiobutton'):
            self.assertIn('Rounded',str(style.layout(name)),name)

    def test_dialogs_close_with_escape_and_open_over_the_main_window(self):
        window=self.panel_dialog(self.w.export_menu);self.w.update_idletasks()
        self.assertTrue(getattr(window,'_polished',False))
        x,y=window.winfo_rootx(),window.winfo_rooty()
        self.assertTrue(self.w.winfo_rootx()-40<=x<=self.w.winfo_rootx()+self.w.winfo_width())
        self.assertTrue(self.w.winfo_rooty()-80<=y<=self.w.winfo_rooty()+self.w.winfo_height())
        window.focus_force();self.pump();window.event_generate('<Escape>');self.pump()
        self.assertFalse(window.winfo_exists())

    def export_with(self,choice,**answers):
        from tkinter import ttk
        window=self.panel_dialog(self.w.export_menu);body=window.winfo_children()[0]
        [c for c in body.winfo_children() if isinstance(c,ttk.Radiobutton)][choice].invoke()
        go=next(c for f in body.winfo_children() for c in f.winfo_children() if isinstance(c,ttk.Button) and 'Export' in str(c.cget('text')))
        with patch('app.filedialog.asksaveasfilename',return_value=answers.get('file','')),patch('app.filedialog.askdirectory',return_value=answers.get('folder','')):go.invoke()
        self.pump();return window

    def test_export_writes_page_all_pages_and_text_then_closes(self):
        from PIL import Image
        target=self.directory/'one.png';window=self.export_with(0,file=str(target))
        self.assertFalse(window.winfo_exists());self.assertIn('one.png',self.w.status.get())
        with Image.open(target) as image:self.assertEqual(image.width,round(self.w.doc.page_sizes()[0][0]*2))
        folder=self.directory/'pages';folder.mkdir();self.export_with(1,folder=str(folder))
        self.assertEqual(len(list(folder.glob('*.png'))),len(self.w.doc))
        text=self.directory/'all.txt';self.export_with(2,file=str(text))
        self.assertIn('needle',text.read_text('utf-8').casefold())
        # Cancelling the file dialog keeps the export window open for another try.
        window=self.export_with(0);self.assertTrue(window.winfo_exists());window.destroy()

    def test_active_tool_is_marked_and_escape_puts_it_away(self):
        self.w.guard(lambda:self.w.shape_tool('rectangle'));self.pump();self.w.update_tool_state()
        marked=[key for key,button in self.w.tool_buttons.items() if button.instate(['selected'])]
        self.assertEqual(len(marked),1)
        self.w.cancel_tool();self.pump()
        self.assertIsNone(self.w.mode)
        self.assertFalse(any(button.instate(['selected']) for button in self.w.tool_buttons.values()))
        self.assertFalse(self.w.markup_popup)

    def test_right_panel_drawing_tools_each_leave_their_annotation(self):
        def kinds():return [str(a.get_object().get('/Subtype')) for a in self.w.doc.writer.pages[0].get('/Annots',[])]
        def drag(points):
            first,*rest=[self.pointer(0,x,y) for x,y in points];self.w.click(first)
            for event in rest:self.w.drag_text(event)
            self.w.release_text(rest[-1]);self.pump()
        for start,subtype,points in [(lambda:self.w.shape_tool('line'),'/Line',[(60,120),(150,150),(240,170)]),(lambda:self.w.shape_tool('rectangle'),'/Square',[(60,220),(150,250),(240,270)]),(self.w.highlight_options,'/Ink',[(60,330),(150,332),(240,334)])]:
            before=kinds().count(subtype);self.w.guard(start);self.pump();drag(points)
            self.assertEqual(kinds().count(subtype),before+1,subtype);self.w.cancel_tool();self.pump()
        self.w.guard(lambda:self.w.set_mode('comment'));event=self.pointer(0,300,500)
        with patch('app.simpledialog.askstring',return_value='note'):self.w.click(event);self.w.release_text(event)
        self.pump();self.assertEqual(kinds().count('/Text'),1)
        self.assertTrue(self.w.doc.dirty)
        for _ in range(4):self.w.undo();self.pump()
        self.assertEqual([k for k in kinds() if k!='/Link'],[])

    def test_right_panel_dialogs_open_themed(self):
        for action in (self.w.signature,self.w.ocr,self.w.encrypt,self.w.split_pdf,self.w.rotate_options):
            window=self.panel_dialog(action)
            self.assertTrue(getattr(window,'_polished',False),action.__name__)
            self.assertEqual(str(window.cget('bg')),self.w.palette()['bg'],action.__name__)
            window.destroy();self.pump()

    def test_signature_is_placed_from_the_dialog(self):
        from PIL import Image
        self.w.signature_image=Image.new('RGBA',(200,60),(20,40,90,255));self.w.mode='signature'
        event=self.pointer(0,200,120);self.w.click(event);self.w.release_text(event);self.pump()
        self.assertEqual(len(self.w.doc.signatures(0)),1)

    def test_ocr_falls_back_to_an_installed_language(self):
        from document_tools import best_ocr_language
        self.assertEqual(best_ocr_language('en-US',['zh-Hans-CN']),'zh-Hans-CN')
        self.assertEqual(best_ocr_language('en-US',['ja-JP','en-GB']),'en-GB')
        self.assertEqual(best_ocr_language('ja-JP',['ja-JP','en-GB']),'ja-JP')
        self.assertEqual(best_ocr_language('en-US',[]),'en-US')

    def test_cloud_window_hides_idle_progress_and_shows_sign_in_state(self):
        window=self.w.cloud_window();view=window._cloud_view;self.pump();view.refresh_controls()
        self.assertFalse(view.progress.winfo_manager())
        self.assertTrue(view.sign_in.winfo_manager());self.assertFalse(view.sign_out.winfo_manager())
        self.assertTrue(view.status_dot.find_all())
        self.assertTrue(view.empty.winfo_manager())
        self.w.cloud_busy_var.set(True);view.refresh_controls();self.assertTrue(view.progress.winfo_manager())
        self.w.cloud_busy_var.set(False);view.refresh_controls();self.assertFalse(view.progress.winfo_manager())
        window.destroy()

    def test_polish_strings_are_translated(self):
        for text in ('导出内容','全部文字为 TXT 文本','图片清晰度','导出…','已退出当前工具','识别语言','手写签名','可转换的文件'):
            for language in ('en','ja'):
                with patch.object(i18n,'language',language):self.assertNotEqual(i18n.tr(text),text,(text,language))


if __name__=='__main__':
    unittest.main()
