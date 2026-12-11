"""Verify multiple-document lifetime and reversible workspace controls."""
import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,desktop_features,i18n
from library import Library
from pypdf import PdfWriter

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.directory=Path(self.temp.name)
        self.patches=[patch('app.Library',side_effect=lambda:Library(self.directory)),patch.object(desktop_features,'DATA_DIR',self.directory),patch.object(i18n,'DATA_DIR',self.directory),patch.object(i18n,'language','en'),patch.object(sys,'argv',['app.py'])]
        for p in self.patches:p.start()
        self.window=app.App();self.window.withdraw()
        for name in ('one.pdf','two.pdf'):
            writer=PdfWriter()
            for index in range(3):writer.add_blank_page(width=400,height=500)
            writer.write(self.directory/name)
    def tearDown(self):
        self.window.cancel_render_jobs();self.window.destroy()
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()
    def test_markup_delete_redo_and_visual_width_presets(self):
        from types import SimpleNamespace
        from tkinter import ttk
        w=self.window;w.open(str(self.directory/'one.pdf'));w.update();w.cancel_render_jobs()
        w.positions={0:(0,0,400,500)};w.scale=1
        event=SimpleNamespace(x_root=100,y_root=100)
        for kind in ('marker','line','rectangle'):
            w.doc.draw_shape(0,[(50,100),(150,100 if kind!='rectangle' else 150)],kind,'#ffdf32',8)
            w.mode=None;self.assertTrue(w.select_markup_at((0,75,100),event))
            w.delete_selected_signature();self.assertEqual(len(w.doc.writer.pages[0].get('/Annots',[])),0)
            w.doc.undo();self.assertEqual(len(w.doc.writer.pages[0]['/Annots']),1)
            w.doc.redo();self.assertEqual(len(w.doc.writer.pages[0]['/Annots']),0)
        w.deiconify();w.mode='marker';w.show_markup_palette();w.update()
        def descendants(widget):return [item for child in widget.winfo_children() for item in [child,*descendants(child)]]
        self.assertEqual(list(w.markup_popup.width_buttons),[6,10,14,20])
        w.markup_popup.width_buttons[6].invoke();w.update();self.assertEqual(w.preferences['marker_width'],6)
        self.assertTrue(w.markup_popup.width_buttons[6].instate(['selected']))
        self.assertEqual(i18n.tr('复制'),'Copy')
        w.hide_markup_palette();w.hand_tool()
        with patch.object(w.canvas,'scan_mark') as mark,patch.object(w.canvas,'scan_dragto') as drag:
            pointer=SimpleNamespace(x=30,y=40);w.click(pointer);w.drag_text(pointer);mark.assert_called_once();drag.assert_called_once()

    def test_menu_and_centered_footer_survive_fullscreen(self):
        w=self.window;w.deiconify();w.geometry('1300x1000');w.update();ready=app.tk.BooleanVar();w.after(150,lambda:ready.set(True));w.wait_variable(ready);w.update()
        self.assertEqual(str(w.cget('menu')),str(w.main_menu))
        controls=w.bottom_page_controls
        self.assertLessEqual(abs(controls.winfo_x()+controls.winfo_width()/2-w.status_bar.winfo_width()/2),2)
        w.status.set('Long status message '*30);w.update()
        self.assertLessEqual(abs(controls.winfo_x()+controls.winfo_width()/2-w.status_bar.winfo_width()/2),2)
        w.fullscreen();w.update();self.assertEqual(str(w.cget('menu')),'')
        w.fullscreen();w.update();self.assertEqual(str(w.cget('menu')),str(w.main_menu))

    def test_collapsed_ribbon_removes_entire_blank_container(self):
        w=self.window;w.deiconify();w.geometry('1300x1000');w.update()
        w.toggle_toolbars();w.update();self.assertFalse(w.toolbar_dock.winfo_manager())
        self.assertEqual(w.toolbar_toggle.master,w.ribbon_strip)
        w.fullscreen();w.fullscreen(False);w.update();self.assertFalse(w.toolbar_dock.winfo_manager())
        w.toggle_toolbars();w.update();self.assertEqual(w.toolbar_dock.winfo_manager(),'pack')
        self.assertLessEqual(w.group_shells['file'].winfo_reqheight(),52)

    def test_office_presets_preserve_page_and_collapse_preference(self):
        from themes import THEMES,readable
        w=self.window;w.open(str(self.directory/'one.pdf'));w.goto_index(1)
        for key in ('office_green','office_white','office_gray','office_black'):
            w.select_theme(key);w.update();self.assertEqual(w.page,1)
            self.assertEqual(w.preferences['theme'],key)
            button=w.ribbon_buttons['insert'];self.assertEqual(button.cget('fg'),readable(THEMES[key]['panel']))
        w.toggle_toolbars();w.select_theme('office_green');w.update();self.assertFalse(w.toolbar_dock.winfo_manager())

    def test_compact_header_has_no_gap_after_collapsing_and_resizing(self):
        w=self.window;w.deiconify();w.geometry('1300x1000');w.update()
        ready=app.tk.BooleanVar();w.after(150,lambda:ready.set(True));w.wait_variable(ready);w.update()
        w.toggle_toolbars();w.update()
        self.assertEqual(w.ribbon_strip.winfo_height(),26)
        self.assertEqual(w.tab_canvas.winfo_height(),30)
        self.assertEqual(w.body.winfo_y(),w.ribbon_strip.winfo_y()+w.ribbon_strip.winfo_height())
        w.geometry('1200x900');w.update();self.assertFalse(w.toolbar_dock.winfo_manager())
        self.assertEqual(w.body.winfo_y(),w.ribbon_strip.winfo_y()+w.ribbon_strip.winfo_height())
        w.toggle_toolbars();w.update();self.assertEqual(w.toolbar_dock.winfo_manager(),'pack')
        self.assertTrue(w.toolbar_dock.grid_propagate())

    def test_single_row_ribbon_has_no_reserved_empty_second_row(self):
        w=self.window;w.deiconify();w.geometry('1300x1000');w.update()
        w.select_ribbon('draw');w.update()
        self.assertEqual(int(w.toolbar_dock.grid_rowconfigure(1)['minsize']),0)
        self.assertLessEqual(w.toolbar_dock.winfo_reqheight(),58)
        w.toolbar_dock.grid_rowconfigure(3,minsize=46)
        w.select_ribbon('home');w.select_ribbon('draw');w.update()
        self.assertEqual(int(w.toolbar_dock.grid_rowconfigure(3)['minsize']),0)
        self.assertLessEqual(w.toolbar_dock.winfo_reqheight(),58)

    def test_floating_icons_survive_collapse_and_close_docks(self):
        w=self.window;w.deiconify();w.geometry('1300x1000');w.update()
        w.select_ribbon('draw');w.float_group('editing',200,200);w.update()
        floating=w.floating_groups['editing'];self.assertFalse(w.toolbar_dock.winfo_manager());w.toggle_toolbars();w.update()
        self.assertTrue(floating.winfo_viewable());self.assertFalse(w.toolbar_dock.winfo_manager())
        self.assertTrue(all(button.winfo_viewable() for button in floating._clones))
        w.tk.call(floating.protocol('WM_DELETE_WINDOW'));w.update()
        self.assertNotIn('editing',w.floating_groups);self.assertNotIn('editing',w.preferences.get('hidden_groups',[]))
        self.assertNotIn('editing',w.preferences.get('floating_toolbars',{}))
        w.toggle_toolbars();w.update();self.assertTrue(w.group_shells['editing'].winfo_ismapped())

    def test_office_colorful_icons_use_button_surface_contrast(self):
        w=self.window
        with patch('app.icon',wraps=app.icon) as make_icon:
            w.select_theme('office_green');w.update()
            self.assertTrue(make_icon.call_args_list)
            self.assertTrue(all(call.args[2]==w.palette()['text'] for call in make_icon.call_args_list))
            self.assertNotEqual(w.palette()['text'],w.palette()['panel_text'])
        w.float_group('editing',200,200);w.update()
        self.assertTrue(all(button.cget('image') for button in w.floating_groups['editing']._clones))

    def test_click_select_delete_in_each_drawing_mode(self):
        from types import SimpleNamespace
        w=self.window;w.open(str(self.directory/'one.pdf'));w.update();w.cancel_render_jobs()
        w.positions={0:(0,0,400,500)};w.scale=1
        event=SimpleNamespace(x=75,y=400,x_root=100,y_root=150)
        for kind in ('marker','line','rectangle'):
            w.doc.draw_shape(0,[(50,100),(150,100 if kind!='rectangle' else 150)],kind,'#ffdf32',8)
            before=w.doc.data();w.mode=kind
            with patch.object(w,'text_point',return_value=(0,75,100)):
                w.click(event);w.finish_text(event)
            self.assertEqual(w.doc.data(),before);self.assertIsNotNone(w.markup_selection)
            self.assertEqual(w.mode,kind);self.assertTrue(w.signature_popup.winfo_exists())
            w.delete_selected_signature();self.assertEqual(len(w.doc.writer.pages[0]['/Annots']),0)
            w.doc.undo();self.assertEqual(len(w.doc.writer.pages[0]['/Annots']),1)
            w.doc.redo();self.assertEqual(len(w.doc.writer.pages[0]['/Annots']),0)
        w.mode='line'
        with patch.object(w,'text_point',side_effect=[(0,40,100),(0,180,100)]):
            w.click(event);w.finish_text(event)
        self.assertEqual(len(w.doc.writer.pages[0]['/Annots']),1);self.assertIsNone(w.markup_selection)
        w.mode='select'
        with patch.object(w,'text_point',return_value=(0,75,100)):
            w.click(event);w.finish_text(event)
        self.assertIsNotNone(w.markup_selection)

    def test_saved_marks_delete_through_canvas_mouse_and_key_events(self):
        w=self.window;w.open(str(self.directory/'one.pdf'));w.update();w.cancel_render_jobs()
        for kind in ('marker','line','rectangle'):
            w.doc.draw_shape(0,[(50,100),(150,100 if kind!='rectangle' else 150)],kind,'#ffdf32',8)
        saved=self.directory/'marked.pdf';w.doc.save(saved);w.open(str(saved))
        w.deiconify();w.geometry('1200x900');w.update();w.cancel_render_jobs()
        w.positions={0:(0,0,400,500)};w.scale=1
        for kind in ('rectangle','line','marker'):
            w.mode=kind;count=len(w.doc.writer.pages[0]['/Annots'])
            with patch.object(w,'text_point',return_value=(0,75,100)):
                w.canvas.event_generate('<Button-1>',x=75,y=400)
                w.canvas.event_generate('<ButtonRelease-1>',x=75,y=400)
            w.update();self.assertIsNotNone(w.markup_selection)
            w.canvas.focus_force();w.update();w.canvas.event_generate('<Delete>');w.update()
            self.assertEqual(len(w.doc.writer.pages[0]['/Annots']),count-1)
        w.doc.save(saved);self.assertFalse(app.Document(saved).writer.pages[0].get('/Annots'))

    def test_rounded_controls_have_uniform_toolbar_size(self):
        from tkinter import ttk
        w=self.window;w.update_idletasks()
        buttons=[b for group in w.tool_groups.values() for b in group.winfo_children() if isinstance(b,ttk.Button)]
        self.assertTrue(buttons);self.assertEqual(len({b.winfo_reqheight() for b in buttons}),1)
        self.assertTrue(w._rounded_images)
        self.assertLessEqual(max(b.winfo_reqwidth() for b in buttons if not str(b.cget('text'))),44)
        self.assertLessEqual(max(b.winfo_reqheight() for b in buttons),44)
        self.assertEqual({int(shell.cget('height')) for shell in w.group_shells.values()},{52})
    def test_marker_snaps_shapes_and_selection_palette(self):
        from types import SimpleNamespace
        from document_tools import add_ocr_layer
        w=self.window;w.open(str(self.directory/'one.pdf'));w.update();w.cancel_render_jobs()
        add_ocr_layer(w.doc,0,[dict(text='Simple',x=30,y=40,width=90,height=20)],(400,500),'en-US')
        w.positions={0:(0,0,400,500)};w.scale=1;w.canvas.configure(scrollregion=(0,0,400,500));w.canvas.xview_moveto(0);w.canvas.yview_moveto(0)
        start=SimpleNamespace(x=40,y=53);end=SimpleNamespace(x=115,y=55)
        w.mode=None;w.hover_text(start);self.assertEqual(str(w.canvas.cget('cursor')),'xterm')
        w.mode='marker';w.hover_text(start);self.assertTrue(w.canvas.find_withtag('marker_cursor'))
        w.click(start);w.finish_text(end);annotations=w.doc.writer.pages[0]['/Annots'];self.assertEqual(str(annotations[-1].get_object()['/Subtype']),'/Ink');self.assertTrue(6<=float(annotations[-1].get_object()['/BS']['/W'])<=48)
        ink=annotations[-1].get_object()['/InkList'][0];self.assertEqual(ink[1],ink[3])
        w.show_markup_palette();self.assertTrue(w.markup_popup.winfo_exists())
        for kind,subtype in [('line','/Line'),('rectangle','/Square')]:
            w.positions={0:(0,0,400,500)};w.canvas.yview_moveto(0);w.mode=kind;w.click(start);w.finish_text(end)
            self.assertEqual(str(w.doc.writer.pages[0]['/Annots'][-1].get_object()['/Subtype']),subtype)
        w.doc.save(self.directory/'shapes.pdf');self.assertTrue((self.directory/'shapes.pdf').exists());w.doc.undo()
    def test_transient_ocr_saves_without_dirtying_reading(self):
        import time
        from reportlab.pdfgen import canvas
        from PIL import Image
        from io import BytesIO
        image=Image.new('RGB',(200,200),'white');image.save(self.directory/'scan.png')
        c=canvas.Canvas(str(self.directory/'scan.pdf'),pagesize=(400,500));c.drawImage(str(self.directory/'scan.png'),0,0,width=400,height=500);c.save()
        w=self.window;w.open(str(self.directory/'scan.pdf'));w.cancel_render_jobs()
        with patch('reading.recognize',return_value={'words':[dict(text='Recognized',x=20,y=20,width=100,height=20)],'text':'Recognized'}):
            w.start_auto_ocr(w.doc,0)
            limit=time.time()+5
            while w._auto_ocr_busy and time.time()<limit:w.update();time.sleep(.01)
        self.assertIn(0,w.doc.ocr_cache);self.assertFalse(w.doc.dirty)
        from document_tools import selectable_characters
        self.assertTrue(selectable_characters(w.doc,0));w.doc.save(self.directory/'recognized.pdf')
        from pypdf import PdfReader
        self.assertIn('Recognized',PdfReader(self.directory/'recognized.pdf').pages[0].extract_text())
        self.assertFalse(w.doc.dirty)
    def test_independent_display_options_and_fit_height(self):
        w=self.window;w.open(str(self.directory/'one.pdf'));w.update();w.cancel_render_jobs()
        w.display_columns.set('double');w.display_scroll.set('continuous');w.apply_display_options();self.assertEqual(w.view.get(),'双页连续')
        w.display_scroll.set('paged');w.apply_display_options();self.assertEqual(w.view.get(),'双页')
        w.display_columns.set('single');w.apply_display_options();self.assertEqual(w.view.get(),'单页')
        w.fit_height();self.assertEqual(w.fit_mode,'height');self.assertFalse(w.fit_width)
        self.assertAlmostEqual(w.scale,(w.canvas.winfo_height()-56)/500)
        w.fit();self.assertTrue(w.fit_width);self.assertEqual(w.fit_mode,'width')
    def test_floating_toolbar_controls_visibility_and_restore(self):
        from tkinter import ttk
        w=self.window;w.open(str(self.directory/'one.pdf'));w.update();w.cancel_render_jobs()
        w.float_group('editing',200,200);w.update_idletasks();self.assertIn('editing',w.floating_groups)
        self.assertFalse(w.group_shells['editing'].winfo_manager())
        buttons=[b for b in w.floating_groups['editing']._clones if isinstance(b,ttk.Button)]
        buttons[3].invoke();self.assertEqual(w.mode,'line');self.assertTrue(w.markup_popup.winfo_exists())
        w.preferences['drawing_width']=7
        from types import SimpleNamespace
        w.positions={0:(0,0,400,500)};w.scale=1;w.canvas.configure(scrollregion=(0,0,400,500));w.canvas.yview_moveto(0)
        w.click(SimpleNamespace(x=20,y=20));w.finish_text(SimpleNamespace(x=90,y=90))
        self.assertEqual(float(w.doc.writer.pages[0]['/Annots'][-1].get_object()['/BS']['/W']),7)
        w.collapse_group('file');w.set_group_visible('zoom',False);w.toggle_toolbars();w.save_preferences()
        w.destroy();self.window=app.App();w=self.window;w.withdraw();w.update()
        self.assertIn('editing',w.floating_groups);self.assertIn('file',w.preferences['collapsed_groups']);self.assertIn('zoom',w.preferences['hidden_groups']);self.assertTrue(w.preferences['toolbars_collapsed'])
        w.toggle_toolbars();w.select_ribbon('draw');w.dock_group('editing');self.assertTrue(w.group_shells['editing'].winfo_manager())
        w.set_group_visible('zoom',True);self.assertNotIn('zoom',w.preferences['hidden_groups'])
        w.switch_language('ja');w.update();self.assertTrue(w.group_shells['editing'].winfo_exists())
    def test_ribbon_tabs_filter_groups_and_restore(self):
        w=self.window;w.update();self.assertEqual(str(w.cget('menu')),str(w.main_menu))
        w.select_ribbon('insert');self.assertTrue(w.group_shells['insert'].winfo_manager());self.assertFalse(w.group_shells['file'].winfo_manager())
        w.select_ribbon('view');self.assertTrue(w.group_shells['layout'].winfo_manager())
        w.select_ribbon('draw');w.destroy();self.window=app.App();self.window.withdraw();self.window.update();self.assertEqual(self.window.ribbon_key,'draw')
    def test_bookmarks_save_rename_delete_and_bottom_navigation(self):
        from bookmarks import outline_entries
        from pypdf import PdfReader
        w=self.window;w.open(str(self.directory/'one.pdf'));w.goto_index(1)
        with patch('bookmarks.simpledialog.askstring',return_value='Chapter'):w.add_bookmark()
        entries=outline_entries(w.doc);self.assertEqual(entries[0]['page'],1)
        w.bookmark_tree.selection_set(entries[0]['key'])
        with patch('bookmarks.simpledialog.askstring',return_value='Renamed'):w.rename_bookmark()
        w.doc.save(self.directory/'bookmark.pdf');self.assertEqual(PdfReader(self.directory/'bookmark.pdf').outline[0].title,'Renamed')
        w.page_entry.set('3');w.go_to_page(from_entry=True);self.assertEqual(w.page,2);self.assertEqual(w.bottom_page_total.get(),'/ 3')
        w.jump_bookmark();self.assertEqual(w.page,1)
        w.delete_bookmark();self.assertFalse(outline_entries(w.doc));w.doc.undo();self.assertEqual(outline_entries(w.doc)[0]['title'],'Renamed')
    def test_shapes_have_visible_property_windows(self):
        w=self.window;w.open(str(self.directory/'one.pdf'));w.deiconify();w.update()
        for kind in ('line','rectangle'):
            w.shape_tool(kind);w.update();self.assertTrue(w.markup_popup.winfo_viewable());self.assertFalse(w.markup_popup.overrideredirect());self.assertTrue(w.markup_popup.attributes('-topmost'))
    def test_existing_comment_opens_edits_and_signature_selection_deletes(self):
        from types import SimpleNamespace
        from PIL import Image
        from tkinter import ttk
        w=self.window;w.open(str(self.directory/'one.pdf'));w.doc.comment(0,'Existing note',30,400);w.refresh();w.update();w.cancel_render_jobs()
        w.positions={0:(0,0,400,500)};w.scale=1;w.canvas.configure(scrollregion=(0,0,400,500));w.canvas.yview_moveto(0);w.mode=None
        w.click(SimpleNamespace(x=40,y=90));window=w.comment_window
        def children(widget):
            return [child for c in widget.winfo_children() for child in [c,*children(c)]]
        text=next(c for c in children(window) if isinstance(c,app.tk.Text));self.assertIn('Existing note',text.get('1.0','end'))
        text.delete('1.0','end');text.insert('1.0','Updated note');next(c for c in children(window) if isinstance(c,ttk.Button) and str(c.cget('style'))=='Accent.TButton').invoke()
        self.assertEqual(str(w.doc.writer.pages[0]['/Annots'][0].get_object()['/Contents']),'Updated note')
        w.doc.add_signature(0,Image.new('RGBA',(50,20),'black'),100,300,50,20);w.doc.save(self.directory/'signed.pdf');w.open(str(self.directory/'signed.pdf'));w.update();w.cancel_render_jobs()
        w.positions={0:(0,0,400,500)};w.scale=1;w.canvas.configure(scrollregion=(0,0,400,500));w.canvas.yview_moveto(0)
        w.click(SimpleNamespace(x=120,y=190));self.assertTrue(w.signature_selection);w.delete_selected_signature();self.assertFalse(w.doc.signatures(0));w.doc.undo();self.assertTrue(w.doc.signatures(0))
        tab_frames=w.tab_content.winfo_children();self.assertEqual(tab_frames[0].winfo_reqwidth(),80);self.assertEqual({frame.winfo_reqwidth() for frame in tab_frames[1:]},{156})
    def test_save_overwrites_current_file_without_a_dialog(self):
        from pypdf import PdfReader
        w=self.window;path=self.directory/'one.pdf';w.open(str(path));w.doc.add_text(0,'Saved directly',20,50)
        with patch('app.filedialog.asksaveasfilename',side_effect=AssertionError('Save must not prompt')):w.save()
        self.assertIn('Saved directly',PdfReader(path).pages[0].extract_text());self.assertFalse(w.doc.dirty);self.assertEqual(w.doc.path,path)
        copy=self.directory/'copy.pdf'
        with patch('app.filedialog.asksaveasfilename',return_value=str(copy)):w.save_as()
        self.assertEqual(w.doc.path,copy);self.assertTrue(copy.exists())
    def test_navigation_keeps_requested_page_when_multiple_pages_fit(self):
        w=self.window;w.open(str(self.directory/'one.pdf'));w.scale=.3;w.fit_width=False;w.refresh(jump=True);w.goto_index(2)
        self.assertEqual(w.page,2);key=w.active_tab;w.show_home();w.activate_tab(key);self.assertEqual(w.page,2)
    def test_drag_selects_ocr_text_and_highlight_is_one_undo_action(self):
        from types import SimpleNamespace
        from document_tools import add_ocr_layer
        w=self.window;w.open(str(self.directory/'one.pdf'));w.update();w.cancel_render_jobs()
        add_ocr_layer(w.doc,0,[dict(text='Simple',x=30,y=40,width=90,height=20)],(400,500),'en-US')
        w.positions={0:(0,0,400,500)};w.scale=1;w.canvas.configure(scrollregion=(0,0,400,500));w.canvas.xview_moveto(0);w.canvas.yview_moveto(0)
        start=SimpleNamespace(x=20,y=30);end=SimpleNamespace(x=150,y=90)
        w.mode='select';w.click(start);w.finish_text(end);self.assertEqual(w.selected_text,'Simple')
        w.copy_selection();self.assertEqual(w.clipboard_get(),'Simple')
        previous=len(w.doc.history);w.mode='text_highlight';w.click(start);w.finish_text(end)
        self.assertEqual(len(w.doc.history),previous+1);self.assertTrue(w.doc.writer.pages[0].get('/Annots'))
        w.doc.undo();self.assertFalse(w.doc.writer.pages[0].get('/Annots'))
    def test_tabs_keep_edits_and_reading_state(self):
        w=self.window;w.open(str(self.directory/'one.pdf'));first=w.active_tab;doc=w.doc;w.goto_index(1);doc.add_text(0,'Unfinished',20,50)
        with patch('app.messagebox.askyesno',side_effect=AssertionError('New tab must not discard edits')):w.open(str(self.directory/'two.pdf'))
        second=w.active_tab;w.goto_index(2);w.show_home();self.assertIsNone(w.doc)
        w.activate_tab(first);self.assertIs(w.doc,doc);self.assertEqual(w.page,1);self.assertTrue(w.doc.dirty);self.assertEqual(len(w.doc.history),1)
        w.activate_tab(second);self.assertEqual(w.page,2);self.assertFalse(w.doc.dirty)
        w.open(str(self.directory/'one.pdf'));self.assertEqual(w.active_tab,first);self.assertEqual(len(w.sessions),2)
    def test_cancel_close_and_exit_preserves_document(self):
        w=self.window;w.open(str(self.directory/'one.pdf'));key=w.active_tab;w.doc.add_text(0,'Edit',20,50)
        with patch('workspace_ui.messagebox.askyesno',return_value=False):
            w.close_tab(key);self.assertIn(key,w.sessions);self.assertFalse(w.confirm_close_workspace())
    def test_group_movement_persists_without_losing_groups(self):
        w=self.window;w.move_group('zoom',1,0);self.assertEqual(w.group_rows[1][0],'zoom')
        self.assertEqual(sum((row.count('zoom') for row in w.group_rows)),1)
        self.assertEqual(desktop_features.preferences()['toolbar_groups'],w.group_rows)
    def test_fullscreen_restores_document_and_sidebars(self):
        w=self.window;w.open(str(self.directory/'one.pdf'));doc=w.doc;w.fullscreen(True)
        self.assertTrue(w.toolbar_dock.winfo_manager());self.assertFalse(w.tab_strip.winfo_manager());self.assertFalse(w.status_bar.winfo_manager());self.assertFalse(w.right_panel.winfo_manager())
        w.fullscreen(False);self.assertIs(w.doc,doc);self.assertTrue(w.tab_strip.winfo_manager());self.assertTrue(w.right_panel.winfo_manager())

if __name__=='__main__':unittest.main()

