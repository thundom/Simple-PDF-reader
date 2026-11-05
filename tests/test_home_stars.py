"""Exercise Home stars through real isolated Tk controls and document tabs."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app
import desktop_features
import i18n
from library import Library
from reportlab.pdfgen import canvas


def descendants(widget):
    return [item for child in widget.winfo_children() for item in [child,*descendants(child)]]


class HomeStarTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory()
        self.directory=Path(self.temporary.name)
        self.data=self.directory/'Data';self.data.mkdir()
        self.paths=[]
        for number in range(12):
            path=self.directory/f'Reading book {number+1}.pdf'
            writer=canvas.Canvas(str(path),pagesize=(400,500))
            writer.setTitle(f'Distinct Home fixture {number+1}')
            for page in range(3):
                writer.drawString(40,430,f'Book {number+1}, page {page+1}')
                writer.showPage()
            writer.save();self.paths.append(path)
        self.library=Library(self.data)
        self.library.remember(self.paths[0],2,1.25,'单页',.3)
        self.library.remember(self.paths[1],1,1.1,'双页',.1)
        for record in self.library.books.values():record['updated']=1 if record['path']==str(self.paths[0].resolve()) else 2
        self.data.joinpath('preferences.json').write_text(json.dumps({'auto_ocr':False,'restore_position':True,'theme':'cupertino_light'}),'utf-8')
        self.patches=[patch('app.Library',return_value=self.library),patch.object(desktop_features,'DATA_DIR',self.data),patch.object(i18n,'DATA_DIR',self.data),patch.object(i18n,'language','en'),patch.object(sys,'argv',['app.py'])]
        for item in self.patches:item.start()
        self.window=app.App();self.window.geometry('1260x1000')
        self.callback_errors=[]
        self.window.report_callback_exception=lambda kind,value,trace:self.callback_errors.append(f'{kind.__name__}: {value}')
        self.event_time=10000
        self.settle()

    def tearDown(self):
        self.window.cancel_render_jobs()
        if hasattr(self.window,'home_thumbnails'):
            self.window.home_thumbnails.close()
            # Let the isolated worker release fixture file handles before cleanup.
            self.window.home_thumbnails._executor.shutdown(wait=True,cancel_futures=True)
        self.window.destroy()
        for item in reversed(self.patches):item.stop()
        self.temporary.cleanup()

    def settle(self,delay=70):
        self.window.update()
        ready=app.tk.BooleanVar(master=self.window)
        self.window.after(delay,lambda:ready.set(True));self.window.wait_variable(ready)
        self.window.update()
        self.assertFalse(self.callback_errors,'; '.join(self.callback_errors))

    def home(self):
        return self.window.home_frame._library_view

    def row_for(self,path):
        table=self.home().table
        return next(row for row in table.get_children() if table.item(row,'values')[3]==str(path.resolve()))

    def star_coordinates(self,path):
        table=self.home().table;row=self.row_for(path);table.see(row);self.settle(20)
        box=table.bbox(row,'#0');self.assertTrue(box)
        x,y,width,height=box
        point=(x+width//2,y+height//2)
        self.assertEqual(table.identify_row(point[1]),row)
        self.assertEqual(table.identify_column(point[0]),'#0')
        return point

    def send_click(self,point,time):
        table=self.home().table;x,y=point
        table.event_generate('<ButtonPress-1>',x=x,y=y,time=time)
        table.event_generate('<ButtonRelease-1>',x=x,y=y,time=time+1)
        self.settle(20)

    def test_star_column_click_toggles_without_opening_pdf(self):
        point=self.star_coordinates(self.paths[0])
        original=self.paths[0].read_bytes()
        with patch.object(self.window,'open') as opened:
            self.send_click(point,self.event_time)
            self.assertTrue(self.library.is_starred(self.paths[0]))
            self.assertEqual(self.home().star_button.cget('text'),'Remove star')
            self.send_click(point,self.event_time+1000)
            self.assertFalse(self.library.is_starred(self.paths[0]))
            self.assertEqual(self.home().star_button.cget('text'),'Add star')
            opened.assert_not_called()
        self.assertIsNone(self.window.doc)
        self.assertEqual(self.paths[0].read_bytes(),original)

    def test_double_click_star_column_never_opens_document(self):
        point=self.star_coordinates(self.paths[0])
        with patch.object(self.window,'open') as opened:
            self.send_click(point,self.event_time)
            # Tk rejects generated Double modifiers, and synthetic press pairs
            # can remain two singles. Exercise the real bound double handler
            # against the actual star column coordinates instead.
            self.assertTrue(self.home().table.bind('<Double-1>'))
            result=self.home().double_click(SimpleNamespace(x=point[0],y=point[1]))
            self.assertEqual(result,'break')
            opened.assert_not_called()
        self.assertIsNone(self.window.doc)
        self.assertTrue(self.library.is_starred(self.paths[0]))

    def test_see_all_shows_starred_entries_outside_recent_list(self):
        for path in self.paths[:3]:self.library.set_starred(path,True,{'page':1})
        self.home().populate();self.settle()
        self.assertTrue(self.home().starred_area.winfo_viewable())
        see_all=next(widget for widget in descendants(self.home().starred_area) if isinstance(widget,app.ttk.Button) and widget.cget('text')=='See all')
        see_all.invoke();self.settle()
        self.assertEqual(self.home().view,'starred')
        self.assertEqual(self.window.home_library_view,'starred')
        self.assertEqual({item['path'] for item in self.window.home_items},{str(path.resolve()) for path in self.paths[:3]})
        self.assertFalse(self.home().remove_button.winfo_manager())

    def test_remove_recent_retains_star_and_resumes_saved_page(self):
        self.send_click(self.star_coordinates(self.paths[0]),self.event_time)
        self.home().remove_button.invoke();self.settle()
        self.assertNotIn(str(self.paths[0].resolve()),{item['path'] for item in self.window.home_items})
        self.assertTrue(self.library.is_starred(self.paths[0]))
        self.home().tabs['starred'].invoke();self.settle()
        row=self.row_for(self.paths[0]);self.home().table.selection_set(row);self.settle(20)
        self.home().continue_button.invoke();self.settle()
        self.window.cancel_render_jobs()
        self.assertEqual(self.window.doc.path.resolve(),self.paths[0].resolve())
        self.assertEqual(self.window.page,2)
        self.assertEqual(self.window.view.get(),'单页')

    def test_viewer_star_toggle_preserves_dirty_history_and_pdf_bytes(self):
        self.window.open(self.paths[0]);self.settle();self.window.cancel_render_jobs()
        document=self.window.doc
        for edited in (False,True):
            if edited:document.add_text(0,'Unsaved fixture edit',40,350)
            dirty=document.dirty;history=tuple(document.history);future=tuple(document.future)
            saved=self.paths[0].read_bytes();in_memory=document.data()
            for expected in (True,False):
                self.window.toggle_file_star(self.paths[0]);self.settle(20)
                self.assertEqual(self.library.is_starred(self.paths[0]),expected)
                self.assertEqual(document.dirty,dirty)
                self.assertEqual(tuple(document.history),history)
                self.assertEqual(tuple(document.future),future)
                self.assertEqual(document.data(),in_memory)
                self.assertEqual(self.paths[0].read_bytes(),saved)

    def test_home_and_pdf_tab_widths_stay_compact_with_stars(self):
        self.window.open(self.paths[0]);self.window.open(self.paths[1]);self.settle()
        self.window.toggle_file_star(self.paths[0]);self.settle()
        tabs=self.window.tab_content.winfo_children()
        self.assertEqual([tab.winfo_width() for tab in tabs],[80,156,156])
        self.assertEqual(len(self.window.sessions),2)
        self.assertEqual(sum(isinstance(child,app.tk.Button) for child in tabs[1].winfo_children()),3)

    def test_many_stars_keep_action_bar_visible_in_small_window(self):
        for number,path in enumerate(self.paths):self.library.set_starred(path,True,{'page':number%3})
        self.home().populate();self.settle()
        self.assertTrue(self.home().starred_area.winfo_manager())
        for geometry in ('1280x850','940x700','940x600'):
            self.window.geometry(geometry);self.settle()
            view=self.home();card=view.card
            for button in (view.continue_button,view.star_button,view.remove_button):
                self.assertTrue(button.winfo_viewable(),geometry)
                self.assertGreaterEqual(button.winfo_rooty(),card.winfo_rooty())
                self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),card.winfo_rooty()+card.winfo_height()-5,geometry)
                self.assertLessEqual(button.winfo_rootx()+button.winfo_width(),card.winfo_rootx()+card.winfo_width()-5,geometry)
            if card.winfo_height()<520:self.assertFalse(view.starred_area.winfo_manager(),geometry)
            if geometry=='1280x850':self.assertGreaterEqual(view.table.winfo_height(),180)
        self.assertLess(self.home().card.winfo_height(),430)

    def test_home_star_controls_update_in_english_chinese_japanese(self):
        expected={'en':('Recent files','Starred','Add star','See all'),'zh':('最近阅读','星标文件','添加星标','查看全部'),'ja':('最近のファイル','スター付き','スターを付ける','すべて表示')}
        self.library.set_starred(self.paths[0],True)
        for language,labels in expected.items():
            self.window.switch_language(language);self.settle()
            view=self.home()
            self.assertEqual(view.tabs['recent'].cget('text'),labels[0])
            self.assertEqual(view.tabs['starred'].cget('text'),labels[1])
            self.assertEqual(view.star_button.cget('text'),labels[2])
            self.assertTrue(any(isinstance(widget,app.ttk.Button) and widget.cget('text')==labels[3] for widget in descendants(view.starred_area)))
            self.assertTrue(self.library.is_starred(self.paths[0]))
            self.assertEqual(view.table.heading('#0','text'),i18n.tr('星标'))


if __name__=='__main__':unittest.main()
