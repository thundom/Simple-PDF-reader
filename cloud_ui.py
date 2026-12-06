"""Personal cloud-library presentation; transfers belong to the App controller."""
import datetime
import tkinter as tk
from tkinter import ttk,font as tkfont
from PIL import Image,ImageDraw,ImageTk

from i18n import tr
from themes import readable
from ui import Tooltip,icon


def drive_icon(master):
    """A small, crisp provider mark with a transparent center."""
    image=Image.new('RGBA',(108,96));draw=ImageDraw.Draw(image)
    draw.polygon(((40,10),(10,62),(24,86),(54,34)),fill='#34a853')
    draw.polygon(((40,10),(68,10),(98,62),(70,62)),fill='#fbbc04')
    draw.polygon(((24,86),(10,62),(98,62),(84,86)),fill='#4285f4')
    return ImageTk.PhotoImage(image.resize((34,30),Image.Resampling.LANCZOS),master=master)


class CloudLibraryView:
    def __init__(self,app,window):
        self.app,self.window=app,window;self.items=[];self._traces=[];self._doc_job=None
        app.ensure_cloud_ui_state();p=app.palette();self.p=p
        window._cloud_view=self;window.configure(bg=p['bg'])
        style=ttk.Style(app)
        style.configure('Cloud.Surface.TFrame',background=p['surface'])
        style.configure('Cloud.Surface.TLabel',background=p['surface'],foreground=p['text'])
        style.configure('Cloud.Muted.TLabel',background=p['bg'],foreground=p['muted'],font=('Segoe UI',9))
        style.configure('Cloud.SurfaceMuted.TLabel',background=p['surface'],foreground=p['muted'],font=('Segoe UI',9))
        style.configure('Cloud.TCheckbutton',background=p['surface'],foreground=p['text'])
        style.map('Cloud.TCheckbutton',background=[('active',p['surface'])],foreground=[('active',p['text'])])
        style.configure('Cloud.Treeview',background=p['surface'],fieldbackground=p['surface'],foreground=p['text'],rowheight=36,font=('Segoe UI',10),borderwidth=0)
        style.configure('Cloud.Treeview.Heading',background=p['bg'],foreground=p['muted'],font=('Segoe UI',9),padding=(8,7),relief='flat',borderwidth=0)
        style.map('Cloud.Treeview',background=[('selected',p['selection'])],foreground=[('selected',readable(p['selection']))])
        style.map('Cloud.Treeview.Heading',background=[('active',p['bg'])],foreground=[('active',p['text'])])

        body=ttk.Frame(window,padding=(20,17,20,14));body.pack(fill='both',expand=True)
        # Account and destination share one card, so "where does it go" reads at a glance.
        card=ttk.Frame(body,style='Cloud.Surface.TFrame',padding=(14,12));card.pack(fill='x',pady=(0,12))
        account=ttk.Frame(card,style='Cloud.Surface.TFrame');account.pack(fill='x',pady=(0,10))
        self.icon=drive_icon(app);ttk.Label(account,image=self.icon,style='Cloud.Surface.TLabel').pack(side='left',padx=(0,9))
        ttk.Label(account,text='Google Drive',style='Cloud.Surface.TLabel',font=('Segoe UI',15,'bold')).pack(side='left')
        self.status_dot=tk.Canvas(account,width=10,height=10,bg=p['surface'],highlightthickness=0,borderwidth=0);self.status_dot.pack(side='left',padx=(14,5))
        self.account_label=ttk.Label(account,textvariable=app.cloud_account_var,style='Cloud.SurfaceMuted.TLabel',wraplength=260)
        self.account_label.pack(side='left')
        self.sign_in=ttk.Button(account,text=tr('登录'),style='Accent.TButton',command=lambda:self.invoke('cloud_login'));self.sign_in.pack(side='right')
        self.sign_out=ttk.Button(account,text=tr('退出登录'),command=lambda:self.invoke('cloud_logout'));self.sign_out.pack(side='right')
        body_parent=body;body=card

        folder_row=ttk.Frame(body,style='Cloud.Surface.TFrame');folder_row.pack(fill='x')
        ttk.Label(folder_row,text=tr('同步文件夹名称'),style='Cloud.SurfaceMuted.TLabel').pack(side='left',padx=(0,10))
        self.folder=tk.StringVar(master=app,value=app.preferences.get('cloud_folder','simple PDF library'))
        self.folder_entry=ttk.Entry(folder_row,textvariable=self.folder);self.folder_entry.pack(side='left',fill='x',expand=True)
        self.folder_entry.bind('<Return>',lambda event:self.app.guard(self.save_folder))
        self.folder_save=ttk.Button(folder_row,text=tr('保存'),command=lambda:app.guard(self.save_folder));self.folder_save.pack(side='left',padx=(8,0))
        ttk.Label(body,text=tr('文件保存在应用专用空间，普通 Drive 网页文件列表中不可见。'),style='Cloud.SurfaceMuted.TLabel').pack(anchor='w',pady=(6,0))
        body=body_parent

        sync=ttk.Frame(body,style='Cloud.Surface.TFrame',padding=(12,11));sync.pack(fill='x',pady=(0,14))
        for column in range(3):sync.columnconfigure(column,weight=1,uniform='sync')
        sync_heading=ttk.Frame(sync,style='Cloud.Surface.TFrame');sync_heading.grid(row=0,column=0,columnspan=3,sticky='ew',pady=(0,7))
        ttk.Label(sync_heading,text=tr('同步'),style='Cloud.Surface.TLabel',font=('Segoe UI',10,'bold')).pack(side='left')
        self.auto=app.cloud_auto_var if hasattr(app,'cloud_auto_var') else tk.BooleanVar(master=app,value=app.preferences.get('cloud_auto_sync',False))
        self.auto_check=ttk.Checkbutton(sync_heading,text=tr('自动同步'),variable=self.auto,style='Cloud.TCheckbutton',command=lambda:self.app.guard(lambda:self.app.set_auto_sync(self.auto.get())))
        self.auto_check.pack(side='right')
        self.target_label=tk.Label(sync_heading,width=1,anchor='w',font=('Segoe UI',9),padx=0,pady=0,borderwidth=0,bg=p['surface'],fg=p['muted'])
        self.target_label.pack(side='left',fill='x',expand=True,padx=(10,8))
        self.target_tooltip=Tooltip(self.target_label,'')
        self.target_label.bind('<Configure>',lambda event:self.refresh_target())
        self.button_icons=[icon(app,'upload',p['accent_text'],20),icon(app,'default',p['text'],20),icon(app,'recent',p['text'],20),icon(app,'cloud',p['muted'],48)]
        self.sync_smart=ttk.Button(sync,text=tr('智能同步'),style='Accent.TButton',command=lambda:self.invoke('sync_now'))
        self.sync_smart.grid(row=1,column=0,sticky='ew',padx=(0,5))
        self.sync_file=ttk.Button(sync,text=' '+tr('同步 PDF 文件'),image=self.button_icons[1],compound='left',command=lambda:self.invoke('sync_pdf_file'))
        self.sync_file.grid(row=1,column=1,sticky='ew',padx=5)
        self.sync_state=ttk.Button(sync,text=' '+tr('仅同步进度和书签'),image=self.button_icons[2],compound='left',command=lambda:self.invoke('sync_reading_state'))
        self.sync_state.grid(row=1,column=2,sticky='ew',padx=(5,0))
        self.smart_help=ttk.Label(sync,text=tr('自动选择同步方式；没有变化时不上传。'),style='Cloud.SurfaceMuted.TLabel',wraplength=240,justify='left')
        self.smart_help.grid(row=2,column=0,sticky='nw',padx=(2,7),pady=(6,0))
        self.file_help=ttk.Label(sync,text=tr('先保存当前编辑，再备份 PDF 内容、书签和阅读进度。'),style='Cloud.SurfaceMuted.TLabel',wraplength=360,justify='left')
        self.file_help.grid(row=2,column=1,sticky='nw',padx=7,pady=(6,0))
        self.state_help=ttk.Label(sync,text=tr('仅更新阅读位置和书签；云端 PDF 内容保持不变。'),style='Cloud.SurfaceMuted.TLabel',wraplength=360,justify='left')
        self.state_help.grid(row=2,column=2,sticky='nw',padx=(7,2),pady=(6,0))
        sync.bind('<Configure>',lambda event:self.wrap_help(max(160,event.width//3-24)))

        library=ttk.Frame(body);library.pack(fill='x',pady=(0,7))
        ttk.Label(library,text=tr('云端书籍'),font=('Segoe UI',11,'bold')).pack(side='left')
        self.count=tk.StringVar(master=app,value='0');ttk.Label(library,textvariable=self.count,style='Cloud.Muted.TLabel').pack(side='left',padx=9)
        self.refresh_button=ttk.Button(library,text=tr('刷新书库'),command=lambda:self.invoke('refresh_cloud_library'));self.refresh_button.pack(side='right')
        self.delete_button=ttk.Button(library,text=tr('删除'),command=self.delete_selected);self.delete_button.pack(side='right',padx=(7,7))
        self.open_button=ttk.Button(library,text=tr('继续阅读'),command=self.open_selected);self.open_button.pack(side='right')

        table_frame=ttk.Frame(body,style='Cloud.Surface.TFrame');table_frame.pack(fill='both',expand=True)
        self.table=ttk.Treeview(table_frame,columns=('name','page','updated'),show='headings',selectmode='browse',style='Cloud.Treeview',height=6)
        for key,label,width,minimum in (('name','文件名',390,220),('page','保存页码',120,90),('updated','更新时间',150,125)):
            self.table.heading(key,text=tr(label),anchor='w' if key=='name' else 'center')
            self.table.column(key,width=width,minwidth=minimum,stretch=key=='name',anchor='w' if key=='name' else 'center')
        scrollbar=ttk.Scrollbar(table_frame,command=self.table.yview);scrollbar.pack(side='right',fill='y')
        self.table.configure(yscrollcommand=scrollbar.set);self.table.pack(side='left',fill='both',expand=True)
        self.empty=ttk.Label(table_frame,text=tr('云端书籍会显示在这里'),image=self.button_icons[3],compound='top',style='Cloud.SurfaceMuted.TLabel',font=('Segoe UI',11),justify='center')
        self.table.bind('<<TreeviewSelect>>',lambda event:self.refresh_controls())
        self.table.bind('<Double-1>',lambda event:self.open_selected())
        self.table.bind('<Return>',lambda event:self.open_selected())

        footer=ttk.Frame(body);footer.pack(side='bottom',fill='x',before=table_frame)
        self.prompt=tk.BooleanVar(master=app,value=app.preferences.get('prompt_close_sync',True))
        self.prompt_check=ttk.Checkbutton(footer,text=tr('关闭已同步 PDF 时提示更新阅读进度'),variable=self.prompt,command=self.save_prompt);self.prompt_check.pack(anchor='w',pady=(10,7))
        self.progress=ttk.Progressbar(footer,variable=app.cloud_progress_var,maximum=100,mode='determinate');self.progress.pack(fill='x',pady=(2,5))
        self.status_label=ttk.Label(footer,textvariable=app.cloud_status_var,style='Cloud.Muted.TLabel',wraplength=800);self.status_label.pack(anchor='w')
        self.background_help=ttk.Label(footer,text=tr('可返回阅读或关闭此窗口；同步将在后台继续。'),style='Cloud.Muted.TLabel');self.background_help.pack(anchor='w',pady=(4,0))
        footer.bind('<Configure>',lambda event:self.status_label.configure(wraplength=max(200,event.width)))

        for variable in (app.cloud_busy_var,app.cloud_account_var):
            self._traces.append((variable,variable.trace_add('write',lambda *args:self.refresh_controls())))
        if hasattr(app,'cloud_progress_mode_var'):
            variable=app.cloud_progress_mode_var;self._traces.append((variable,variable.trace_add('write',lambda *args:self.apply_progress_mode())))
        window.protocol('WM_DELETE_WINDOW',window.destroy);window.bind('<Destroy>',self.cleanup,add='+')
        self.show_books(getattr(app,'cloud_library_items',[]));self.refresh_controls();self.apply_progress_mode();self.poll_document()

    def wrap_help(self,width):
        for label in (self.smart_help,self.file_help,self.state_help):label.configure(wraplength=width)

    def document_state(self):
        document=getattr(self.app,'doc',None)
        return id(document),getattr(document,'path',None),getattr(self.app,'page',0),len(document) if document is not None else 0

    def refresh_target(self):
        document=getattr(self.app,'doc',None)
        if document is None:
            text=tr('请先打开 PDF')
        else:
            name=document.path.name;total=len(document);page=getattr(self.app,'page',0)+1
            text=tr('当前文件：{0} · 第 {1} / {2} 页').format(name,page,total)
            self.target_tooltip.text=text
            font=tkfont.Font(font=self.target_label.cget('font'))
            width=self.target_label.winfo_width()
            if width>1 and font.measure(text)>width:
                while name and font.measure(tr('当前文件：{0} · 第 {1} / {2} 页').format(name+'…',page,total))>width:name=name[:-1]
                text=tr('当前文件：{0} · 第 {1} / {2} 页').format(name+'…',page,total)
        self.target_label.configure(text=text)
        if document is None:self.target_tooltip.text=text

    def apply_progress_mode(self):
        if not self.window.winfo_exists():return
        variable=getattr(self.app,'cloud_progress_mode_var',None)
        mode=variable.get() if variable is not None else 'determinate'
        self.progress.stop();self.progress.configure(mode=mode)
        if mode=='indeterminate':self.progress.start(18)

    def invoke(self,name,*args):
        self.app.guard(lambda:getattr(self.app,name)(*args))
        self.refresh_controls()

    def save_folder(self):
        if self.app.cloud_busy_var.get():raise ValueError(tr('云盘操作正在进行，请稍候'))
        from cloud import Cloud
        folder=Cloud.validate_folder_name(self.folder.get());changed=folder!=self.app.preferences.get('cloud_folder','simple PDF library')
        self.folder.set(folder);self.app.preferences['cloud_folder']=folder;self.app.save_preferences()
        if changed:
            self.app.cloud_library_items=[];self.show_books([])
        self.app.cloud_status_var.set(tr('已保存同步文件夹名称'))

    def save_prompt(self):
        self.app.preferences['prompt_close_sync']=self.prompt.get();self.app.save_preferences()

    def selected_item(self):
        selected=self.table.selection()
        if not selected:return None
        try:return self.items[int(selected[0])]
        except (IndexError,ValueError):return None

    def open_selected(self):
        item=self.selected_item()
        if item and not self.app.cloud_busy_var.get():self.invoke('open_cloud_book',item)

    def delete_selected(self):
        item=self.selected_item()
        if item and not self.app.cloud_busy_var.get():self.invoke('delete_cloud_book',item)

    @staticmethod
    def updated_label(value):
        if not value:return '—'
        try:return datetime.datetime.fromisoformat(str(value).replace('Z','+00:00')).astimezone().strftime('%Y-%m-%d %H:%M')
        except (TypeError,ValueError,OverflowError):return str(value)[:16]

    def show_books(self,items):
        if not self.window.winfo_exists():return
        selected=self.selected_item();identity=selected.get('id') if selected else None
        self.items=list(items or []);self.table.delete(*self.table.get_children())
        for index,item in enumerate(self.items):
            page=item.get('saved_page');count=item.get('page_count')
            label='—' if page is None else str(page)+((' / '+str(count)) if count is not None else '')
            self.table.insert('','end',iid=str(index),values=(item.get('name',''),label,self.updated_label(item.get('state_modified') or item.get('modified'))))
            if item.get('id')==identity:self.table.selection_set(str(index))
        self.count.set(str(len(self.items)));self.refresh_controls()

    def refresh_controls(self):
        if not self.window.winfo_exists():return
        status=self.app.cloud_account_status();signed=bool(status.get('signed_in'));busy=self.app.cloud_busy_var.get()
        if signed:
            self.sign_in.pack_forget()
            if not self.sign_out.winfo_manager():self.sign_out.pack(side='right')
        else:
            self.sign_out.pack_forget()
            if not self.sign_in.winfo_manager():self.sign_in.pack(side='right')
        self.status_dot.delete('all');self.status_dot.create_oval(1,1,9,9,fill='#2e9e5b' if signed else self.p['muted'],outline='')
        # An idle, empty bar reads as "stuck"; show it only while something is moving.
        if busy:
            if not self.progress.winfo_manager():self.progress.pack(fill='x',pady=(2,5),before=self.status_label)
        else:self.progress.pack_forget()
        if not self.app.cloud_account_var.get():self.app.cloud_account_var.set(status.get('label',''))
        for button in (self.sign_in,self.sign_out,self.folder_save):button.configure(state='disabled' if busy else 'normal')
        self.folder_entry.configure(state='disabled' if busy else 'normal')
        self.refresh_button.configure(state='normal' if signed and not busy else 'disabled')
        document=getattr(self.app,'doc',None)
        for button in (self.sync_smart,self.sync_file,self.sync_state):button.configure(state='normal' if signed and document and not busy else 'disabled')
        chosen=self.selected_item()
        for button in (self.open_button,self.delete_button):button.configure(state='normal' if signed and chosen and not busy else 'disabled')
        if self.items:self.empty.place_forget()
        else:
            self.empty.configure(text=tr('云端书籍会显示在这里' if signed else '登录后查看云端书籍'))
            self.empty.place(relx=.5,rely=.5,anchor='center')
        automatic=bool(self.app.preferences.get('cloud_auto_sync',False))
        self.prompt_check.configure(state='disabled' if automatic else 'normal',text=tr('已开启自动同步，关闭时不再询问' if automatic else '关闭已同步 PDF 时提示更新阅读进度'))
        if self.auto.get()!=automatic:self.auto.set(automatic)
        self.refresh_target()
        self._document_state=(*self.document_state(),signed,busy,automatic)

    def poll_document(self):
        if not self.window.winfo_exists():return
        status=self.app.cloud_account_status();state=(*self.document_state(),bool(status.get('signed_in')),self.app.cloud_busy_var.get(),bool(self.app.preferences.get('cloud_auto_sync',False)))
        if state!=getattr(self,'_document_state',None):self.refresh_controls()
        self._doc_job=self.window.after(350,self.poll_document)

    def cleanup(self,event):
        if event.widget is not self.window:return
        if self._doc_job:
            try:self.window.after_cancel(self._doc_job)
            except tk.TclError:pass
            self._doc_job=None
        try:self.progress.stop()
        except tk.TclError:pass
        for variable,identity in self._traces:
            try:variable.trace_remove('write',identity)
            except tk.TclError:pass
        self._traces.clear()
        # Tk images must be released here, on the Tk thread. Left to the garbage
        # collector they can be freed from a transfer thread, which stalls it.
        for name in ('button_icons','logo','logo_image'):
            if hasattr(self,name):setattr(self,name,None)
        if getattr(self.app,'cloud_library_window',None) is self.window:self.app.cloud_library_window=None


def build_cloud_window(app):
    existing=getattr(app,'cloud_library_window',None)
    if existing is not None:
        try:
            if existing.winfo_exists():existing.lift();existing._cloud_view.refresh_controls();return existing
        except tk.TclError:pass
    window=tk.Toplevel(app);window.title(tr('私人云端书库'));window.geometry('900x650');window.minsize(760,580)
    window.transient(app);app.cloud_library_window=window;CloudLibraryView(app,window)
    if hasattr(app,'theme_dialog'):app.theme_dialog(window)
    # No grab or wait_window: the reader stays available while App runs a job.
    def initial_refresh():
        if window.winfo_exists() and not app.cloud_busy_var.get() and app.cloud_account_status().get('signed_in') and not getattr(app,'cloud_library_items',[]):
            app.guard(app.refresh_cloud_library)
    app.after_idle(initial_refresh)
    return window
