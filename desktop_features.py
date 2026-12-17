"""Desktop menus, home library, preferences and truthful PDF properties."""
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from i18n import tr
import i18n
from library import DATA_DIR


def preferences():
    try:
        value=json.loads((DATA_DIR/'preferences.json').read_text('utf-8'))
        return value if isinstance(value,dict) else {}
    except (OSError,ValueError):
        return {}


def font_details(writer):
    rows=[]; visited=set(); known=set()
    def visit(resources):
        if not resources: return
        resources=resources.get_object()
        for tag,ref in resources.get('/Font',{}).get_object().items() if resources.get('/Font') else []:
            font=ref.get_object()
            descendant=font.get('/DescendantFonts')
            actual=descendant[0].get_object() if descendant else font
            descriptor=actual.get('/FontDescriptor')
            descriptor=descriptor.get_object() if descriptor else {}
            embedded=any(k in descriptor for k in ('/FontFile','/FontFile2','/FontFile3'))
            row=(str(font.get('/BaseFont',tag)),str(font.get('/Subtype','')),str(font.get('/Encoding','')),tr('是') if embedded else tr('否'))
            if row not in known: rows.append(row); known.add(row)
        objects=resources.get('/XObject')
        if objects:
            for ref in objects.get_object().values():
                key=(getattr(ref,'idnum',None),getattr(ref,'generation',None)) if hasattr(ref,'idnum') else id(ref)
                if key in visited: continue
                visited.add(key)
                obj=ref.get_object()
                if obj.get('/Subtype')=='/Form': visit(obj.get('/Resources'))
    for page in writer.pages: visit(page.get('/Resources'))
    return rows


from editing_features import EditingFeatures, SHORTCUTS
from themes import ThemeFeatures, THEMES, THEME_CHOICES, readable
HELP_URL='https://thundom.github.io/Simple-PDF-reader/help.html'

