"""Floating toolbars release their delayed Tk callbacks before closing."""
import json,tempfile,time,tkinter as tk,unittest
from pathlib import Path
from tkinter import ttk
from dock_ui import DockToolbars


class ToolbarFixture(DockToolbars,tk.Tk):
    def __init__(self,directory):
        super().__init__();self.geometry('650x220+30+30')
        self.directory=directory;self.preferences={};self.saves=[];self.tool_groups={};self.floating_groups={}
        self.errors=[];self.report_callback_exception=lambda kind,value,trace:self.errors.append(str(value))
        for key in ('editing','zoom'):
            frame=ttk.Frame(self);frame.pack();ttk.Button(frame,text='Action').pack(side='left');self.tool_groups[key]=frame
        self.update()
    def save_preferences(self):
        self.directory.joinpath('preferences.json').write_text(json.dumps(self.preferences),'utf-8')
        self.saves.append(json.loads(json.dumps(self.preferences)))
    def arrange_groups(self):pass
    def theme_dialog(self,window):pass


class FloatingToolbarLifetimeTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.root=ToolbarFixture(Path(self.temporary.name))
    def tearDown(self):
        for job in self.root.tk.splitlist(self.root.tk.call('after','info')):self.root.after_cancel(job)
        self.root.destroy();self.temporary.cleanup()
    def pump(self,duration=0):
        until=time.monotonic()+duration
        while True:
            self.root.update()
            if time.monotonic()>=until:break
            time.sleep(.01)
        self.assertEqual(self.root.errors,[])
    def move_floating(self,key='editing',x=240,y=210):
        self.root.float_group(key,150,150);self.pump()
        window=self.root.floating_groups[key];window.geometry(f'+{x}+{y}');self.pump()
        self.assertEqual(self.root.preferences['floating_toolbars'][key],[x,y])
        job=window._save_job;self.assertTrue(job)
        script=self.root.tk.call('after','info',job)[0]
        return window,job,script
    def assert_released(self,window,job,script):
        self.assertFalse(window.winfo_exists())
        self.assertNotIn(job,self.root.tk.splitlist(self.root.tk.call('after','info')))
        self.assertFalse(self.root.tk.call('info','commands',script))
        saves=len(self.root.saves);self.pump(.36);self.assertEqual(len(self.root.saves),saves)
    def test_dock_hide_and_native_close_cancel_pending_position_save(self):
        for action in ('dock','hide','native_close'):
            with self.subTest(action=action):
                window,job,script=self.move_floating()
                if action=='dock':self.root.dock_group('editing')
                elif action=='hide':self.root.set_group_visible('editing',False)
                else:self.root.tk.call(window.protocol('WM_DELETE_WINDOW'))
                self.assert_released(window,job,script)
                saved=json.loads(self.root.directory.joinpath('preferences.json').read_text('utf-8'))
                self.assertNotIn('editing',saved['floating_toolbars'])
                self.assertEqual('editing' in saved.get('hidden_groups',[]),action=='hide')
    def test_closing_one_toolbar_keeps_other_final_position(self):
        editing,job,script=self.move_floating()
        zoom,zoom_job,zoom_script=self.move_floating('zoom',360,260)
        self.root.dock_group('editing')
        self.assertFalse(editing.winfo_exists());self.assertNotIn(job,self.root.tk.splitlist(self.root.tk.call('after','info')))
        self.pump(.36)
        saved=json.loads(self.root.directory.joinpath('preferences.json').read_text('utf-8'))
        self.assertEqual(saved['floating_toolbars'],{'zoom':[360,260]})
        self.assertTrue(zoom.winfo_exists());self.assertIsNone(zoom._save_job)
        self.assertNotIn(zoom_job,self.root.tk.splitlist(self.root.tk.call('after','info')))
        self.assertFalse(self.root.tk.call('info','commands',zoom_script))
    def test_direct_window_destruction_releases_pending_callback(self):
        window,job,script=self.move_floating();window.destroy()
        self.assert_released(window,job,script)


if __name__=='__main__':unittest.main()
