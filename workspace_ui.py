from PIL import Image,ImageDraw,ImageTk
"""Independent document sessions, top tabs and draggable toolbar groups."""
import tkinter as tk
from tkinter import ttk,messagebox,font as tkfont
from pathlib import Path
from uuid import uuid4
from desktop_features import DesktopFeatures
from dock_ui import DockToolbars
from bookmarks import BookmarkFeatures
from i18n import tr
from ui import Tooltip

DEFAULT_GROUPS=[['file','navigation','page','zoom'],['editing','insert','organize','review','workspace','layout','language','screen','help']]

class WorkspaceFeatures(BookmarkFeatures,DockToolbars,DesktopFeatures):
    def destroy(self):
        if not getattr(self,'_workspace_destroy_snapshot_saved',False):self.save_workspace_state()
        # Cancel scheduled UI work before its Tcl command registrations disappear.
        if hasattr(self,'home_thumbnails'):self.home_thumbnails.close()
        try:
            self.update_idletasks()
            for job in self.tk.splitlist(self.tk.call('after','info')):self.after_cancel(job)
        except tk.TclError:pass
        # Closed tabs and dialogs leave Tk images in reference cycles. Free them
        # now, on the Tk thread, so a transfer thread never has to.
        import gc;gc.collect()
        tk.Tk.destroy(self)
    def init_workspace(self):
        self.sessions={};self.active_tab='home';self.fullscreen_active=False;self.drag_group=None
    def save_workspace_state(self):
        if not hasattr(self,'sessions'):return
        self.stash_session()
        files=[];seen=set()
        for state in self.sessions.values():
            path=str(state['doc'].path.resolve());identity=self.library._path_key(path)
            if identity in seen:continue
            seen.add(identity)
            files.append({'path':path,'page':state['page'],'zoom':state['scale'],'view':state['view'],'offset':state.get('offset',0),'fit':state.get('fit',False),'fit_mode':state.get('fit_mode')})
        active=str(self.doc.path.resolve()) if self.doc else 'home'
        self.preferences['last_workspace']={'files':files,'active':active};self.save_preferences()
    def restore_last_document(self,extra_path=None):
        snapshot=self.preferences.get('last_workspace')
        records=snapshot.get('files') if isinstance(snapshot,dict) else None
        if not isinstance(records,list):
            # Older editions did not store the open-tab set. Seed the first
            # restoration from available recent files, then save exact tabs.
            records=list(reversed(self.recent_items()));snapshot={}
        seen=set();opened={};skipped=0
        for value in records:
            if not isinstance(value,dict):continue
            path=value.get('path');identity=self.library._path_key(path)
            if not identity or identity in seen:continue
            seen.add(identity)
            if not Path(path).is_file():skipped+=1;continue
            restore=self.preferences.get('restore_position',True)
            state=self.library._record(path,value if restore else {'view':self.preferences.get('layout','连续滚动')})
            state.update(fit=value.get('fit') is True if restore else True,fit_mode=value.get('fit_mode') if restore and value.get('fit_mode') in ('width','height') else None)
            self._restore_file_state=state
            try:
                self.open(path)
                key=next((key for key,item in self.sessions.items() if self.library._path_key(item['doc'].path)==identity),None)
                if key:opened[identity]=key
            except Exception:skipped+=1
            finally:self._restore_file_state=None
        active=snapshot.get('active')
        if active=='home':self.show_home()
        elif self.library._path_key(active) in opened:self.activate_tab(opened[self.library._path_key(active)])
        elif not opened:self.show_home()
        if extra_path:self.guard(lambda:self.open(extra_path))
        if skipped:self.status.set(tr('已跳过 {0} 个无法恢复的文件').format(skipped))
    def stash_session(self):
        if self.doc and self.active_tab in self.sessions:
            self.remember()
            self.sessions[self.active_tab].update(doc=self.doc,page=self.page,scale=self.scale,view=self.view.get(),fit=self.fit_width,fit_mode=getattr(self,'fit_mode',None),offset=self.reading_offset())
    def register_document(self,document,state):
        self.stash_session();key=uuid4().hex
        self.sessions[key]={'doc':document,'page':min(state.get('page',0),len(document)-1),'scale':state.get('zoom',1.0),'view':state.get('view',self.preferences.get('layout','连续滚动')),'fit':state.get('fit',not bool(state)),'fit_mode':state.get('fit_mode'),'offset':state.get('offset',0)}
        self.activate_tab(key)
    def activate_tab(self,key):
        if key!='home' and key not in self.sessions:return
        self.stash_session();self.hide_toolbar();self.hide_markup_palette();self.clear_signature_selection();self.cancel_render_jobs();self.active_tab=key;self.mode=None
        self.images.clear();self.positions.clear();self.canvas.delete('all');self.text_anchor=None;self.selected_text=''
        if key=='home':
            self.doc=None;self.refresh_bookmarks();self.bottom_page_total.set('/ —');self.pages.delete(0,'end');self.page_entry.set('');self.page_label.set(tr('未打开文件'));self.update_title();DesktopFeatures.show_home(self)
        else:
            state=self.sessions[key];self.doc=state['doc'];self.page=state['page'];self.scale=state['scale'];self.fit_width=state['fit'];self.fit_mode=state.get('fit_mode','width' if state['fit'] else None);self.view.set(state['view']);self.sync_display_options();self.sizes=self.doc.page_sizes();self.refresh(jump=True,offset=state['offset'])
        self.refresh_tabs()
    def cancel_render_jobs(self):
        for name in ('render_job','resize_job'):
            value=getattr(self,name,None)
            if value:
                try:self.after_cancel(value)
                except tk.TclError:pass
            setattr(self,name,None)
    def show_home(self):
        self.activate_tab('home')
    def toggle_file_star(self,path):
        import time
        identity=str(Path(path).resolve()).casefold();record=None
        for state in self.sessions.values():
            if str(state['doc'].path.resolve()).casefold()==identity:
                record={'page':state['page'],'zoom':state['scale'],'view':state['view'],'offset':state.get('offset',0),'updated':time.time()}
                if self.doc is state['doc']:record.update(page=self.page,zoom=self.scale,view=self.view.get(),offset=self.reading_offset())
                break
        self.library.set_starred(path,not self.library.is_starred(path),record);self.refresh_tabs()
        frame=getattr(self,'home_frame',None)
        if frame and frame.winfo_exists() and hasattr(frame,'_library_view'):frame._library_view.populate(str(Path(path).resolve()))
    def build_tabs(self):
        self.tab_strip=tk.Frame(self,bg='#f6f7f9');self.tab_strip.pack(fill='x')
        self.tab_canvas=tk.Canvas(self.tab_strip,height=30,highlightthickness=0,bg='#f6f7f9',xscrollincrement=40)
        for text,direction in [('›',1),('‹',-1)]:
            button=tk.Button(self.tab_strip,text=text,bg='#ffffff',fg='#263447',relief='flat',width=2,command=lambda v=direction:self.tab_canvas.xview_scroll(v,'units'));button.pack(side='right',fill='y');Tooltip(button,tr('滚动标签页'))
        self.tab_canvas.pack(side='left',fill='x',expand=True)
        self.tab_content=tk.Frame(self.tab_canvas,bg='#f6f7f9');self.tab_canvas.create_window((0,0),window=self.tab_content,anchor='nw')
        self.tab_content.bind('<Configure>',lambda e:self.tab_canvas.configure(scrollregion=self.tab_canvas.bbox('all')))
        self.tab_canvas.bind('<MouseWheel>',lambda e:self.tab_canvas.xview_scroll(-1 if e.delta>0 else 1,'units'))
        self.bind('<Control-Tab>',lambda e:self.cycle_tabs(1));self.bind('<Control-Shift-Tab>',lambda e:self.cycle_tabs(-1));self.refresh_tabs()
    def cycle_tabs(self,delta):
        keys=['home',*self.sessions];self.activate_tab(keys[(keys.index(self.active_tab)+delta)%len(keys)]);return 'break'
    def refresh_tabs(self):
        if not hasattr(self,'tab_content') or not self.tab_content.winfo_exists():return
        p=self.palette()
        for child in self.tab_content.winfo_children():child.destroy()
        for key in ['home',*self.sessions]:
            doc=self.sessions[key]['doc'] if key!='home' else None
            origin,tip=self.tab_origin(doc.path) if doc and hasattr(self,'tab_origin') else ('',str(doc.path) if doc else tr('主页'))
            title=tr('主页') if not doc else doc.path.name+(' *' if doc.dirty else '')
            selected=key==self.active_tab;bg=p['surface'] if selected else p['bg'];fg=p['text'] if selected else p['muted']
            tab_width=156 if doc else 80
            frame=tk.Canvas(self.tab_content,bg=p['bg'],highlightthickness=0,borderwidth=0,width=tab_width,height=28);frame.pack(side='left',padx=(3,0),pady=1)
            art=Image.new('RGB',(tab_width*3,84),p['bg']);draw=ImageDraw.Draw(art)
            draw.rounded_rectangle((3,3,tab_width*3-7,79),radius=24,fill=bg,outline=p['rail'] if selected else p['bg'],width=2)
            if selected:draw.rounded_rectangle((36,76,tab_width*3-36,80),radius=2,fill=p['accent'])
            frame._surface=ImageTk.PhotoImage(art.resize((tab_width,28),Image.Resampling.LANCZOS),master=self);frame.create_image(0,0,image=frame._surface,anchor='nw')
            text_x=49 if doc and origin else 29 if doc else 6
            text_width=tab_width-text_x-28 if doc else tab_width-12
            font=tkfont.nametofont('TkDefaultFont');short=title
            while font.measure(short)>text_width-4 and len(short)>1:short=short[:-1]
            if short!=title:short=short.rstrip()+'…'+(' *' if doc and doc.dirty else '')
            button=tk.Button(frame,text=short,bg=bg,fg=fg,activebackground=p['selection'],activeforeground=fg,relief='flat',borderwidth=0,highlightthickness=0,font=('Segoe UI',9),anchor='w',padx=5,command=lambda k=key:self.guard(lambda:self.activate_tab(k)))
            button.place(x=text_x,y=3,width=text_width,height=21);Tooltip(button,tip)
            button.bind('<Button-2>',lambda e,k=key:self.guard(lambda:self.close_tab(k)))
            if doc:
                from home_ui import star_image,cloud_image
                if origin:
                    cloud=tk.Label(frame,bg=bg,borderwidth=0,highlightthickness=0)
                    cloud._origin_icon=True;cloud._picture=cloud_image(self,p['muted']);cloud.configure(image=cloud._picture);cloud.place(x=29,y=5,width=18,height=18);Tooltip(cloud,tip)
                    cloud.bind('<Button-1>',lambda e,k=key:self.guard(lambda:self.activate_tab(k)))
                starred=self.library.is_starred(doc.path)
                star=tk.Button(frame,bg=bg,activebackground=p['selection'],relief='flat',borderwidth=0,highlightthickness=0,cursor='hand2',command=lambda d=doc:self.guard(lambda:self.toggle_file_star(d.path)))
                star._picture=star_image(self,p['accent'] if starred else p['muted'],starred);star.configure(image=star._picture);star.place(x=4,y=3,width=22,height=21);Tooltip(star,tr('取消星标' if starred else '添加星标'))
                tk.Button(frame,text='×',bg=bg,fg=fg,activebackground=p['selection'],relief='flat',borderwidth=0,highlightthickness=0,font=('Segoe UI',10),command=lambda k=key:self.guard(lambda:self.close_tab(k))).place(x=tab_width-27,y=4,width=20,height=20)
            if selected:active_frame=frame
        from interaction import install_feedback
        install_feedback(self,self.tab_content)
        def reveal():
            if not active_frame.winfo_exists() or not self.tab_canvas.winfo_exists():return
            total=max(1,self.tab_content.winfo_width());left=self.tab_canvas.canvasx(0);visible=self.tab_canvas.winfo_width();x=active_frame.winfo_x();end=x+active_frame.winfo_width()
            if x<left:self.tab_canvas.xview_moveto(x/total)
            elif end>left+visible:self.tab_canvas.xview_moveto(max(0,(end-visible)/total))
        self.after_idle(reveal)
    def update_title(self):
        DesktopFeatures.update_title(self);self.refresh_tabs()
    def close_tab(self,key):
        if key=='home' or key not in self.sessions:return
        self.stash_session();doc=self.sessions[key]['doc']
        if doc.dirty and not messagebox.askyesno(tr('未保存的修改'),tr('关闭 {0} 并放弃未保存的修改？').format(doc.path.name),parent=self):return
        keys=['home',*self.sessions];replacement=keys[max(0,keys.index(key)-1)];del self.sessions[key]
        if key==self.active_tab:self.doc=None;self.active_tab='home';self.activate_tab(replacement)
        else:self.refresh_tabs()
    def close_document(self):self.close_tab(self.active_tab)
    def confirm_close_workspace(self):
        self.stash_session();dirty=[v['doc'].path.name for v in self.sessions.values() if v['doc'].dirty]
        return not dirty or messagebox.askyesno(tr('未保存的修改'),tr('以下文件有未保存修改，仍然退出？')+'\n\n'+'\n'.join(dirty),parent=self)
    def legacy_toolbar_group(self,key,label):
        group=tk.Frame(self.toolbar_dock,bg='#343941',borderwidth=2,relief='raised',padx=3,pady=2)
        grip=tk.Label(group,text='⋮⋮',bg='#454b54',fg='#263447',font=('Segoe UI',11,'bold'),cursor='fleur',padx=2);grip.pack(side='left',fill='y')
        Tooltip(grip,tr(label)+' · '+tr('拖动以移动工具组'))
        grip.bind('<ButtonPress-1>',lambda e,k=key:self.start_group_drag(k))
        grip.bind('<B1-Motion>',lambda e,k=key:group.configure(relief='sunken'))
        grip.bind('<ButtonRelease-1>',lambda e,k=key:self.guard(lambda:self.end_group_drag(k,e)))
        self.tool_groups[key]=group;return group
    def legacy_start_group_drag(self,key):self.drag_group=key;self.tool_groups[key].configure(relief='sunken')
    def move_group(self,key,row,index):
        rows=[list(v) for v in self.group_rows]
        for values in rows:
            if key in values:values.remove(key)
        rows[row].insert(max(0,min(index,len(rows[row]))),key);self.group_rows=rows;self.preferences['toolbar_groups']=rows;self.save_preferences();self.arrange_groups()
    def legacy_end_group_drag(self,key,event):
        self.tool_groups[key].configure(relief='raised');self.drag_group=None
        targets=[(name,group) for name,group in self.tool_groups.items() if name!=key]
        if not targets:return
        name,group=min(targets,key=lambda item:abs(event.x_root-(item[1].winfo_rootx()+item[1].winfo_width()/2))+2*abs(event.y_root-(item[1].winfo_rooty()+item[1].winfo_height()/2)))
        row=next(row for row,values in enumerate(self.group_rows) if name in values)
        filtered=[v for v in self.group_rows[row] if v!=key];index=filtered.index(name)+(event.x_root>group.winfo_rootx()+group.winfo_width()/2)
        self.move_group(key,row,index)
    def sync_display_options(self):
        if not hasattr(self,'display_columns'):
            self.display_columns=tk.StringVar(master=self);self.display_scroll=tk.StringVar(master=self)
        self.display_columns.set('double' if self.view.get() in ('双页','双页连续') else 'single')
        self.display_scroll.set('continuous' if self.view.get() in ('连续滚动','双页连续') else 'paged')
    def apply_display_options(self):
        double=self.display_columns.get()=='double';continuous=self.display_scroll.get()=='continuous'
        self.view.set(('双页连续' if continuous else '双页') if double else ('连续滚动' if continuous else '单页'));self.change_view()
    def build_display_options(self,menu):
        self.sync_display_options()
        for label,value,key in [('单页','single','Ctrl+Alt+1'),('双页','double','Ctrl+Alt+2')]:
            def choose(v=value):self.display_columns.set(v);self.apply_display_options()
            menu.add_radiobutton(label=tr(label),variable=self.display_columns,value=value,accelerator=key,command=lambda f=choose:self.guard(f))
            self.bind('<Control-Alt-'+key[-1]+'>',lambda e,f=choose:self.guard(f))
        menu.add_separator()
        for label,value,key in [('分页','paged','Ctrl+Alt+3'),('连续滚动','continuous','Ctrl+Alt+4')]:
            def choose(v=value):self.display_scroll.set(v);self.apply_display_options()
            menu.add_radiobutton(label=tr(label),variable=self.display_scroll,value=value,accelerator=key,command=lambda f=choose:self.guard(f))
            self.bind('<Control-Alt-'+key[-1]+'>',lambda e,f=choose:self.guard(f))
        menu.add_separator();menu.add_command(label=tr('适应宽度'),accelerator='Ctrl+2',command=lambda:self.guard(self.fit));menu.add_command(label=tr('适应页面高度'),accelerator='Ctrl+3',command=lambda:self.guard(self.fit_height))
        self.bind('<Control-Key-2>',lambda e:self.guard(self.fit));self.bind('<Control-Key-3>',lambda e:self.guard(self.fit_height))

    def reset_toolbar_layout(self):
        self.group_rows=[list(row) for row in DEFAULT_GROUPS]
        for key in list(self.floating_groups):self.dock_group(key)
        self.preferences.update(toolbar_groups=self.group_rows,toolbar_layout_version=2,hidden_groups=[],collapsed_groups=[],toolbars_collapsed=False);self.save_preferences();self.arrange_groups()
    def toolbar_resized(self,event):
        if event.width==getattr(self,'_toolbar_width',None):return
        self._toolbar_width=event.width
        job=getattr(self,'_toolbar_layout_job',None)
        if job:
            try:self.after_cancel(job)
            except tk.TclError:pass
        def arrange():self._toolbar_layout_job=None;self.arrange_groups()
        self._toolbar_layout_job=self.after(80,arrange)
    def legacy_arrange_groups(self):
        self.update_idletasks()
        for group in self.tool_groups.values():
            width=sum(child.winfo_reqwidth()+2*int(child.pack_info().get('padx',0))+2*int(child.pack_info().get('ipadx',0)) for child in group.winfo_children())+12
            group.configure(width=width,height=48);group.pack_propagate(False)
        for group in self.tool_groups.values():group.grid_forget()
        for row in range(getattr(self,'_display_toolbar_rows',2)):self.toolbar_dock.grid_rowconfigure(row,minsize=0)
        available=self.toolbar_dock.winfo_width()-16
        if available<200:available=max(884,self.winfo_width()-16)
        row=-1
        for values in self.group_rows:
            if not values:continue
            row+=1;column=0;used=0
            for key in values:
                size=self.tool_groups[key].winfo_reqwidth()+8
                if column and used+size>available:row+=1;column=0;used=0
                self.tool_groups[key].grid(row=row,column=column,padx=4,pady=3,sticky='nw');used+=size;column+=1
                self.toolbar_dock.grid_rowconfigure(row,minsize=54)
        self._display_toolbar_rows=row+1
    def build_grouped_toolbar(self):
        self.build_ribbon_tabs()
        self.toolbar_dock=tk.Frame(self,bg='#333840',padx=6,pady=1);self.toolbar_dock.pack(fill='x');self.tool_groups={};self.group_shells={};self.floating_groups={};self.icon_cache={};self.toolbar_items=[]
        self.toolbar_dock.grid_rowconfigure(0,minsize=0);self.toolbar_dock.grid_rowconfigure(1,minsize=0)
        self.toolbar_dock.bind('<Configure>',self.toolbar_resized)
        file=self.toolbar_group('file','文件')
        actions=[('打开 PDF','open',self.open),('保存','save',self.save),('另存为','saveas',self.save_as),('最近阅读','recent',self.show_home),('打印','print',self.print_pdf),('查找文字','search',self.search)]
        if hasattr(self,'cloud_window'):actions.insert(3,('云端书库','upload',self.cloud_window))
        for label,key,action in actions:
            button=self.tool_button(file,label,key,action);self.toolbar_items.append((label,button))
            if label not in self.preferences.get('hidden_tools',[]):button.pack(side='left',padx=1)
        editing=self.toolbar_group('editing','编辑工具')
        for label,key,action in [('拖动页面','hand',self.hand_tool),('选择文字','text',self.select_text),('区域高亮','highlight',self.highlight_options),('直线','line',lambda:self.shape_tool('line')),('方框','rectangle',lambda:self.shape_tool('rectangle')),('撤销','undo',self.undo),('重做','redo',self.redo)]:self.tool_button(editing,label,key,action).pack(side='left',padx=1)
        for group_key,group_label,tools in [
            ('insert','插入',[('添加文字','text',lambda:self.set_mode('text')),('添加图片','image',self.insert_image),('填写和签名','signature',self.signature),('注释','comment',lambda:self.set_mode('comment'))]),
            ('organize','组织页面',[('旋转页面','rotate',self.rotate_options),('删除页面','delete',self.delete),('分割 PDF','split',self.split_pdf),('提取页面','extract',self.extract),('合并文件','merge',self.merge)]),
            ('review','审阅',[('扫描和 OCR','ocr',self.ocr),('保护','lock',self.encrypt),('去掉加密','unlock',self.decrypt),('去掉水印','watermark',self.remove_watermark),('文档属性','properties',self.properties)]),
            ('help','帮助',[('首选项','settings',self.settings),('关于','info',self.about)])]:
            group=self.toolbar_group(group_key,group_label)
            for label,key,action in tools:
                button=self.tool_button(group,label,key,action,show_text=True);button.configure(style='Toolbar.TButton');button.pack(side='left',padx=2)
        navigation=self.toolbar_group('navigation','页面导航')
        for label,key,action in [('上一页','previous',lambda:self.navigate(-1)),('下一页','next',lambda:self.navigate(1))]:self.tool_button(navigation,label,key,action).pack(side='left')
        zoom=self.toolbar_group('zoom','缩放')
        for label,key,action in [('缩小','minus',lambda:self.zoom(-.15)),('放大','plus',lambda:self.zoom(.15)),('适应宽度','fit',self.fit),('适应页面高度','fit_height',self.fit_height)]:self.tool_button(zoom,label,key,action).pack(side='left')
        workspace=self.toolbar_group('workspace','视图')
        for label,key,action in [('主页','home',self.show_home),('跳转页面','goto',self.go_to_page),('页面导航','sidebar',lambda:self.toggle_panel('left')),('工具','tools',lambda:self.toggle_panel('right'))]:self.tool_button(workspace,label,key,action).pack(side='left')
        page=self.toolbar_group('page','页码');self.page_entry=tk.StringVar();self.page_label=tk.StringVar(value=tr('未打开文件'))
        entry=ttk.Entry(page,textvariable=self.page_entry,width=5,justify='center');entry.pack(side='left',padx=5);entry.bind('<Return>',lambda e:self.guard(lambda:self.go_to_page(from_entry=True)));Tooltip(entry,tr('输入页码后按 Enter'))
        tk.Label(page,textvariable=self.page_label,width=18,anchor='center',bg='#343941',fg='white',font=('Segoe UI',10)).pack(side='left',padx=4)
        layout=self.toolbar_group('layout','页面显示');self.layout_button=ttk.Menubutton(layout,text=tr('双页' if self.view.get() in ('双页','双页连续') else '单页')+' · '+tr('连续滚动' if self.view.get() in ('连续滚动','双页连续') else '分页')+' ▾',style='Toolbar.TMenubutton');self.layout_button.pack(side='left')
        modes=tk.Menu(self.layout_button,tearoff=False);self.layout_button.configure(menu=modes)
        self.build_display_options(modes)
        languages=self.toolbar_group('language','界面语言');language=ttk.Menubutton(languages,text='English / 中文 / 日本語 ▾',style='Toolbar.TMenubutton');language.pack(side='left');menu=tk.Menu(language,tearoff=False);language.configure(menu=menu)
        import i18n
        for name,code in i18n.LANGUAGES.items():menu.add_command(label=name,command=lambda c=code:self.switch_language(c))
        screen=self.toolbar_group('screen','全屏');self.tool_button(screen,'全屏','fullscreen',self.fullscreen).pack(side='left');self.tool_button(screen,'切换标签页','next',lambda:self.cycle_tabs(1)).pack(side='left')
        if self.preferences.get('toolbar_layout_version',0)<2:self.preferences.update(toolbar_groups=[list(row) for row in DEFAULT_GROUPS],toolbar_layout_version=2);self.save_preferences()
        saved=self.preferences.get('toolbar_groups',DEFAULT_GROUPS);flat=[k for row in saved for k in row] if isinstance(saved,list) and len(saved)==2 and all(isinstance(row,list) for row in saved) else []
        self.group_rows=[list(v) for v in saved] if len(flat)==len(self.tool_groups) and set(flat)==set(self.tool_groups) else [list(v) for v in DEFAULT_GROUPS];self.arrange_groups()
        for key,position in list(self.preferences.get('floating_toolbars',{}).items()):
            if key in self.tool_groups and key not in self.preferences.get('hidden_groups',[]):self.after_idle(lambda k=key,p=position:self.float_group(k,*p))
    def fullscreen(self,enabled=None):
        enabled=not self.fullscreen_active if enabled is None else bool(enabled)
        if enabled==self.fullscreen_active:return
        self.fullscreen_active=enabled;self.attributes('-fullscreen',enabled)
        if enabled:
            self.configure(menu='');self.ribbon_strip.pack_forget();self.tab_strip.pack_forget();self.status_bar.pack_forget()
            for widget in (self.left_panel,self.left_rail,self.right_panel,self.right_rail):widget.pack_forget()
        else:
            self.configure(menu=self.main_menu);self.tab_strip.pack(fill='x',before=self.toolbar_dock if self.toolbar_dock.winfo_manager() else self.body);self.ribbon_strip.pack(fill='x',before=self.toolbar_dock if self.toolbar_dock.winfo_manager() else self.body);self.status_bar.pack(fill='x',after=self.body)
            if not self.preferences.get('left_collapsed'):self.left_panel.pack(side='left',fill='y',before=self.center)
            self.left_rail.pack(side='left',fill='y',before=self.center)
            if not self.preferences.get('right_collapsed'):self.right_panel.pack(side='right',fill='y',before=self.center)
            self.right_rail.pack(side='right',fill='y',before=self.center)
        self.update_panel_arrows()
        if self.doc:self.after_idle(lambda:self.guard(self.refresh))
    def toggle_panel(self,side):
        if self.fullscreen_active:return
        DesktopFeatures.toggle_panel(self,side)
    def restore_fullscreen_chrome(self):
        if self.fullscreen_active:
            self.configure(menu='');self.ribbon_strip.pack_forget();self.tab_strip.pack_forget();self.status_bar.pack_forget()
            for widget in (self.left_panel,self.left_rail,self.right_panel,self.right_rail):widget.pack_forget()
