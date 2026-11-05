"""Pointer, keyboard focus and pressed feedback for desktop controls."""
import tkinter as tk
from tkinter import ttk

def install_feedback(owner,window):
    def bind(widget):
        if isinstance(widget,(tk.Button,tk.Menubutton,ttk.Button,ttk.Menubutton,ttk.Checkbutton)):
            widget.configure(cursor='hand2')
            if isinstance(widget,(tk.Button,tk.Menubutton)) and not getattr(widget,'_feedback_installed',False):
                widget._feedback_installed=True;widget._hover_base=None
                def enter(event=None):
                    try:
                        if str(widget.cget('state'))=='disabled':return
                        if widget._hover_base is None:widget._hover_base=(widget.cget('bg'),widget.cget('fg'))
                        from themes import readable
                        p=owner.palette();widget.configure(bg=p['selection'],fg=readable(p['selection']))
                        if hasattr(widget,'_render_pill'):widget._render_pill(p['selection'])
                    except tk.TclError:pass
                def leave(event=None):
                    try:
                        if widget._hover_base:
                            widget.configure(bg=widget._hover_base[0],fg=widget._hover_base[1]);widget._hover_base=None
                            if hasattr(widget,'_render_pill'):widget._render_pill(widget._pill_base_fill)
                    except tk.TclError:pass
                def press(event=None):
                    try:
                        from themes import readable
                        p=owner.palette();widget.configure(bg=p['accent'],fg=readable(p['accent']))
                        if hasattr(widget,'_render_pill'):widget._render_pill(p['accent'])
                    except tk.TclError:pass
                widget._feedback_enter=enter;widget._feedback_leave=leave
                for event,action in [('<Enter>',enter),('<Leave>',leave),('<FocusIn>',enter),('<FocusOut>',leave),('<ButtonPress-1>',press),('<ButtonRelease-1>',enter)]:widget.bind(event,action,add='+')
        for child in widget.winfo_children():bind(child)
    bind(window)
