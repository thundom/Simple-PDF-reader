"""Coherent desktop templates with an orange-red default."""
import tkinter as tk
from tkinter import ttk,colorchooser
from pathlib import Path
import sys
import re
from i18n import tr

THEMES={}

# Light surfaces give the accent room without tinting the whole workspace brown.
THEMES.update({
'orange':{'name':'珊瑚晨光','accent':'#f15a24','panel':'#f0f1f3','rail':'#d4d7dd','canvas':'#e1e3e7','bg':'#f1f2f4','surface':'#fafafa','text':'#35383f','muted':'#646b75','selection':'#fbe3d8','active':'#d84c1b'},
'classic':{'name':'石墨夜色','accent':'#ff795c','panel':'#252c38','rail':'#353f50','canvas':'#141a23','bg':'#202733','surface':'#2a3443','text':'#eef4ff','muted':'#bbc9dc','selection':'#40546f','active':'#e55b40'},
'ocean':{'name':'海洋蓝','accent':'#197fc9','panel':'#f1f8ff','rail':'#d4e7f8','canvas':'#dceaf7','bg':'#f5faff','surface':'#ffffff','text':'#1b3956','muted':'#59738d','selection':'#cde8ff','active':'#1267a6'},
'forest':{'name':'柔雾绿','accent':'#487865','panel':'#f1f4f1','rail':'#d4ddd6','canvas':'#e0e7e1','bg':'#eff2ef','surface':'#f8faf8','text':'#354039','muted':'#627267','selection':'#dce9df','active':'#396553'},
'cream':{'name':'象牙纸张','accent':'#e26537','panel':'#fffcf6','rail':'#eee7d9','canvas':'#eee9df','bg':'#fffdf8','surface':'#ffffff','text':'#3f4146','muted':'#7b7e85','selection':'#ffead9','active':'#bc4822'},
'lavender':{'name':'薰衣草雾','accent':'#8060d3','panel':'#f8f5ff','rail':'#e4dcf6','canvas':'#ebe5f5','bg':'#faf8ff','surface':'#ffffff','text':'#39334b','muted':'#79708b','selection':'#e3d7ff','active':'#6344b2'},
'midnight':{'name':'午夜星空','accent':'#5da9ff','panel':'#182b43','rail':'#243c59','canvas':'#101b2d','bg':'#14243a','surface':'#203651','text':'#edf5ff','muted':'#b3c9e2','selection':'#355b87','active':'#3389ec'}})
THEMES['office']={'name':'Office 深色','accent':'#21a366','panel':'#202527','rail':'#414648','canvas':'#171b1d','bg':'#1e2224','surface':'#2b2b2b','text':'#f1f3f4','muted':'#c5cbce','selection':'#364e43','active':'#178553'}
THEMES.update({
'office_green':{'name':'Office 绿色','accent':'#217346','panel':'#217346','rail':'#d5ded8','canvas':'#e5e9e6','bg':'#f3f5f3','surface':'#ffffff','text':'#242824','muted':'#606a63','selection':'#d8eee1','active':'#185c37'},
'office_white':{'name':'Office 白色','accent':'#217346','panel':'#ffffff','rail':'#dfe3e1','canvas':'#eceeed','bg':'#f7f8f7','surface':'#ffffff','text':'#252925','muted':'#626963','selection':'#e2f0e7','active':'#185c37'},
'office_gray':{'name':'Office 深灰','accent':'#63c28d','panel':'#444444','rail':'#555555','canvas':'#303030','bg':'#3b3b3b','surface':'#424242','text':'#f5f5f5','muted':'#d1d1d1','selection':'#335344','active':'#42a875'},
'office_black':{'name':'Office 黑色','accent':'#33b875','panel':'#1c2222','rail':'#3b4040','canvas':'#101414','bg':'#151b1b','surface':'#262626','text':'#f2f4f3','muted':'#c3cbc7','selection':'#294638','active':'#21a366'}})
THEMES.update({
'cupertino_light':{'name':'Cupertino 浅色','accent':'#356cb3','panel':'#f3f4f5','rail':'#d5d8dd','canvas':'#e4e6e9','bg':'#f0f1f3','surface':'#fafafa','text':'#35383f','muted':'#676d76','selection':'#dfe7f2','active':'#2b5d9e'},
'cupertino_dark':{'name':'Cupertino 深色','accent':'#77a2cd','panel':'#3b3d43','rail':'#5e626a','canvas':'#30333a','bg':'#393b40','surface':'#45484f','text':'#e2e3e7','muted':'#b9bec8','selection':'#525f70','active':'#88acd1'}})
THEMES['custom']={**THEMES['orange'],'name':'自定义颜色'}
# Keep legacy palettes loadable while showing a restrained, useful set of choices.
THEME_CHOICES=('orange','cupertino_light','forest','ocean','cream','lavender','cupertino_dark','midnight','classic','custom')

