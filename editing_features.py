"""Visual signature controls, rotate choices, highlight palette and security options."""
import tkinter as tk
from tkinter import ttk,simpledialog,filedialog,messagebox
from PIL import Image,ImageDraw,ImageTk
from i18n import tr
from signatures import SignatureStore

COLORS=[('黄色','#ffdf32'),('绿色','#76df92'),('蓝色','#74baff'),('粉色','#ff91bc'),('橙色','#ffad57'),('紫色','#bfa0ff')]
SHORTCUTS={
'去掉加密':'Ctrl+Alt+U','去掉水印':'Ctrl+Alt+Shift+W','选择文字':'Ctrl+Alt+S',
'打开 PDF':'Ctrl+O','重新打开上次文件':'Ctrl+Shift+O','创建 PDF':'Ctrl+Alt+N','合并文件':'Ctrl+Alt+M','保存副本':'Ctrl+S','导出 PDF':'Ctrl+Shift+E','关闭文件':'Ctrl+W','文档属性':'Ctrl+D','打印':'Ctrl+P','最近阅读':'Ctrl+R','退出':'Ctrl+Q','撤销':'Ctrl+Z','编辑工具':'Ctrl+Alt+E','添加文字':'Ctrl+Alt+T','添加图片':'Ctrl+Alt+I','区域高亮':'Ctrl+Alt+H','注释':'Ctrl+Alt+C','旋转页面':'Ctrl+Alt+Shift+O','顺时针 90°':'Ctrl+Alt+R','逆时针 90°':'Ctrl+Alt+Shift+R','旋转 180°':'Ctrl+Alt+Shift+2','删除页面':'Ctrl+Alt+D','查找文字':'Ctrl+F','首选项':'Ctrl+K','第一页':'Ctrl+Home','上一页':'Alt+Left','下一页':'Alt+Right','最后一页':'Ctrl+End','跳转页面':'Ctrl+G','单页':'Ctrl+Alt+1','双页':'Ctrl+Alt+2','连续滚动':'Ctrl+Alt+3','双页连续':'Ctrl+Alt+4','放大':'Ctrl+=','缩小':'Ctrl+-','适应宽度':'Ctrl+Alt+W','显示／隐藏页面导航':'F6','显示／隐藏工具栏':'Shift+F6','自定义快捷工具栏':'Ctrl+Alt+K','主页':'Ctrl+Alt+Home','全屏':'F11','填写表单':'Ctrl+Alt+F','填写和签名':'Ctrl+Alt+S','删除页面签名':'Ctrl+Alt+Delete','组织页面':'Ctrl+Alt+P','提取页面':'Ctrl+Shift+X','分割 PDF':'Ctrl+Alt+X','加密 PDF':'Ctrl+Alt+L','解密另存':'Ctrl+Shift+L','扫描和 OCR':'Ctrl+Alt+J','云端书库':'Ctrl+Alt+G','关联 PDF':'Ctrl+Alt+A','最小化':'Ctrl+M','快捷键':'F1','关于':'Shift+F1'}

