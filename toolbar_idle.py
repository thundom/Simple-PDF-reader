"""Optional idle collapse of docked toolbars, without hiding their restore control."""
import math
import time
import tkinter as tk
from i18n import tr


class ToolbarIdle:
    @staticmethod
    def toolbar_idle_seconds(value):
        try:seconds=float(value)
        except (TypeError,ValueError):raise ValueError(tr('请输入 1 到 3600 秒'))
        if not math.isfinite(seconds) or not 1<=seconds<=3600:raise ValueError(tr('请输入 1 到 3600 秒'))
        return seconds

    def toolbars_are_collapsed(self):
        return bool(self.preferences.get('toolbars_collapsed',False) or getattr(self,'_toolbar_auto_hidden',False))

    def install_toolbar_idle(self):
        if not getattr(self,'_toolbar_idle_bound',False):
            for sequence in ('<Motion>','<ButtonPress>','<ButtonRelease>','<KeyPress>','<MouseWheel>'):
                self.bind_all(sequence,self.toolbar_interaction,add='+')
            self._toolbar_idle_bound=True
        self._toolbar_auto_hidden=False;self._toolbar_pointer_down=False
        self.restart_toolbar_idle()

    def toolbar_interaction(self,event=None):
        self._toolbar_last_activity=time.monotonic()
        if event is not None:
            if event.type==tk.EventType.ButtonPress:self._toolbar_pointer_down=True
            elif event.type==tk.EventType.ButtonRelease:self._toolbar_pointer_down=False
            elif event.type==tk.EventType.Motion:
                # Releases may occur outside the application; the next motion
                # reports whether a mouse button is actually still held.
                self._toolbar_pointer_down=bool(getattr(event,'state',0)&0x0700)
        if not getattr(self,'_toolbar_idle_job',None):self.schedule_toolbar_idle()

    def restart_toolbar_idle(self):
        pending=getattr(self,'_toolbar_idle_job',None)
        if pending:
            try:self.after_cancel(pending)
            except tk.TclError:pass
        self._toolbar_idle_job=None;self._toolbar_last_activity=time.monotonic()
        self.schedule_toolbar_idle()

    def schedule_toolbar_idle(self):
        if self.preferences.get('toolbar_auto_hide',False) and not self.toolbars_are_collapsed() and not getattr(self,'_destroying',False):
            self._toolbar_idle_job=self.after(250,self.check_toolbar_idle)

    def check_toolbar_idle(self):
        self._toolbar_idle_job=None
        if not self.preferences.get('toolbar_auto_hide',False) or self.toolbars_are_collapsed():return
        now=time.monotonic();focus=self.focus_get()
        # Keep controls stable during a drag, a menu, a dialog, or fullscreen.
        paused=(getattr(self,'_toolbar_pointer_down',False) or bool(self.grab_current())
                or (focus is not None and focus.winfo_toplevel() is not self)
                or self.state() not in ('normal','zoomed') or getattr(self,'fullscreen_active',False))
        if paused:self._toolbar_last_activity=now
        else:
            try:delay=self.toolbar_idle_seconds(self.preferences.get('toolbar_auto_hide_seconds',3))
            except ValueError:delay=3
            if now-getattr(self,'_toolbar_last_activity',now)>=delay:
                self._toolbar_auto_hidden=True;self.arrange_groups();return
        self.schedule_toolbar_idle()

    def set_toolbar_auto_hide(self,enabled,seconds=None):
        delay=self.toolbar_idle_seconds(self.preferences.get('toolbar_auto_hide_seconds',3) if seconds is None else seconds)
        self.preferences.update(toolbar_auto_hide=bool(enabled),toolbar_auto_hide_seconds=delay)
        if hasattr(self,'toolbar_auto_var'):self.toolbar_auto_var.set(bool(enabled))
        self._toolbar_auto_hidden=False;self.save_preferences();self.arrange_groups();self.restart_toolbar_idle()

    def reveal_toolbar(self):
        self._toolbar_auto_hidden=False;self.restart_toolbar_idle()
