"""Real dock controls and idle timers preserve navigation and floating tools."""
import json
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,desktop_features,i18n
from library import Library


class ToolbarIdleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)
        self.patches=[patch('app.Library',side_effect=lambda:Library(self.path)),patch.object(desktop_features,'DATA_DIR',self.path),patch.object(i18n,'DATA_DIR',self.path),patch.object(i18n,'language','en'),patch.object(sys,'argv',['app.py'])]
        for item in self.patches:item.start()
        self.w=app.App();self.w.geometry('1100x780');self.w.update()
    def tearDown(self):
        self.w.destroy()
        for item in reversed(self.patches):item.stop()
        self.temp.cleanup()
    def enable(self,seconds=3):
        with patch('toolbar_idle.time.monotonic',return_value=100):self.w.set_toolbar_auto_hide(True,seconds)
    def check(self,now):
        job=getattr(self.w,'_toolbar_idle_job',None)
        if job:self.w.after_cancel(job);self.w._toolbar_idle_job=None
        with patch('toolbar_idle.time.monotonic',return_value=now):self.w.check_toolbar_idle()
    def test_left_button_is_visible_and_invokable_after_manual_collapse(self):
        w=self.w;self.assertFalse(w.preferences.get('toolbar_auto_hide',False))
        self.assertEqual(w.toolbar_toggle.pack_info()['side'],'left')
        self.assertLessEqual(w.toolbar_toggle.winfo_x(),8)
        self.assertEqual(w.toolbar_toggle.cget('text'),'⌃ Hide toolbar')
        w.toolbar_toggle.invoke();w.update()
        self.assertFalse(w.toolbar_dock.winfo_manager());self.assertTrue(w.toolbar_toggle.winfo_viewable())
        self.assertEqual(w.toolbar_toggle.cget('text'),'⌄ Show toolbar')
        w.toolbar_toggle.invoke();w.update();self.assertEqual(w.toolbar_dock.winfo_manager(),'pack')
    def test_default_three_seconds_hides_without_replacing_manual_preference(self):
        self.enable();self.check(102.9);self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack')
        with patch.object(self.w,'save_preferences') as save:self.check(103.1);save.assert_not_called()
        self.w.update();self.assertFalse(self.w.toolbar_dock.winfo_manager())
        self.assertFalse(self.w.preferences.get('toolbars_collapsed',False))
        self.assertTrue(self.w.toolbar_toggle.winfo_viewable())
        self.assertEqual(self.w.body.winfo_y(),self.w.ribbon_strip.winfo_y()+self.w.ribbon_strip.winfo_height())
        with patch('toolbar_idle.time.monotonic',return_value=110):self.w.toolbar_toggle.invoke()
        self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack');self.check(112.9)
        self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack');self.check(113.1)
        self.assertFalse(self.w.toolbar_dock.winfo_manager())
    def test_mouse_keyboard_and_wheel_interaction_reset_idle_timer(self):
        for event_type in (tk.EventType.Motion,tk.EventType.KeyPress,tk.EventType.MouseWheel):
            with self.subTest(event_type=event_type):
                self.enable()
                with patch('toolbar_idle.time.monotonic',return_value=102):self.w.toolbar_interaction(SimpleNamespace(type=event_type))
                self.check(104.9);self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack')
                self.check(105.1);self.assertFalse(self.w.toolbar_dock.winfo_manager())
        self.enable()
        with patch('toolbar_idle.time.monotonic',return_value=120):self.w.ribbon_buttons['home'].event_generate('<Motion>',x=5,y=5)
        self.assertEqual(self.w._toolbar_last_activity,120)
    def test_drag_and_modal_dialog_pause_collapse(self):
        self.enable()
        with patch('toolbar_idle.time.monotonic',return_value=101):self.w.toolbar_interaction(SimpleNamespace(type=tk.EventType.ButtonPress))
        self.check(120);self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack')
        with patch('toolbar_idle.time.monotonic',return_value=121):self.w.toolbar_interaction(SimpleNamespace(type=tk.EventType.ButtonRelease))
        dialog=tk.Toplevel(self.w);dialog.grab_set();self.w.update()
        self.check(140);self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack')
        dialog.grab_release();dialog.destroy();self.check(142.9)
        self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack');self.check(143.1)
        self.assertFalse(self.w.toolbar_dock.winfo_manager())
    def test_floating_tools_remain_visible_and_disable_restores_dock(self):
        self.w.select_ribbon('draw');self.w.float_group('editing',100,180);self.w.update()
        floating=self.w.floating_groups['editing'];self.enable();self.check(104);self.w.update()
        self.assertTrue(floating.winfo_viewable());self.assertTrue(self.w.toolbar_toggle.winfo_viewable())
        self.w.set_toolbar_auto_hide(False,7);self.w.dock_group('editing');self.w.update()
        self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack');self.assertIsNone(self.w._toolbar_idle_job)
        saved=json.loads((self.path/'preferences.json').read_text('utf-8'))
        self.assertFalse(saved['toolbar_auto_hide']);self.assertEqual(saved['toolbar_auto_hide_seconds'],7)
    def test_custom_delay_and_invalid_values(self):
        self.enable(10);self.check(109.9);self.assertEqual(self.w.toolbar_dock.winfo_manager(),'pack')
        self.check(110.1);self.assertFalse(self.w.toolbar_dock.winfo_manager())
        for invalid in ('abc',0,-1,float('nan'),float('inf'),3601):
            with self.assertRaises(ValueError):self.w.set_toolbar_auto_hide(True,invalid)
        self.assertEqual(self.w.preferences['toolbar_auto_hide_seconds'],10)
    def test_rebuild_uses_one_timer_and_translates_restore_button(self):
        self.enable(12);old=self.w._toolbar_idle_job
        for code in ('zh','ja','en'):
            self.w.switch_language(code);self.w.update()
            self.assertNotEqual(self.w._toolbar_idle_job,old)
            self.assertNotIn(old,self.w.tk.splitlist(self.w.tk.call('after','info')))
            self.assertEqual(self.w.toolbar_toggle.cget('text'),'⌃ '+i18n.tr('收起工具栏'))
            self.assertEqual(self.w.preferences['toolbar_auto_hide_seconds'],12)
            old=self.w._toolbar_idle_job
    def test_settings_tab_saves_delay_and_validates_before_closing(self):
        self.w.settings(toolbar_tab=True);self.w.update()
        dialog=next(child for child in self.w.winfo_children() if isinstance(child,tk.Toplevel))
        tabs=next(child for child in dialog.winfo_children() if isinstance(child,app.ttk.Notebook))
        pane=self.w.nametowidget(tabs.select())
        self.assertEqual(tabs.tab(pane,'text'),i18n.tr('快捷工具栏'))
        checkbox=next(child for child in pane.winfo_children() if isinstance(child,app.ttk.Checkbutton) and child.cget('text')==i18n.tr('自动隐藏顶部工具栏'))
        checkbox.invoke()
        row=next(child for child in pane.winfo_children() if isinstance(child,app.ttk.Frame))
        spin=next(child for child in row.winfo_children() if isinstance(child,app.ttk.Spinbox));spin.delete(0,'end');spin.insert(0,'8')
        button=next(child for child in dialog.winfo_children() if isinstance(child,app.ttk.Button))
        button.invoke();self.w.update()
        self.assertTrue(self.w.preferences['toolbar_auto_hide']);self.assertEqual(self.w.preferences['toolbar_auto_hide_seconds'],8)
        self.assertFalse(dialog.winfo_exists())


if __name__=='__main__':unittest.main()