class DesktopFeatures(EditingFeatures,ThemeFeatures):
    def update_title(self):
        title='Navo PDF Reader & Editor — '+tr('你的私人 PDF 书库  ·  免费 / MIT')
        if self.doc: title=self.doc.path.name+(' *' if self.doc.dirty else '')+' — '+title
        self.title(title)

    def load_preferences(self):
        value=preferences();key=value.get('theme','orange')
        if key not in THEME_CHOICES:
            previous=THEMES.get(key,THEMES['orange'])
            value['theme']='cupertino_dark' if readable(previous['bg'])=='#ffffff' else 'cupertino_light'
        return value

    def save_preferences(self):
        DATA_DIR.mkdir(parents=True,exist_ok=True)
        self.preferences['language']=i18n.language
        target=DATA_DIR/'preferences.json'
        temporary=target.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.preferences,ensure_ascii=False,indent=2),'utf-8')
        os.replace(temporary,target)

    def install_shortcuts(self):
        for shortcut,action in [('<Prior>',lambda:self.page_key(-1)),('<Next>',lambda:self.page_key(1)),('<Control-k>',self.settings),('<Control-d>',self.properties),('<Control-w>',self.close_document),('<Control-q>',self.close),('<Control-g>',self.go_to_page),('<Control-Home>',lambda:self.goto_index(0)),('<Control-End>',lambda:self.goto_index(len(self.doc)-1 if self.doc else 0)),('<F11>',self.fullscreen),('<Escape>',lambda:self.fullscreen(False))]:
            self.bind(shortcut,lambda e,f=action:self.guard(f))

    def build_menus(self):
        self.shortcut_map=dict(SHORTCUTS)
        main=tk.Menu(self,tearoff=False); self.configure(menu=main);self.main_menu=main; self.menu_icons=[]; self.menu_pictures={}
        def menu(label):
            result=tk.Menu(main,tearoff=False); main.add_cascade(label=tr(label),menu=result); return result
        def command(parent,label,action,key='single',shortcut=''):
            from ui import icon
            picture=icon(self,key,'#263447'); self.menu_icons.append(picture); self.menu_pictures[key]=picture
            if label=='旋转页面':
                rotate=tk.Menu(parent,tearoff=False)
                parent.add_cascade(label=tr(label),image=picture,compound='left',menu=rotate,accelerator=self.shortcut_map.get(label,''))
                self.bind_command(label,self.rotate_options)
                for title,angle in [('顺时针 90°',90),('逆时针 90°',-90),('旋转 180°',180)]:command(rotate,title,lambda a=angle:self.rotate_page(a),'rotate')
                return
            shortcut=self.bind_command(label,action,shortcut)
            parent.add_command(label=tr(label),image=picture,compound='left',accelerator=shortcut,command=lambda:self.guard(action))
        file=menu('文件')
        for label,action,key,shortcut in [('打开 PDF',self.open,'open','Ctrl+O'),('重新打开上次文件',self.reopen,'recent',''),('创建 PDF',self.convert,'create',''),('合并文件',self.merge,'merge',''),('保存',self.save,'save','Ctrl+S'),('另存为',self.save_as,'saveas','Ctrl+Shift+S'),('导出 PDF',self.export_menu,'export',''),('关闭文件',self.close_document,'close','Ctrl+W'),('文档属性',self.properties,'properties','Ctrl+D'),('打印',self.print_pdf,'print','Ctrl+P')]: command(file,label,action,key,shortcut)
        file.add_separator(); command(file,'最近阅读',self.show_home,'recent'); command(file,'退出',self.close,'close','Ctrl+Q')
        edit=menu('编辑')
        for label,action,key,shortcut in [('撤销',self.undo,'undo','Ctrl+Z'),('重做',self.redo,'redo','Ctrl+Y'),('拖动页面',self.hand_tool,'hand',''),('编辑工具',self.edit_toolbar,'edit',''),('添加文字',lambda:self.set_mode('text'),'text',''),('添加图片',self.insert_image,'image',''),('区域高亮',self.highlight_options,'highlight',''),('注释',lambda:self.set_mode('comment'),'comment',''),('旋转页面',self.rotate_options,'rotate',''),('删除页面',self.delete,'delete',''),('查找文字',self.search,'search','Ctrl+F')]: command(edit,label,action,key,shortcut)
        edit.add_separator(); command(edit,'首选项',self.settings,'settings','Ctrl+K')
        view=menu('视图'); navigation=tk.Menu(view,tearoff=False); view.add_cascade(label=tr('页面导航'),menu=navigation)
        for label,action,key,shortcut in [('第一页',lambda:self.goto_index(0),'first','Ctrl+Home'),('上一页',lambda:self.navigate(-1),'previous',''),('下一页',lambda:self.navigate(1),'next',''),('最后一页',lambda:self.goto_index(len(self.doc)-1 if self.doc else 0),'last','Ctrl+End'),('跳转页面',self.go_to_page,'goto','Ctrl+G'),('返回上一位置',self.go_back,'previous','Alt+BackSpace')]: command(navigation,label,action,key,shortcut)
        display=tk.Menu(view,tearoff=False); view.add_cascade(label=tr('页面显示'),menu=display)
        self.build_display_options(display)
        self.build_toolbar_menu(view)
        command(view,'重置工具栏布局',self.reset_toolbar_layout,'tools')
        command(edit,'直线',lambda:self.shape_tool('line'),'line')
        command(edit,'方框',lambda:self.shape_tool('rectangle'),'rectangle')
        theme_menu=tk.Menu(view,tearoff=False);view.add_cascade(label=tr('主题'),menu=theme_menu);self.theme_choice=tk.StringVar(value=self.preferences.get('theme','orange'))
        for number,key in enumerate(THEME_CHOICES,1):
            palette=THEMES[key]
            shortcut='Ctrl+Shift+F'+str(number);self.shortcut_map[palette['name']]=shortcut;action=self.custom_theme if key=='custom' else lambda k=key:self.select_theme(k)
            self.bind_command(palette['name'],action,shortcut)
            theme_menu.add_radiobutton(label=tr(palette['name']),variable=self.theme_choice,value=key,accelerator=shortcut,command=lambda f=action:self.guard(f))
        self.night_var=tk.BooleanVar(master=self,value=self.preferences.get('night_pages',False))
        view.add_checkbutton(label=tr('夜间阅读（页面反色）'),variable=self.night_var,accelerator='Ctrl+Shift+N',command=lambda:self.guard(lambda:self.set_night(self.night_var.get())))
        self.bind('<Control-Shift-N>',lambda e:self.guard(self.toggle_night))
        for label,action,key,shortcut in [('放大',lambda:self.zoom(.15),'plus',''),('缩小',lambda:self.zoom(-.15),'minus',''),('实际大小',self.actual_size,'single','Ctrl+0'),('适应宽度',self.fit,'fit',''),('显示／隐藏页面导航',lambda:self.toggle_panel('left'),'sidebar',''),('显示／隐藏工具栏',lambda:self.toggle_panel('right'),'tools',''),('自定义快捷工具栏',self.settings,'settings',''),('主页',self.show_home,'home',''),('全屏',self.fullscreen,'fullscreen','F11')]: command(view,label,action,key,shortcut)
        sign=menu('签名'); command(sign,'填写表单',self.fill_form,'form'); command(sign,'填写和签名',self.signature,'signature');command(sign,'删除页面签名',self.placed_signatures,'delete');sign.add_separator();command(sign,'数字证书签名',self.certificate_signature,'signature');command(sign,'查看数字签名',self.digital_signatures,'properties')
        tools=menu('工具')
        for label,action,key in [('组织页面',self.page_tools_menu,'organize'),('合并文件',self.merge,'merge'),('提取页面',self.extract,'extract'),('分割 PDF',self.split_pdf,'split'),('加密 PDF',self.encrypt,'lock'),('去掉加密',self.decrypt,'unlock'),('去掉水印',self.remove_watermark,'watermark'),('选择文字',self.select_text,'text'),('扫描和 OCR',self.ocr,'ocr'),('检查文档链接',self.check_links,'link'),('云端书库',self.cloud_window,'cloud'),('阅读进度同步文件夹…',self.choose_progress_folder,'cloud')]: command(tools,label,action,key)
        window=menu('窗口');command(window,'下一个标签页',lambda:self.cycle_tabs(1),'next','Ctrl+Tab');command(window,'上一个标签页',lambda:self.cycle_tabs(-1),'previous','Ctrl+Shift+Tab'); command(window,'最小化',self.iconify,'minus'); command(window,'全屏',self.fullscreen,'fullscreen','F11')
        helpmenu=menu('帮助'); command(helpmenu,'功能介绍',self.show_welcome,'home'); command(helpmenu,'在线帮助',lambda:__import__('webbrowser').open(HELP_URL),'link'); command(helpmenu,'快捷键',self.shortcut_help,'keyboard'); command(helpmenu,'检查更新…',self.check_updates,'upload'); command(helpmenu,'关于',self.about,'info')

    def goto_index(self,index):
        self.require(); self.hide_home(); self.jump_to(max(0,min(len(self.doc)-1,index)))

    def go_to_page(self,from_entry=False):
        self.require()
        value=self.page_entry.get().strip() if from_entry else ''
        if not value: value=simpledialog.askinteger(tr('跳转页面'),tr('页码'),minvalue=1,maxvalue=len(self.doc),initialvalue=self.page+1,parent=self)
        if value is None: return
        try: index=int(value)-1
        except (TypeError,ValueError): raise ValueError(tr('页码超出范围'))
        if not 0<=index<len(self.doc): raise ValueError(tr('页码超出范围'))
        self.goto_index(index)

    def fullscreen(self): self.attributes('-fullscreen',not self.attributes('-fullscreen'))

    def panel_rail(self,body,side):
        from ui import Tooltip
        rail=tk.Frame(body,bg='#f4f5f7',width=14)
        rail.pack(side=side,fill='y');rail.pack_propagate(False)
        button=tk.Button(rail,text='',bg='#f4f5f7',fg='#677589',activebackground='#667180',activeforeground='white',borderwidth=0,font=('Segoe UI',10),command=lambda:self.guard(lambda:self.toggle_panel(side)),takefocus=True)
        button.place(relx=.5,rely=.5,anchor='center',width=14,height=40)
        Tooltip(button,tr('显示／隐藏页面导航' if side=='left' else '显示／隐藏工具栏'))
        setattr(self,side+'_collapse_button',button)
        return rail

    def update_panel_arrows(self):
        self.left_collapse_button.configure(text='◀' if self.left_panel.winfo_manager() else '▶')
        self.right_collapse_button.configure(text='▶' if self.right_panel.winfo_manager() else '◀')

    def toggle_panel(self,side):
        panel=self.left_panel if side=='left' else self.right_panel
        if panel.winfo_manager(): panel.pack_forget(); collapsed=True
        else:
            panel.pack(side=side,fill='y',before=self.left_rail if side=='left' else self.right_rail); collapsed=False
        self.preferences[side+'_collapsed']=collapsed; self.update_panel_arrows(); self.save_preferences()
        if self.doc and not getattr(self,'home_frame',None): self.after(100,lambda:self.guard(self.refresh))

    def hide_home(self):
        frame=getattr(self,'home_frame',None)
        if frame and frame.winfo_exists(): frame.destroy()
        self.home_frame=None
        if getattr(self,'_home_panels_hidden',False) and self.doc and not getattr(self,'fullscreen_active',False):
            if not self.preferences.get('left_collapsed'):self.left_panel.pack(side='left',fill='y',before=self.center)
            self.left_rail.pack(side='left',fill='y',before=self.center)
            if not self.preferences.get('right_collapsed'):self.right_panel.pack(side='right',fill='y',before=self.center)
            self.right_rail.pack(side='right',fill='y',before=self.center)
            self._home_panels_hidden=False

    def recent_items(self):
        latest={}
        for record in self.library.books.values():
            if not isinstance(record,dict) or not record.get('path'):continue
            identity=self.recent_identity(record['path']);previous=latest.get(identity)
            if previous is None or record.get('updated',0)>=previous.get('updated',0):latest[identity]=record
        return sorted(latest.values(),key=lambda b:b.get('updated',0),reverse=True)
    def recent_identity(self,path):
        from library import Library
        return Library._path_key(path)
    def remove_recent_record(self,path):
        identity=self.recent_identity(path)
        paths=[record['path'] for record in self.library.books.values() if self.recent_identity(record['path'])==identity]
        for value in paths:self.library.remove_recent(value)

    def show_home(self):
        self.hide_toolbar(); self.hide_home()
        if self.doc: self.remember()
        else:
            for widget in (self.left_panel,self.left_rail,self.right_panel,self.right_rail):widget.pack_forget()
            self._home_panels_hidden=True
        from PIL import Image, ImageDraw, ImageTk
        import datetime
        import sys
        p=self.palette()
        def blend(first,second,amount):
            a=[int(first[i:i+2],16) for i in (1,3,5)]
            b=[int(second[i:i+2],16) for i in (1,3,5)]
            return '#'+''.join(f'{round(x+(y-x)*amount):02x}' for x,y in zip(a,b))
        border=blend(p['surface'],p['text'],.10)
        quiet=blend(p['surface'],p['bg'],.60)
        frame=tk.Frame(self.center,bg=p['bg']); self.home_frame=frame
        frame.place(relx=0,rely=0,relwidth=1,relheight=1)
        frame._home_images=[]
        title=tk.Frame(frame,bg=p['bg']); title.pack(fill='x',padx=24,pady=(22,18))
        brand=tk.Frame(title,bg=p['bg']);brand.pack(side='left')
        assets=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'assets'/'brand.png'
        if assets.exists():
            with Image.open(assets) as source:
                image=ImageTk.PhotoImage(source.convert('RGBA').resize((46,46),Image.Resampling.LANCZOS),master=self)
            frame._home_images.append(image)
            tk.Label(brand,image=image,bg=p['bg']).pack(side='left',padx=(0,13))
        words=tk.Frame(brand,bg=p['bg']);words.pack(side='left')
        tk.Label(words,text='Navo PDF Reader & Editor',font=('Segoe UI',10),bg=p['bg'],fg=p['muted']).pack(anchor='w')
        tk.Label(words,text=tr('主页'),font=('Segoe UI',25,'bold'),bg=p['bg'],fg=p['text']).pack(anchor='w')
        actions=tk.Frame(title,bg=p['bg']);actions.pack(side='right',anchor='center')
        if self.doc:ttk.Button(actions,text=tr('返回文档'),command=self.hide_home).pack(side='left',padx=(0,8))
        ttk.Button(actions,text=tr('打开 PDF'),style='Accent.TButton',command=lambda:self.guard(self.open)).pack(side='left')
        tk.Label(frame,text=tr('你的 PDF，井然有序。'),font=('Segoe UI',11),bg=p['bg'],fg=p['muted']).pack(anchor='w',padx=26,pady=(0,15))

        from home_ui import build_home_library
        build_home_library(self,frame,p)
        tk.Label(frame,text=tr('双击文件继续阅读；文件和进度保存在本机。'),font=('Segoe UI',9),bg=p['bg'],fg=p['muted']).pack(anchor='w',padx=26,pady=(9,17))
        self.theme_dialog(frame)

    def reopen(self):
        items=self.recent_items()
        if items: self.open(items[0]['path'])
        else: self.show_home()

    def close_document(self):
        if not self.discard(): return
        self.remember(); self.hide_toolbar(); self.doc=None;self.mode=None
        self.images.clear();self.positions.clear();self.canvas.delete('all');self.pages.delete(0,'end')
        self.update_title();self.page_label.set(tr('未打开文件'));self.page_entry.set('');self.show_home()

    def context_menu(self,event):
        if not self.doc: return
        menu=tk.Menu(self,tearoff=False)
        for label,key,action in [('上一页','previous',lambda:self.navigate(-1)),('下一页','next',lambda:self.navigate(1)),('添加文字','text',lambda:self.set_mode('text')),('区域高亮','highlight',self.highlight_options),('注释','comment',lambda:self.set_mode('comment')),('填写和签名','signature',self.signature),('编辑工具','edit',lambda:self.edit_toolbar(event)),('文档属性','properties',self.properties)]:
            menu.add_command(label=tr(label),image=self.menu_pictures[key],compound='left',accelerator=self.shortcut_map.get(label,''),command=lambda f=action:self.guard(f))
        try: menu.tk_popup(event.x_root,event.y_root)
        finally: menu.grab_release()

    def insert_image(self):
        from tkinter import filedialog
        from PIL import Image
        self.require();path=filedialog.askopenfilename(filetypes=[('Image','*.png *.jpg *.jpeg')],parent=self)
        if path:
            with Image.open(path) as image: self.signature_image=image.convert('RGBA').copy()
            self.mode='image';self.status.set(tr('点击页面放置图片'))

    def restore_last_document(self):
        items=self.recent_items()
        if items and Path(items[0]['path']).is_file():self.guard(lambda:self.open(items[0]['path']))
        else:self.show_home()

    def shortcut_help(self):
        window=tk.Toplevel(self);window.title(tr('快捷键'));window.geometry('640x650')
        table=ttk.Treeview(window,columns=('action','key'),show='headings');table.heading('action',text=tr('命令'));table.heading('key',text=tr('快捷键'))
        for label,key in self.shortcut_map.items():table.insert('','end',values=(tr(label),key))
        scroll=ttk.Scrollbar(window,command=table.yview);table.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');table.pack(fill='both',expand=True,padx=15,pady=15);self.theme_dialog(window)

    def settings(self,toolbar_tab=False):
        dialog=tk.Toplevel(self);dialog.title(tr('首选项'));dialog.geometry('680x670');dialog.transient(self)
        tabs=ttk.Notebook(dialog);tabs.pack(fill='both',expand=True,padx=15,pady=15)
        general=ttk.Frame(tabs,padding=20); tabs.add(general,text=tr('常规'))
        ttk.Label(general,text=tr('界面语言')).pack(anchor='w')
        lang=tk.StringVar(value=next((name for name,code in i18n.LANGUAGES.items() if code==i18n.language),'English'))
        ttk.Combobox(general,textvariable=lang,values=list(i18n.LANGUAGES),state='readonly').pack(fill='x',pady=8)
        ttk.Label(general,text=tr('新文件默认页面显示')).pack(anchor='w',pady=(16,0))
        stored=self.preferences.get('layout','连续滚动');columns=tk.StringVar(value=tr('双页' if stored in ('双页','双页连续') else '单页'));scrolling=tk.StringVar(value=tr('连续滚动' if stored in ('连续滚动','双页连续') else '分页'))
        ttk.Combobox(general,textvariable=columns,values=[tr('单页'),tr('双页')],state='readonly').pack(fill='x',pady=5)
        ttk.Combobox(general,textvariable=scrolling,values=[tr('分页'),tr('连续滚动')],state='readonly').pack(fill='x',pady=5)
        ttk.Label(general,text=tr('界面模板')).pack(anchor='w',pady=(12,0))
        theme=tk.StringVar(value=tr(THEMES.get(self.preferences.get('theme','orange'),THEMES['orange'])['name']))
        ttk.Combobox(general,textvariable=theme,values=[tr(THEMES[key]['name']) for key in THEME_CHOICES],state='readonly').pack(fill='x',pady=8)
        reopen=tk.BooleanVar(value=self.preferences.get('reopen_last',False));restore=tk.BooleanVar(value=self.preferences.get('restore_position',True))
        ttk.Checkbutton(general,text=tr('启动时恢复上次打开的所有文件'),variable=reopen).pack(anchor='w',pady=5)
        ttk.Checkbutton(general,text=tr('恢复上次阅读位置'),variable=restore).pack(anchor='w',pady=5)
        left=tk.BooleanVar(value=self.preferences.get('left_collapsed',False));right=tk.BooleanVar(value=self.preferences.get('right_collapsed',False))
        ttk.Checkbutton(general,text=tr('默认收起页面导航'),variable=left).pack(anchor='w',pady=8)
        ttk.Checkbutton(general,text=tr('默认收起工具栏'),variable=right).pack(anchor='w',pady=8)
        auto=tk.BooleanVar(value=self.preferences.get('auto_ocr',True));ttk.Checkbutton(general,text=tr('自动识别当前图片页文字'),variable=auto).pack(anchor='w',pady=5)
        ocrlang=tk.StringVar(value=self.preferences.get('ocr_language','en-US'));ttk.Combobox(general,textvariable=ocrlang,values=('en-US','zh-Hans-CN','ja-JP'),state='readonly').pack(fill='x',pady=5)
        updates=tk.BooleanVar(master=self,value=self.preferences.get('check_updates',True));ttk.Checkbutton(general,text=tr('自动检查更新（GitHub）'),variable=updates).pack(anchor='w',pady=5)
        toolbar=ttk.Frame(tabs,padding=20);tabs.add(toolbar,text=tr('快捷工具栏'));visible={}
        auto_toolbar=tk.BooleanVar(master=self,value=self.preferences.get('toolbar_auto_hide',False))
        idle_seconds=tk.StringVar(master=self,value=str(self.preferences.get('toolbar_auto_hide_seconds',3)))
        ttk.Checkbutton(toolbar,text=tr('自动隐藏顶部工具栏'),variable=auto_toolbar).pack(anchor='w',pady=(0,8))
        idle_row=ttk.Frame(toolbar);idle_row.pack(fill='x')
        ttk.Label(idle_row,text=tr('无操作后隐藏')).pack(side='left')
        idle_entry=ttk.Spinbox(idle_row,from_=1,to=3600,increment=1,textvariable=idle_seconds,width=6);idle_entry.pack(side='left',padx=8)
        ttk.Label(idle_row,text=tr('秒（默认 3 秒）')).pack(side='left')
        ttk.Label(toolbar,text=tr('点击左上角展开工具栏；浮动工具栏保持可见。'),wraplength=560).pack(anchor='w',pady=(8,6))
        def idle_enabled(*args):idle_entry.configure(state='normal' if auto_toolbar.get() else 'disabled')
        auto_toolbar.trace_add('write',idle_enabled);idle_enabled()
        if toolbar_tab:tabs.select(toolbar)
        ttk.Label(toolbar,text=tr('选择顶部快捷工具栏显示的功能')).pack(anchor='w',pady=10)
        for label,button in self.toolbar_items:
            var=tk.BooleanVar(value=label not in self.preferences.get('hidden_tools',[]));visible[label]=var
            ttk.Checkbutton(toolbar,text=tr(label),variable=var).pack(anchor='w',pady=5)
        advanced=ttk.Frame(tabs,padding=20);tabs.add(advanced,text=tr('高级'))
        ttk.Label(advanced,text=tr('阅读进度每 5 秒及关闭文档时保存。'),wraplength=540).pack(anchor='w',pady=10)
        ttk.Label(advanced,text=tr('数据目录')+'\n'+str(DATA_DIR),wraplength=540).pack(anchor='w',pady=10)
        ttk.Label(advanced,text=tr('本地密码不保存；云盘仅在主动操作时连接。'),wraplength=540).pack(anchor='w',pady=10)
        ttk.Separator(advanced).pack(fill='x',pady=8)
        ttk.Label(advanced,text=tr('阅读进度同步文件夹'),font=('Segoe UI',10,'bold')).pack(anchor='w')
        ttk.Label(advanced,text=tr('在每台设备上选择同一个 OneDrive／Dropbox／iCloud 等同步文件夹，即可免登录同步阅读页码。只写入很小的进度文件，不上传 PDF。'),wraplength=540).pack(anchor='w',pady=6)
        progress_folder=tk.StringVar(master=self,value=self.preferences.get('progress_folder',''))
        folder_row=ttk.Frame(advanced);folder_row.pack(fill='x')
        ttk.Entry(folder_row,textvariable=progress_folder,state='readonly').pack(side='left',fill='x',expand=True)
        def pick_folder():
            from tkinter import filedialog
            chosen=filedialog.askdirectory(title=tr('选择阅读进度同步文件夹'),initialdir=progress_folder.get() or os.environ.get('OneDrive') or str(Path.home()),parent=dialog)
            if chosen:progress_folder.set(chosen)
        ttk.Button(folder_row,text=tr('选择…'),command=pick_folder).pack(side='left',padx=6)
        ttk.Button(folder_row,text=tr('停用'),command=lambda:progress_folder.set('')).pack(side='left')
        def apply():
            delay=self.toolbar_idle_seconds(idle_seconds.get())
            chosen=i18n.LANGUAGES[lang.get()]
            self.preferences.update(toolbar_auto_hide=auto_toolbar.get(),toolbar_auto_hide_seconds=delay)
            self.preferences.update(check_updates=updates.get(),auto_ocr=auto.get(),ocr_language=ocrlang.get(),theme=next(k for k,v in THEMES.items() if tr(v['name'])==theme.get()),reopen_last=reopen.get(),restore_position=restore.get(),layout=(('双页连续' if scrolling.get()==tr('连续滚动') else '双页') if columns.get()==tr('双页') else ('连续滚动' if scrolling.get()==tr('连续滚动') else '单页')),left_collapsed=left.get(),right_collapsed=right.get(),hidden_tools=[name for name,var in visible.items() if not var.get()])
            if progress_folder.get()!=self.preferences.get('progress_folder',''):self.set_progress_folder(progress_folder.get())
            self.save_preferences();dialog.destroy();self.switch_language(chosen)
        ttk.Button(dialog,text=tr('保存设置'),style='Accent.TButton',command=lambda:self.guard(apply)).pack(pady=(0,15));self.theme_dialog(dialog)

    def properties(self):
        self.require();doc=self.doc;writer=doc.writer;source=doc.source_reader
        dialog=tk.Toplevel(self);dialog.title(tr('文档属性'));dialog.geometry('780x570');dialog.transient(self);dialog.grab_set()
        tabs=ttk.Notebook(dialog);tabs.pack(fill='both',expand=True,padx=15,pady=15)
        def text_tab(label,value):
            frame=ttk.Frame(tabs);tabs.add(frame,text=tr(label));box=tk.Text(frame,wrap='word',font=('Segoe UI',10),padx=15,pady=15)
            scroll=ttk.Scrollbar(frame,command=box.yview);box.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');box.pack(fill='both',expand=True);box.insert('1.0',value);box.configure(state='disabled');return frame
        metadata=dict(writer.metadata or {});sizes=doc.page_sizes()
        description=ttk.Frame(tabs,padding=18);tabs.add(description,text=tr('描述'));fields={}
        for row,(label,key) in enumerate([('标题','/Title'),('作者','/Author'),('主题','/Subject'),('关键词','/Keywords')]):
            ttk.Label(description,text=tr(label)).grid(row=row,column=0,sticky='w',padx=5,pady=7);var=tk.StringVar(value=str(metadata.get(key,'')));fields[key]=var;ttk.Entry(description,textvariable=var,width=65).grid(row=row,column=1,sticky='ew',pady=7)
        description.columnconfigure(1,weight=1)
        details=f'{tr("文件名")}: {doc.path.name}\n{tr("位置")}: {doc.path}\n{tr("文件大小")}: {doc.path.stat().st_size:,} bytes\n{tr("页数")}: {len(doc)}\n{tr("页面尺寸")}: {sizes[self.page][0]:.2f} × {sizes[self.page][1]:.2f} pt\nPDF: {source.pdf_header}\n'
        for key in ('/Creator','/Producer','/CreationDate','/ModDate'):details+=key+': '+str(metadata.get(key,'—'))+'\n'
        ttk.Label(description,text=details,wraplength=660,justify='left').grid(row=4,column=0,columnspan=2,sticky='w',pady=12)
        security=ttk.Frame(tabs);tabs.add(security,text=tr('安全性'))
        security_table=ttk.Treeview(security,columns=('option','state'),show='headings');security_table.heading('option',text=tr('安全选项'));security_table.heading('state',text=tr('状态'));security_table.column('option',width=370);security_table.column('state',width=250)
        scrollbar=ttk.Scrollbar(security,command=security_table.yview);security_table.configure(yscrollcommand=scrollbar.set);scrollbar.pack(side='right',fill='y');security_table.pack(fill='both',expand=True)
        encryption=source.trailer.get('/Encrypt');values={}
        if encryption:
            obj=encryption.get_object();permissions=int(obj.get('/P',0)) & 0xffffffff
            cf=obj.get('/CF');cf=cf.get_object() if cf else {};standard=cf.get('/StdCF');standard=standard.get_object() if standard else {}
            cipher=str(standard.get('/CFM',''));algorithm={'/AESV3':'AES-256','/AESV2':'AES-128','/V2':'RC4'}.get(cipher,'AES-256' if obj.get('/V')==5 else 'RC4')
            values.update({'加密方式':algorithm,'密钥长度':str(obj.get('/Length',40))+' bits','打开文件需要密码':tr('是' if getattr(source,'_simplepdf_requires_password',True) else '否'),'权限密码访问':tr('是' if getattr(source,'_simplepdf_owner',False) else '否')})
            for label,bit in [('允许打印',3),('允许高质量打印',12),('允许修改',4),('允许复制',5),('允许注释',6),('允许填写表单',9),('辅助功能访问',10),('允许页面组装',11)]:values[label]=tr('是' if permissions & (1<<(bit-1)) else '否')
        for label in ('加密方式','密钥长度','打开文件需要密码','权限密码访问','允许打印','允许高质量打印','允许修改','允许复制','允许注释','允许填写表单','辅助功能访问','允许页面组装'):security_table.insert('','end',values=(tr(label),values.get(label,'')))
        fonts=ttk.Frame(tabs);tabs.add(fonts,text=tr('字体'));table=ttk.Treeview(fonts,columns=('font','type','encoding','embedded'),show='headings')
        for col,label,width in [('font','字体名称',230),('type','类型',110),('encoding','编码',180),('embedded','嵌入',75)]:table.heading(col,text=tr(label));table.column(col,width=width)
        scrollbar=ttk.Scrollbar(fonts,command=table.yview);table.configure(yscrollcommand=scrollbar.set);scrollbar.pack(side='right',fill='y');table.pack(fill='both',expand=True)
        for values in font_details(writer):table.insert('','end',values=values)
        custom=ttk.Frame(tabs,padding=15);tabs.add(custom,text=tr('自定义'))
        property_table=ttk.Treeview(custom,columns=('name','value'),show='headings',height=10);property_table.heading('name',text=tr('名称'));property_table.heading('value',text=tr('值'));property_table.column('name',width=200);property_table.column('value',width=440);property_table.pack(fill='both',expand=True)
        for key,value in metadata.items():
            if key not in fields:property_table.insert('','end',values=(key.lstrip('/'),str(value)))
        inputs=ttk.Frame(custom);inputs.pack(fill='x',pady=10);property_name=tk.StringVar();property_value=tk.StringVar()
        ttk.Label(inputs,text=tr('名称')).grid(row=0,column=0,padx=5);ttk.Entry(inputs,textvariable=property_name,width=22).grid(row=0,column=1,padx=5);ttk.Label(inputs,text=tr('值')).grid(row=0,column=2,padx=5);ttk.Entry(inputs,textvariable=property_value,width=36).grid(row=0,column=3,padx=5,sticky='ew');inputs.columnconfigure(3,weight=1)
        def select_property(event=None):
            selected=property_table.selection()
            if selected:name,value=property_table.item(selected[0],'values');property_name.set(name);property_value.set(value)
        property_table.bind('<<TreeviewSelect>>',select_property)
        def set_property():
            name=property_name.get().strip().lstrip('/')
            if not name:raise ValueError(tr('请输入属性名称'))
            if '/'+name in fields:raise ValueError(tr('此属性请在描述页编辑'))
            existing=next((item for item in property_table.get_children() if property_table.item(item,'values')[0]==name),None)
            if existing:property_table.item(existing,values=(name,property_value.get()))
            else:property_table.insert('','end',values=(name,property_value.get()))
        def remove_property():
            for item in property_table.selection():property_table.delete(item)
            property_name.set('');property_value.set('')
        actions=ttk.Frame(custom);actions.pack(fill='x')
        ttk.Button(actions,text=tr('添加／更新'),command=lambda:self.guard(set_property)).pack(side='left',padx=5);ttk.Button(actions,text=tr('删除'),command=remove_property).pack(side='left',padx=5)
        root=writer._root_object
        advanced=tr('页面布局')+': '+str(root.get('/PageLayout','—'))+'\n'+tr('页面模式')+': '+str(root.get('/PageMode','—'))+'\n'+tr('标签结构')+': '+tr('是' if root.get('/StructTreeRoot') else '否')+'\n'+tr('表单')+': '+tr('是' if root.get('/AcroForm') else '否')+'\n'+tr('查看器首选项')+': '+str(root.get('/ViewerPreferences','—'))+'\n'+tr('当前页面旋转')+': '+str(writer.pages[self.page].rotation)+'°\n'+tr('修改未保存')+': '+tr('是' if doc.dirty else '否')
        text_tab('高级',advanced)
        def apply():
            doc.ensure_allowed('modify')
            values={'/'+property_table.item(item,'values')[0]:property_table.item(item,'values')[1] for item in property_table.get_children()}
            values.update({k:v.get() for k,v in fields.items()});doc.checkpoint();writer.metadata=None;writer.add_metadata(values);self.refresh();dialog.destroy()
        ttk.Button(dialog,text=tr('应用元数据修改'),style='Accent.TButton',command=lambda:self.guard(apply)).pack(pady=(0,12));self.theme_dialog(dialog)