def readable(color):
    rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
    luminance=sum(weight*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for v,weight in zip(rgb,(.2126,.7152,.0722)))
    return '#ffffff' if luminance<.179 else '#202126'

class ThemeFeatures:
    def palette(self):
        key=self.preferences.get('theme','orange');p=dict(THEMES.get(self.preferences.get('custom_base','orange') if key=='custom' else key,THEMES['orange']))
        if key=='custom':
            for role,color in self.preferences.get('custom_colors',{}).items():
                if role in ('accent','panel','rail','canvas','bg','surface') and re.fullmatch('#[0-9a-fA-F]{6}',str(color)):p[role]=color
            p['text']=readable(p['surface']);p['muted']=p['text'];p['selection']=p['rail'];p['active']=p['accent']
        p['panel_text']=readable(p['panel']);p['accent_text']=readable(p['accent']);return p
    def select_theme(self,key):
        offset=self.reading_offset() if self.doc else 0
        self.remember();self.hide_toolbar();self.preferences['theme']=key;self.save_preferences()
        for widget in list(self.winfo_children()):widget.destroy()
        self.build_ui()
        if self.doc:self.refresh(jump=True,offset=offset)
    def custom_theme(self):
        window=tk.Toplevel(self);window.title(tr('自定义颜色'));window.geometry('510x510');window.transient(self)
        body=ttk.Frame(window,padding=22);body.pack(fill='both',expand=True);p=self.palette();variables={};swatches={}
        ttk.Label(body,text=tr('选择颜色或输入十六进制色值，例如 #F15A24'),wraplength=440).grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,16))
        def preview(role,*args):
            color=variables[role].get()
            if re.fullmatch('#[0-9a-fA-F]{6}',color):swatches[role].configure(bg=color,fg=readable(color),activebackground=color)
        for row,(role,label) in enumerate([('accent','强调色'),('panel','工具栏与侧栏'),('rail','折叠栏'),('canvas','阅读背景'),('bg','窗口背景'),('surface','内容与输入区域')],1):
            ttk.Label(body,text=tr(label)).grid(row=row,column=0,sticky='w',padx=(0,12),pady=10);var=tk.StringVar(value=p[role]);variables[role]=var
            ttk.Entry(body,textvariable=var,width=14).grid(row=row,column=1,padx=8)
            def choose(k=role):
                selected=colorchooser.askcolor(variables[k].get(),parent=window,title=tr('选择颜色'))[1]
                if selected:variables[k].set(selected)
            swatches[role]=tk.Button(body,text=tr('选择颜色'),command=choose,bg=p[role],fg=readable(p[role]),relief='flat',padx=12,pady=7);swatches[role].grid(row=row,column=2,padx=8);var.trace_add('write',lambda *a,k=role:preview(k))
        def save():
            colors={k:v.get().strip() for k,v in variables.items()}
            if not all(re.fullmatch('#[0-9a-fA-F]{6}',c) for c in colors.values()):raise ValueError(tr('请输入有效颜色，例如 #F15A24'))
            if self.preferences.get('theme')!='custom':self.preferences['custom_base']=self.preferences.get('theme','orange')
            self.preferences['custom_colors']=colors;window.destroy();self.select_theme('custom')
        ttk.Button(body,text=tr('保存并应用颜色'),style='Accent.TButton',command=lambda:self.guard(save)).grid(row=8,column=0,columnspan=3,sticky='ew',pady=20);self.theme_dialog(window)
    def theme_dialog(self,window):
        p=self.palette();mapping={**{v:p['panel'] for v in ('#333840','#343941')},'#454b54':p['rail'],'#555b63':p['canvas'],'#f6f7f9':p['bg'],'#f4f5f7':p['bg'],'white':p['surface'],'#fff':p['surface'],'#ffffff':p['surface']}
        foreground={'black':p['text'],'#000000':p['text'],'#263447':p['text'],'#202631':p['text'],'#526176':p['muted'],'#677589':p['muted'],'#7b8492':p['muted'],'#df3033':p['accent']}
        def walk(widget):
            if isinstance(widget,(tk.Toplevel,tk.Frame,tk.Label,tk.Button,tk.Menubutton,tk.Listbox,tk.Canvas,tk.Text)):
                try:
                    bg=widget.cget('bg')
                    if not hasattr(widget,'_theme_original_bg'):widget._theme_original_bg=bg
                    bg=widget._theme_original_bg
                    if bg in mapping and not (isinstance(widget,tk.Canvas) and bg=='white'):widget.configure(bg=mapping[bg])
                    if 'fg' in widget.keys():
                        if not hasattr(widget,'_theme_original_fg'):widget._theme_original_fg=widget.cget('fg')
                        fg=widget._theme_original_fg
                        if bg in ('#333840','#343941','#454b54'):widget.configure(fg=readable(mapping[bg]))
                        elif fg in foreground:widget.configure(fg=foreground[fg])
                    if isinstance(widget,tk.Listbox):widget.configure(selectbackground=p['selection'],selectforeground=p['text'])
                    if isinstance(widget,(tk.Button,tk.Menubutton)) and bg in ('#333840','#343941','#454b54'):widget.configure(activebackground=p['selection'],activeforeground=readable(p['selection']))
                except tk.TclError:pass
            for child in widget.winfo_children():walk(child)
        walk(window)
        from interaction import install_feedback
        install_feedback(self,window)
        if isinstance(window,tk.Toplevel) and window is not self:self.polish_dialog(window)
    def polish_dialog(self,window):
        """Open dialogs over the reader instead of wherever Windows cascades them."""
        if getattr(window,'_polished',False):return
        window._polished=True
        try:
            if window.overrideredirect():return
            window.configure(bg=self.palette()['bg'])
            def close(event=None):
                if event is not None and event.widget.winfo_toplevel() is not window:return
                handler=window.protocol('WM_DELETE_WINDOW')
                if handler:window.tk.call(handler)
                else:window.destroy()
            window.bind('<Escape>',close,add='+')
            # Floating tool strips choose their own place beside the page.
            if getattr(window,'_keep_position',False):return
            window.update_idletasks()
            requested=window.geometry().split('+')[0].split('x');width=max(window.winfo_reqwidth(),int(requested[0]));height=max(window.winfo_reqheight(),int(requested[1]))
            if width<=1 or height<=1:width,height=window.winfo_reqwidth(),window.winfo_reqheight()
            x=self.winfo_rootx()+(self.winfo_width()-width)//2;y=self.winfo_rooty()+max(24,(self.winfo_height()-height)//3)
            x=max(8,min(x,self.winfo_screenwidth()-width-8));y=max(8,min(y,self.winfo_screenheight()-height-48))
            window.geometry(f'+{x}+{y}')
        except (tk.TclError,ValueError):pass
    def apply_theme(self):
        p=self.palette();self.configure(bg=p['bg']);style=ttk.Style(self)
        if style.theme_use()!='clam':style.theme_use('clam')
        from rounded_ui import rounded_styles,blend
        rounded_styles(self,p)
        style.configure('TFrame',background=p['bg']);style.configure('TLabel',background=p['bg'],foreground=p['text'],font=('Segoe UI',10))
        style.configure('TButton',padding=(12,7),background=p['surface'],foreground=p['text'],font=('Segoe UI',10),borderwidth=0)
        style.configure('Accent.TButton',background=p['bg'],foreground=p['accent_text'],borderwidth=0)
        outline=blend(p['surface'],p['text'],.16);quiet=blend(p['surface'],p['text'],.07)
        style.configure('TNotebook',background=p['bg'],borderwidth=0,tabmargins=(0,0,0,0))
        style.configure('TNotebook.Tab',padding=(12,6),background=p['bg'],foreground=p['muted'],borderwidth=1,relief='flat',lightcolor=p['surface'],darkcolor=outline)
        style.map('TNotebook.Tab',background=[('selected',p['surface']),('active',p['selection'])],foreground=[('selected',p['text']),('active',readable(p['selection']))],relief=[('selected','raised'),('!selected','flat')])
        style.configure('Navigation.TNotebook',background=p['bg'],borderwidth=0,bordercolor=p['bg'],lightcolor=p['bg'],darkcolor=p['bg'],tabmargins=(0,0,0,0))
        style.configure('Navigation.TNotebook.Tab',padding=(8,4),background=p['bg'],foreground=p['muted'],borderwidth=0,relief='flat',bordercolor=p['bg'],lightcolor=p['bg'],darkcolor=p['bg'])
        navigation_edge=[('!disabled',p['bg']),('disabled',p['bg'])]
        style.map('Navigation.TNotebook',bordercolor=navigation_edge,lightcolor=navigation_edge,darkcolor=navigation_edge)
        style.map('Navigation.TNotebook.Tab',background=[('selected',p['surface']),('active',blend(p['bg'],p['text'],.04))],foreground=[('selected',p['text']),('active',p['text'])],relief=[('selected','flat'),('!selected','flat')],bordercolor=navigation_edge,lightcolor=navigation_edge,darkcolor=navigation_edge)
        for name in ('TCheckbutton','TRadiobutton'):
            style.configure(name,background=p['bg'],foreground=p['text'],padding=(2,4),font=('Segoe UI',10))
            style.map(name,background=[('active',p['bg'])],foreground=[('disabled',p['muted']),('active',p['text'])],indicatorbackground=[('selected',p['accent']),('!selected',p['surface'])],indicatorforeground=[('selected',p['accent_text'])])
        for name in ('TEntry','TSpinbox','TCombobox'):
            style.configure(name,fieldbackground=p['surface'],foreground=p['text'],background=p['surface'],bordercolor=outline,lightcolor=p['surface'],darkcolor=p['surface'],insertcolor=p['text'],padding=(7,5),arrowsize=12)
            style.map(name,bordercolor=[('focus',p['accent']),('active',blend(outline,p['accent'],.35))],fieldbackground=[('disabled',p['bg']),('readonly',p['surface'])],foreground=[('disabled',p['muted']),('readonly',p['text'])],selectbackground=[('!disabled',p['selection'])],selectforeground=[('!disabled',readable(p['selection']))])
        for name in ('Horizontal.TScrollbar','Vertical.TScrollbar'):
            style.configure(name,background=blend(p['bg'],p['text'],.24),troughcolor=p['bg'],bordercolor=p['bg'],lightcolor=p['bg'],darkcolor=p['bg'],arrowcolor=p['muted'],arrowsize=12,borderwidth=0,gripcount=0)
            style.map(name,background=[('pressed',blend(p['bg'],p['text'],.42)),('active',blend(p['bg'],p['text'],.34))])
        style.configure('TSeparator',background=quiet)
        style.configure('Horizontal.TProgressbar',background=p['accent'],troughcolor=quiet,bordercolor=quiet,lightcolor=p['accent'],darkcolor=p['accent'],borderwidth=0,thickness=6)
        style.configure('Treeview',background=p['surface'],fieldbackground=p['surface'],foreground=p['text'],rowheight=32,font=('Segoe UI',10),borderwidth=0)
        style.configure('Treeview.Heading',background=quiet,foreground=p['text'],padding=(10,7),font=('Segoe UI',10,'bold'),relief='flat');style.map('Treeview.Heading',background=[('active',p['selection'])])
        style.map('Treeview',background=[('selected',p['selection'])],foreground=[('selected',readable(p['selection']))]);self.theme_dialog(self)
        if hasattr(self,'tool_groups'):self.arrange_groups()
    def set_brand_icon(self):
        directory=Path(getattr(sys,'_MEIPASS',Path(__file__).parent));path=directory/'assets'/'brand.ico'
        if path.exists():
            # default= also replaces the Tk feather on every dialog.
            try:self.iconbitmap(default=str(path))
            except tk.TclError:
                try:self.iconbitmap(str(path))
                except tk.TclError:pass
