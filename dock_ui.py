"""Named, compact, rounded dock groups and persistent floating toolbars."""
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageDraw,ImageTk,ImageColor
from i18n import tr
from ui import Tooltip
from toolbar_idle import ToolbarIdle

GROUP_NAMES={'file':'文件','navigation':'页面导航','page':'页码','zoom':'缩放','editing':'编辑工具','workspace':'视图','layout':'页面显示','language':'界面语言','screen':'全屏'}
GROUP_NAMES.update(insert='插入',organize='组织页面',review='审阅',help='帮助')
RIBBONS={'home':('开始',('file','navigation','page','zoom','editing')),'insert':('插入',('insert',)),'draw':('绘图',('editing',)),'layout':('页面布局',('layout','organize','page','zoom')),'review':('审阅',('review',)),'view':('视图',('workspace','layout','zoom','language','screen')),'help':('帮助',('help',))}

class DockToolbars(ToolbarIdle):
    def build_ribbon_tabs(self):
        self.configure(menu=self.main_menu);self.ribbon_strip=tk.Frame(self,height=26);self.ribbon_strip.pack(fill='x');self.ribbon_strip.pack_propagate(False);self.ribbon_buttons={}
        self.ribbon_key=self.preferences.get('ribbon_tab','home')
        if self.ribbon_key not in RIBBONS:self.ribbon_key='home'
        self.toolbar_toggle=tk.Button(self.ribbon_strip,text='⌃ '+tr('收起工具栏'),cursor='hand2',font=('Segoe UI',9,'bold'),relief='flat',borderwidth=0,padx=10,pady=1,command=self.toggle_toolbars,takefocus=True)
        self.toolbar_toggle.pack(side='left',padx=(4,9))
        Tooltip(self.toolbar_toggle,tr('收起或展开工具栏'))
        for key,(label,groups) in RIBBONS.items():
            button=tk.Button(self.ribbon_strip,text=tr(label),relief='flat',borderwidth=0,padx=10,pady=1,font=('Segoe UI',9),cursor='hand2',command=lambda k=key:self.select_ribbon(k));button.pack(side='left');button.bind('<Double-Button-1>',lambda e:self.toggle_toolbars());self.ribbon_buttons[key]=button
            if key=='view':
                view_menu=self.nametowidget(self.main_menu.entrycget(2,'menu'));arrow=tk.Menubutton(self.ribbon_strip,text='▾',menu=view_menu,relief='flat',cursor='hand2',padx=3);arrow.pack(side='left');self.ribbon_view_arrow=arrow
        self.ribbon_preferences=tk.Button(self.ribbon_strip,text=tr('首选项'),relief='flat',borderwidth=0,font=('Segoe UI',9),padx=7,pady=1,cursor='hand2',command=lambda:self.guard(self.settings));self.ribbon_preferences.pack(side='right',padx=3)
    def select_ribbon(self,key):
        self.ribbon_key=key;self.preferences['ribbon_tab']=key;self.preferences['toolbars_collapsed']=False;self.reveal_toolbar();self.save_preferences();self.arrange_groups()
    def ribbon_theme(self):
        if not hasattr(self,'ribbon_strip'):return
        p=self.palette();self.ribbon_strip.configure(bg=p['panel'])
        if hasattr(self,'toolbar_toggle'):self.toolbar_toggle.configure(bg=p['surface'],fg=p['text'],activebackground=p['selection'],activeforeground=p['text'])
        self.ribbon_preferences.configure(bg=p['panel'],fg=p['panel_text'],activebackground=p['selection'],activeforeground=p['text'])
        self.ribbon_view_arrow.configure(bg=p['panel'],fg=p['panel_text'],activebackground=p['selection'])
        for key,button in self.ribbon_buttons.items():
            selected=key==self.ribbon_key;fill=p['surface'] if selected else p['panel']
            button._hover_base=None
            button.configure(relief='flat',borderwidth=0,highlightthickness=0,bg=fill,fg=p['text'] if selected else p['panel_text'],activebackground=p['selection'],activeforeground=p['text'])
            button._pill_width=getattr(button,'_pill_width',max(44,button.winfo_reqwidth()));button._pill_base_fill=fill
            button._render_pill=lambda color,b=button:self.paint_ribbon_pill(b,color)
            self.paint_ribbon_pill(button,fill)
    def paint_ribbon_pill(self,button,fill):
        p=self.palette();width=button._pill_width;art=Image.new('RGB',(width*3,72),p['panel']);draw=ImageDraw.Draw(art)
        if fill!=p['panel']:draw.rounded_rectangle((2,2,width*3-3,69),radius=22,fill=fill,outline=p['rail'] if fill==p['surface'] else fill,width=2)
        button._pill=ImageTk.PhotoImage(art.resize((width,24),Image.Resampling.LANCZOS),master=self)
        button.configure(image=button._pill,compound='center',width=width,height=24,padx=0,pady=0)

    def toolbar_group(self,key,label):
        if not hasattr(self,'group_shells'):self.group_shells={};self.floating_groups={}
        shell=tk.Canvas(self.toolbar_dock,highlightthickness=0,borderwidth=0,height=52)
        title=tk.Frame(shell,borderwidth=0,height=15)
        label_options={'borderwidth':0,'highlightthickness':0,'padx':0,'pady':0}
        grip=tk.Label(title,text='⋮⋮',font=('Segoe UI',7),cursor='fleur',**label_options);grip.place(x=2,y=0,width=18,height=15)
        caption=tk.Label(title,text=tr(label),font=('Segoe UI',8),cursor='fleur',**label_options);caption.place(relx=.5,y=0,anchor='n',height=15)
        arrow=tk.Label(title,text='▴',cursor='hand2',font=('Segoe UI',8),**label_options);arrow.place(relx=1,x=-14,y=0,width=14,height=15);arrow.bind('<Button-1>',lambda e:self.collapse_group(key))
        close=tk.Label(title,text='×',cursor='hand2',font=('Segoe UI',9),**label_options);close.place(relx=1,x=-28,y=0,width=14,height=15);close.bind('<Button-1>',lambda e:self.set_group_visible(key,False))
        group=tk.Frame(shell,borderwidth=0);shell.title_frame=title;shell.caption=caption;shell.grip=grip;shell.arrow=arrow;shell.content=group
        shell.title_id=shell.create_window(12,35,window=title,anchor='nw',height=15);shell.content_id=shell.create_window(6,3,window=group,anchor='n',height=32)
        context=tk.Menu(caption,tearoff=False);context.add_command(label=tr('浮动工具栏'),command=lambda:self.float_group(key))
        for handle in (grip,caption):
            handle.bind('<ButtonPress-1>',lambda e:self.start_group_drag(key));handle.bind('<ButtonRelease-1>',lambda e:self.guard(lambda:self.end_group_drag(key,e)))
            handle.bind('<Button-3>',lambda e:context.tk_popup(e.x_root,e.y_root));Tooltip(handle,tr('拖动以移动工具组'))
        self.group_shells[key]=shell;self.tool_groups[key]=group
        return group
    def collapse_group(self,key):
        values=set(self.preferences.get('collapsed_groups',[]));values.symmetric_difference_update([key]);self.preferences['collapsed_groups']=list(values);self.save_preferences();self.arrange_groups()
    def set_group_visible(self,key,visible):
        hidden=set(self.preferences.get('hidden_groups',[]));hidden.discard(key) if visible else hidden.add(key);self.preferences['hidden_groups']=list(hidden)
        if not visible:self.close_floating_group(key)
        if not visible:self.preferences.setdefault('floating_toolbars',{}).pop(key,None)
        if key in getattr(self,'toolbar_visibility',{}):self.toolbar_visibility[key].set(visible)
        if visible and hasattr(self,'ribbon_key') and key not in RIBBONS[self.ribbon_key][1]:
            self.ribbon_key=next(k for k,(_,groups) in RIBBONS.items() if key in groups);self.preferences['ribbon_tab']=self.ribbon_key
        self.save_preferences();self.arrange_groups()
    def toggle_toolbars(self):
        self.preferences['toolbars_collapsed']=not self.toolbars_are_collapsed();self.reveal_toolbar();self.save_preferences();self.arrange_groups()
    def start_group_drag(self,key):self.drag_group=key
    def end_group_drag(self,key,event):
        self.drag_group=None;dock=self.toolbar_dock
        if event.y_root<dock.winfo_rooty()-18 or event.y_root>dock.winfo_rooty()+dock.winfo_height()+18:
            self.float_group(key,event.x_root,event.y_root);return
        targets=[(k,s) for k,s in self.group_shells.items() if k!=key and s.winfo_ismapped()]
        if not targets:return
        name,shell=min(targets,key=lambda item:abs(event.x_root-item[1].winfo_rootx())+2*abs(event.y_root-item[1].winfo_rooty()))
        row=next(i for i,values in enumerate(self.group_rows) if name in values);values=[v for v in self.group_rows[row] if v!=key]
        self.move_group(key,row,values.index(name)+(event.x_root>shell.winfo_rootx()+shell.winfo_width()/2))
    def float_group(self,key,x=None,y=None):
        if key in self.floating_groups:self.floating_groups[key].lift();return
        self.set_group_visible(key,True);window=tk.Toplevel(self);window.title(tr(GROUP_NAMES[key]));window.transient(self);window.resizable(False,False);self.floating_groups[key]=window
        try:window.attributes('-toolwindow',True);window.attributes('-topmost',True)
        except tk.TclError:pass
        frame=ttk.Frame(window,padding=5);frame.pack();window._clones=[]
        for source in self.tool_groups[key].winfo_children():
            if not source.winfo_manager():continue
            if isinstance(source,ttk.Button):
                clone=ttk.Button(frame,text=source.cget('text'),image=source.cget('image'),style=source.cget('style'),command=source.invoke,width=source.cget('width'));Tooltip(clone,getattr(source,'tool_label',source.cget('text')))
            elif isinstance(source,ttk.Menubutton):clone=ttk.Menubutton(frame,text=source.cget('text'),menu=source.cget('menu'),style=source.cget('style'))
            elif isinstance(source,ttk.Entry):
                clone=ttk.Entry(frame,textvariable=source.cget('textvariable'),width=source.cget('width'));clone.bind('<Return>',lambda e:self.guard(lambda:self.go_to_page(from_entry=True)))
            elif isinstance(source,tk.Label):clone=ttk.Label(frame,text=source.cget('text'),textvariable=source.cget('textvariable'))
            else:continue
            clone.pack(side='left',padx=1);window._clones.append(clone)
        state=self.preferences.setdefault('floating_toolbars',{});position=state.get(key,[self.winfo_x()+100,self.winfo_y()+150]);x=position[0] if x is None else x;y=position[1] if y is None else y
        window.geometry(f'+{max(0,min(int(x),self.winfo_screenwidth()-200))}+{max(0,min(int(y),self.winfo_screenheight()-100))}')
        state[key]=[int(x),int(y)];self.save_preferences();self.theme_dialog(window)
        def save_position():
            window._save_job=None;self.save_preferences()
        def moved(event):
            if event.widget is window:
                state[key]=[window.winfo_x(),window.winfo_y()]
                self.cancel_floating_save(window)
                window._save_job=window.after(300,save_position)
        window.bind('<Destroy>',lambda event:self.cancel_floating_save(window) if event.widget is window else None,add='+')
        window.bind('<Configure>',moved);window.protocol('WM_DELETE_WINDOW',lambda:self.dock_group(key));self.arrange_groups()
    @staticmethod
    def cancel_floating_save(window):
        pending=getattr(window,'_save_job',None);window._save_job=None
        if pending:
            try:window.after_cancel(pending)
            except tk.TclError:pass
    def close_floating_group(self,key):
        window=self.floating_groups.pop(key,None)
        if window:
            self.cancel_floating_save(window)
            # Capture the final position while the native window still exists.
            self.preferences.setdefault('floating_toolbars',{})[key]=[window.winfo_x(),window.winfo_y()]
            window.destroy()
    def dock_group(self,key):
        self.close_floating_group(key)
        self.preferences.setdefault('floating_toolbars',{}).pop(key,None);self.save_preferences();self.arrange_groups()
    def build_toolbar_menu(self,view):
        menu=tk.Menu(view,tearoff=False);view.add_cascade(label=tr('工具栏'),menu=menu);self.toolbar_visibility={}
        menu.add_command(label=tr('收起或展开工具栏'),command=self.toggle_toolbars);menu.add_separator()
        self.toolbar_auto_var=tk.BooleanVar(master=self,value=self.preferences.get('toolbar_auto_hide',False))
        menu.add_checkbutton(label=tr('自动隐藏顶部工具栏'),variable=self.toolbar_auto_var,command=lambda:self.guard(lambda:self.set_toolbar_auto_hide(self.toolbar_auto_var.get())))
        menu.add_command(label=tr('自动隐藏设置…'),command=lambda:self.settings(toolbar_tab=True));menu.add_separator()
        for key,label in GROUP_NAMES.items():
            value=tk.BooleanVar(value=key not in self.preferences.get('hidden_groups',[]));self.toolbar_visibility[key]=value
            menu.add_checkbutton(label=tr(label),variable=value,command=lambda k=key,v=value:self.set_group_visible(k,v.get()))
    def arrange_groups(self):
        if not hasattr(self,'group_shells'):return
        self.update_idletasks();p=self.palette();a=ImageColor.getrgb(p['bg']);b=ImageColor.getrgb(p['rail']);dock_color='#'+''.join(f'{round(x*.6+y*.4):02x}' for x,y in zip(a,b))
        self.toolbar_dock.configure(bg=dock_color)
        self.ribbon_theme()
        collapsed_dock=self.toolbars_are_collapsed()
        self.toolbar_dock.grid_rowconfigure(0,minsize=22 if collapsed_dock else 0)
        collapsed=set(self.preferences.get('collapsed_groups',[]));hidden=set(self.preferences.get('hidden_groups',[]))
        for key,shell in self.group_shells.items():
            group=shell.content;controls=[c for c in group.winfo_children() if c.winfo_manager()]
            content_width=sum(c.winfo_reqwidth()+2*int(c.pack_info().get('padx',0)) for c in controls)
            width=max(shell.caption.winfo_reqwidth()+88,content_width+12)
            height=20 if key in collapsed else 52;shell.configure(width=width,height=height,bg=dock_color)
            group.configure(bg=p['surface']);shell.title_frame.configure(bg=p['surface'])
            for label in shell.title_frame.winfo_children():label.configure(bg=p['surface'],fg=p['muted'])
            shell.arrow.configure(text='▾' if key in collapsed else '▴');shell.itemconfigure(shell.content_id,state='hidden' if key in collapsed else 'normal')
            title_height=16 if key in collapsed else 15
            shell.itemconfigure(shell.title_id,width=width-24,height=title_height);shell.coords(shell.title_id,12,2 if key in collapsed else 35)
            for label in shell.title_frame.winfo_children():label.place_configure(height=title_height)
            shell.itemconfigure(shell.content_id,width=content_width);shell.coords(shell.content_id,width/2,3)
            image=Image.new('RGB',(width,height),dock_color);draw=ImageDraw.Draw(image);draw.rounded_rectangle((1,1,width-2,height-2),radius=10,fill=p['surface'],outline=p['rail']);shell._photo=ImageTk.PhotoImage(image,master=self)
            shell.delete('surface');shell.create_image(0,0,image=shell._photo,anchor='nw',tags='surface');shell.tag_lower('surface');shell.grid_forget()
        for row in range(max(2,self.toolbar_dock.grid_size()[1],getattr(self,'_display_toolbar_rows',2))):self.toolbar_dock.grid_rowconfigure(row,minsize=0)
        row=0;column=0;used=0;available=max(300,self.toolbar_dock.winfo_width()-36)
        if available<400:available=max(884,self.winfo_width()-36)
        for values in self.group_rows:
            for key in values:
                if key in hidden or key in self.floating_groups or collapsed_dock or (hasattr(self,'ribbon_key') and key not in RIBBONS[self.ribbon_key][1]):continue
                shell=self.group_shells[key];size=shell.winfo_reqwidth()+6
                if column and used+size>available:row+=1;column=0;used=0
                shell.grid(row=row,column=column,padx=3,pady=2,sticky='nw');column+=1;used+=size
        self._display_toolbar_rows=row+1
        if collapsed_dock or column==0:
            self.toolbar_dock.pack_forget();self.toolbar_dock.grid_propagate(False);self.toolbar_dock.configure(height=1)
        else:
            self.toolbar_dock.grid_propagate(True)
        if not collapsed_dock and column>0 and not self.toolbar_dock.winfo_manager():
            if hasattr(self,'body'):self.toolbar_dock.pack(fill='x',before=self.body)
            else:self.toolbar_dock.pack(fill='x')
        if hasattr(self,'toolbar_toggle'):self.toolbar_toggle.configure(text=('⌄ '+tr('展开工具栏')) if collapsed_dock else ('⌃ '+tr('收起工具栏')))