class EditingFeatures:
    def bind_command(self,label,action,shortcut=None):
        shortcut=shortcut or self.shortcut_map.get(label,'')
        if not shortcut:return ''
        parts=shortcut.split('+');key=parts[-1];modifiers=parts[:-1]
        replacements={'Ctrl':'Control','=':'equal','-':'minus'}
        key=replacements.get(key,key)
        if len(key)==1 and key.isalpha():key=key.upper() if 'Shift' in modifiers else key.lower()
        event='<'+ '-'.join([replacements.get(v,v) for v in modifiers]+[key])+'>'
        def invoke(e):self.guard(action);return 'break'
        self.bind(event,invoke)
        return shortcut
    def choose_layout(self,label):self.view.set(label);self.change_view()
    def rotate_page(self,angle):self.require();self.doc.rotate(self.page,angle);self.refresh()
    def rotate_options(self):
        self.require();window=tk.Toplevel(self);window.title(tr('旋转页面'));window.transient(self)
        for label,angle in [('顺时针 90°',90),('逆时针 90°',-90),('旋转 180°',180)]:
            def rotate(a=angle):self.rotate_page(a);window.destroy()
            ttk.Button(window,text=tr(label)+'    '+SHORTCUTS[label],command=lambda f=rotate:self.guard(f)).pack(fill='x',padx=22,pady=8)
        self.theme_dialog(window)
    def highlight_options(self):
        self.require();window=tk.Toplevel(self);window.title(tr('高亮颜色'));window.transient(self)
        for label,color in COLORS:
            def select(c=color):self.preferences['highlight_color']=c;self.save_preferences();self.set_mode('text_highlight');window.destroy()
            swatch=Image.new('RGBA',(24,24));ImageDraw.Draw(swatch).rounded_rectangle((1,1,22,22),radius=6,fill=color)
            image=ImageTk.PhotoImage(swatch,master=window);button=ttk.Button(window,text=tr(label),image=image,compound='left',command=lambda f=select:self.guard(f));button.swatch=image;button.pack(fill='x',padx=20,pady=4)
        ttk.Label(window,text=tr('选择颜色后，点击区域的两个角')).pack(padx=20,pady=12)
    def signature(self):
        self.require();window=tk.Toplevel(self);window.title(tr('填写和签名'));window.transient(self);window.resizable(False,False)
        store=SignatureStore();drawing=Image.new('RGBA',(1120,360));pen=ImageDraw.Draw(drawing);last=[None]
        body=ttk.Frame(window,padding=20);body.pack(fill='both',expand=True)
        ttk.Label(body,text=tr('手写签名'),font=('Segoe UI',10,'bold')).pack(anchor='w')
        ttk.Label(body,text=tr('在下方用鼠标或触控笔签名，然后点击“使用签名”并在页面上点击放置。'),wraplength=560).pack(anchor='w',pady=(2,8))
        pad=tk.Canvas(body,width=560,height=180,bg='white',cursor='pencil',highlightthickness=1,highlightbackground='#c9ced6');pad.pack()
        def guide():pad.create_line(30,140,530,140,fill='#d5d9e0',dash=(4,4),tags='guide');pad.create_text(34,128,text='✕',fill='#b3b9c3',anchor='w',tags='guide')
        guide()
        def start(e):last[0]=(e.x,e.y)
        def draw(e):
            if last[0]:
                x,y=last[0];pad.create_line(x,y,e.x,e.y,fill='#172844',width=3,capstyle='round',smooth=True);pen.line((x*2,y*2,e.x*2,e.y*2),fill='#172844',width=6)
            last[0]=(e.x,e.y)
        pad.bind('<Button-1>',start);pad.bind('<B1-Motion>',draw);pad.bind('<ButtonRelease-1>',lambda e:last.__setitem__(0,None))
        def clear():pad.delete('all');guide();drawing.paste((0,0,0,0),(0,0,1120,360));last[0]=None
        def use(image):
            box=image.getbbox()
            if not box:raise ValueError(tr('请先绘制签名'))
            self.signature_image=image.crop(box).copy();self.mode='signature';self.status.set(tr('点击页面放置签名'));window.destroy()
        def imported():
            path=filedialog.askopenfilename(filetypes=[('Signature image','*.png *.jpg *.jpeg')],parent=window)
            if path:
                with Image.open(path) as image:use(image.convert('RGBA'))
        def refresh():
            box.delete(0,'end')
            for item in store.items:box.insert('end',item['name'])
        def save():
            if not drawing.getbbox():raise ValueError(tr('请先绘制签名'))
            name=simpledialog.askstring(tr('保存签名'),tr('签名名称'),parent=window)
            if name:store.save(name,drawing);refresh()
        def selected():
            choice=box.curselection()
            if not choice:raise ValueError(tr('请先选择签名'))
            return store.items[choice[0]]['id']
        def remove():store.remove(selected());refresh()
        def row(parent,entries):
            for label,action,accent,side in entries:ttk.Button(parent,text=tr(label),style='Accent.TButton' if accent else 'TButton',command=lambda f=action:self.guard(f)).pack(side=side,padx=(0,8) if side=='left' else (8,0))
        drawn=ttk.Frame(body);drawn.pack(fill='x',pady=(10,0))
        row(drawn,[('清除',clear,False,'left'),('保存签名',save,False,'left'),('图片签名',imported,False,'left'),('使用签名',lambda:use(drawing),True,'right')])
        ttk.Separator(body).pack(fill='x',pady=16)
        ttk.Label(body,text=tr('已保存的签名'),font=('Segoe UI',10,'bold')).pack(anchor='w')
        box=tk.Listbox(body,height=4,exportselection=False,borderwidth=0,highlightthickness=1,highlightbackground='#c9ced6',font=('Segoe UI',10),activestyle='none');box.pack(fill='x',pady=(6,0))
        refresh();box.bind('<Double-1>',lambda e:self.guard(lambda:use(store.load(selected()))))
        saved=ttk.Frame(body);saved.pack(fill='x',pady=(10,0))
        row(saved,[('删除已保存签名',remove,False,'left'),('使用已保存签名',lambda:use(store.load(selected())),False,'right')])
        ttk.Separator(body).pack(fill='x',pady=16)
        other=ttk.Frame(body);other.pack(fill='x')
        row(other,[('填写表单',self.fill_form,False,'left'),('删除页面签名',lambda:self.placed_signatures(window),False,'left')])
        ttk.Label(body,text=tr('签名保存在本机；页面签名可单独删除。'),foreground=self.palette()['muted']).pack(anchor='w',pady=(12,0))
        self.theme_dialog(window);return window
    def placed_signatures(self,parent=None):
        self.require();window=tk.Toplevel(parent or self);window.title(tr('删除页面签名'));window.transient(self)
        items=self.doc.signatures(self.page);box=tk.Listbox(window,width=65,height=8);box.pack(padx=15,pady=15,fill='both',expand=True)
        for i,item in enumerate(items):box.insert('end',tr('签名 {0}').format(i+1)+'    '+', '.join(f'{v:.0f}' for v in item['rect']))
        if not items:ttk.Label(window,text=tr('当前页没有可删除的签名；旧版叠加签名需用撤销或原文件恢复。'),wraplength=480).pack(padx=15,pady=10)
        def remove():
            if not box.curselection():return
            self.doc.delete_signature(self.page,items[box.curselection()[0]]['id']);self.refresh();window.destroy()
        ttk.Button(window,text=tr('删除选中签名'),command=lambda:self.guard(remove)).pack(pady=10)
        ttk.Button(window,text=tr('点击页面签名删除'),command=lambda:(self.set_signature_delete_mode(),window.destroy())).pack(pady=10)
        self.theme_dialog(window)
    def set_signature_delete_mode(self):self.require();self.mode='delete_signature';self.status.set(tr('点击要删除的签名'))
    def encrypt(self):
        self.require();self.doc.ensure_allowed('security');window=tk.Toplevel(self);window.title(tr('PDF 安全设置'));window.transient(self);window.geometry('570x690')
        body=ttk.Frame(window,padding=20);body.pack(fill='both',expand=True)
        opened=tk.BooleanVar(value=True);user=tk.StringVar();confirm=tk.StringVar();owner=tk.StringVar();owner_confirm=tk.StringVar()
        ttk.Checkbutton(body,text=tr('打开文件需要密码'),variable=opened).pack(anchor='w',pady=5)
        for label,var in [('打开密码',user),('确认打开密码',confirm),('权限密码',owner),('确认权限密码',owner_confirm)]:
            ttk.Label(body,text=tr(label)).pack(anchor='w',pady=(5,2));ttk.Entry(body,textvariable=var,show='*').pack(fill='x')
        ttk.Label(body,text='AES-256').pack(anchor='w',pady=12)
        print_mode=tk.StringVar(value=tr('高质量打印'));modes=['禁止打印','低分辨率打印','高质量打印']
        ttk.Label(body,text=tr('打印权限')).pack(anchor='w');ttk.Combobox(body,textvariable=print_mode,values=[tr(v) for v in modes],state='readonly').pack(fill='x',pady=5)
        choices={}
        for label,bit in [('允许修改',4),('允许复制',5),('允许注释',6),('允许填写表单',9),('辅助功能访问',10),('允许页面组装',11)]:
            var=tk.BooleanVar(value=True);choices[bit]=var;ttk.Checkbutton(body,text=tr(label),variable=var).pack(anchor='w',pady=3)
        def export():
            up=user.get() if opened.get() else '';op=owner.get();mode=modes[[tr(v) for v in modes].index(print_mode.get())]
            if opened.get() and (not up or up!=confirm.get()):raise ValueError(tr('打开密码为空或两次不一致'))
            if op!=owner_confirm.get():raise ValueError(tr('两次密码不一致'))
            restricted=mode!='高质量打印' or not all(v.get() for v in choices.values())
            if (restricted or not opened.get()) and (not op or (up and op==up)):raise ValueError(tr('限制权限时，请设置与打开密码不同的权限密码'))
            mask=0xfffff0c0
            if mode!='禁止打印':mask|=1<<2
            if mode=='高质量打印':mask|=1<<11
            for bit,var in choices.items():
                if var.get():mask|=1<<(bit-1)
            path=self.destination()
            if path:self.doc.save(path,password=up,owner_password=op or None,permissions=mask);window.destroy();self.status.set(tr('已导出 AES-256 加密 PDF'))
        ttk.Button(body,text=tr('加密另存为'),style='Accent.TButton',command=lambda:self.guard(export)).pack(fill='x',pady=15)
        self.theme_dialog(window)
