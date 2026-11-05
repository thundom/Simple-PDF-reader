"""A local Home library with quick stars and bounded first-page previews."""
import datetime
import math
from pathlib import Path
import tkinter as tk
from tkinter import ttk, font as tkfont, messagebox
from PIL import Image, ImageDraw, ImageTk
from i18n import tr
from ui import Tooltip
from home_thumbnails import HomeThumbnails


def blend(first,second,amount):
    a=[int(first[i:i+2],16) for i in (1,3,5)];b=[int(second[i:i+2],16) for i in (1,3,5)]
    return '#'+''.join(f'{round(x+(y-x)*amount):02x}' for x,y in zip(a,b))


def star_image(master,color,filled):
    image=Image.new('RGBA',(72,72));draw=ImageDraw.Draw(image)
    points=[(36+math.sin(n*math.pi/5)*(27 if n%2==0 else 12),36-math.cos(n*math.pi/5)*(27 if n%2==0 else 12)) for n in range(10)]
    draw.polygon(points,fill=color if filled else None)
    draw.line(points+[points[0]],fill=color,width=4,joint='curve')
    return ImageTk.PhotoImage(image.resize((22,22),Image.Resampling.LANCZOS),master=master)


def cloud_image(master,color):
    picture=Image.new('RGBA',(72,72));draw=ImageDraw.Draw(picture)
    draw.ellipse((7,31,39,62),fill=color)
    draw.ellipse((22,15,54,51),fill=color)
    draw.ellipse((40,28,67,62),fill=color)
    draw.rectangle((22,36,54,62),fill=color)
    return ImageTk.PhotoImage(picture.resize((18,18),Image.Resampling.LANCZOS),master=master)


class HomeLibrary:
    def __init__(self,app,frame,palette):
        self.app,self.frame,self.p=app,frame,palette
        self.border=blend(palette['surface'],palette['text'],.10)
        self.quiet=blend(palette['surface'],palette['bg'],.60)
        self.view=getattr(app,'home_library_view','recent')
        if self.view not in ('recent','starred'):self.view='recent'
        if not hasattr(app,'home_thumbnails'):app.home_thumbnails=HomeThumbnails(app.library.directory)
        self.card=tk.Canvas(frame,bg=palette['bg'],highlightthickness=0,bd=0)
        self.card.pack(fill='both',expand=True,padx=20,pady=(0,6))
        self.content=tk.Frame(self.card,bg=palette['surface'])
        self.window=self.card.create_window(15,14,window=self.content,anchor='nw')
        self.starred_area=tk.Frame(self.content,bg=palette['surface'])
        heading=tk.Frame(self.starred_area,bg=palette['surface']);heading.pack(fill='x',padx=7,pady=(2,7))
        tk.Label(heading,text=tr('星标文件'),font=('Segoe UI',12,'bold'),bg=palette['surface'],fg=palette['text']).pack(side='left')
        self.star_count=tk.StringVar();tk.Label(heading,textvariable=self.star_count,bg=palette['surface'],fg=palette['muted'],font=('Segoe UI',9)).pack(side='left',padx=8)
        ttk.Button(heading,text=tr('查看全部'),command=lambda:self.choose_view('starred')).pack(side='right')
        self.strip=tk.Frame(self.starred_area,bg=palette['surface'],height=151);self.strip.pack(fill='x');self.strip.pack_propagate(False)
        tk.Frame(self.starred_area,bg=self.border,height=1).pack(fill='x',pady=(9,12))
        self.heading=tk.Frame(self.content,bg=palette['surface']);self.heading.pack(fill='x',padx=7,pady=(4,10))
        self.tabs={}
        for key,label in (('recent','最近阅读'),('starred','星标文件')):
            button=tk.Button(self.heading,text=tr(label),font=('Segoe UI',11,'bold'),relief='flat',borderwidth=0,highlightthickness=0,padx=10,pady=5,cursor='hand2',command=lambda k=key:self.choose_view(k))
            button.pack(side='left',padx=(0,5));self.tabs[key]=button
        self.count=tk.StringVar();tk.Label(self.heading,textvariable=self.count,font=('Segoe UI',10),bg=palette['surface'],fg=palette['muted']).pack(side='right',padx=4)
        style=ttk.Style(app)
        style.configure('Home.Treeview',background=palette['surface'],fieldbackground=palette['surface'],foreground=palette['text'],rowheight=48,font=('Segoe UI',10),borderwidth=0)
        style.configure('Home.Treeview.Heading',background=self.quiet,foreground=palette['muted'],font=('Segoe UI',9),padding=(8,10),borderwidth=0,relief='flat')
        style.map('Home.Treeview.Heading',background=[('active',self.quiet)],foreground=[('active',palette['muted'])])
        style.map('Home.Treeview',background=[('selected',palette['selection'])],foreground=[('selected',palette['text'])])
        self.list_area=tk.Frame(self.content,bg=palette['surface']);self.list_area.pack(fill='both',expand=True)
        self.table=ttk.Treeview(self.list_area,columns=('name','page','modified','path'),show='tree headings',selectmode='browse',style='Home.Treeview',height=3)
        self.table.heading('#0',text=tr('星标'),anchor='center');self.table.column('#0',width=46,minwidth=46,stretch=False,anchor='center')
        for col,label,width in [('name','文件名',230),('page','页码',94),('modified','上次阅读',145),('path','位置',210)]:
            self.table.heading(col,text=tr(label),anchor='w');self.table.column(col,width=width,minwidth=94 if col=='page' else 140 if col=='name' else 64,anchor='center' if col=='page' else 'w',stretch=col in ('name','path'))
        scroll=ttk.Scrollbar(self.list_area,command=self.table.yview);self.table.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y',padx=(3,0));self.table.pack(fill='both',expand=True)
        self.stars={False:star_image(app,palette['muted'],False),True:star_image(app,palette['accent'],True)}
        self.table.bind('<Button-1>',self.row_click);self.table.bind('<Double-1>',self.double_click);self.table.bind('<Return>',self.resume)
        self.table.bind('<space>',lambda event:self.toggle_selected())
        self.table.bind('<<TreeviewSelect>>',self.selected)
        self.table.bind('<Button-3>',self.row_menu)
        self.empty=tk.Frame(self.list_area,bg=palette['surface'])
        tk.Label(self.empty,text='☆',font=('Segoe UI',32),bg=palette['surface'],fg=palette['muted']).pack()
        self.empty_title=tk.Label(self.empty,font=('Segoe UI',15,'bold'),bg=palette['surface'],fg=palette['text']);self.empty_title.pack()
        self.empty_detail=tk.Label(self.empty,font=('Segoe UI',10),wraplength=380,justify='center',bg=palette['surface'],fg=palette['muted']);self.empty_detail.pack(pady=(8,0))
        separator=tk.Frame(self.content,bg=self.border,height=1);separator.pack(side='bottom',fill='x',pady=(12,0),before=self.list_area)
        self.bar=tk.Frame(self.content,bg=palette['surface']);self.bar.pack(side='bottom',fill='x',padx=6,pady=(12,2),before=separator)
        self.continue_button=ttk.Button(self.bar,text=tr('继续阅读'),style='Accent.TButton',command=self.resume,state='disabled');self.continue_button.pack(side='left')
        self.star_button=ttk.Button(self.bar,text=tr('添加星标'),command=self.toggle_selected,state='disabled');self.star_button.pack(side='left',padx=8)
        self.remove_button=ttk.Button(self.bar,text=tr('移除记录'),command=lambda:app.guard(self.remove_recent),state='disabled');self.remove_button.pack(side='left')
        self.card.bind('<Configure>',self.paint);self.populate();self.frame._library_view=self
        app.home_table=self.table

    def paint(self,event=None):
        width,height=self.card.winfo_width(),self.card.winfo_height()
        if width<35 or height<35:return
        art=Image.new('RGBA',(width*2,height*2),self.p['bg']);draw=ImageDraw.Draw(art)
        draw.rounded_rectangle((4,7,width*2-5,height*2-1),radius=34,fill=blend(self.p['bg'],self.p['text'],.045))
        draw.rounded_rectangle((2,2,width*2-3,height*2-7),radius=32,fill=self.p['surface'],outline=self.border,width=2)
        self.card._surface=ImageTk.PhotoImage(art.resize((width,height),Image.Resampling.LANCZOS),master=self.app)
        self.card.delete('surface');self.card.create_image(0,0,image=self.card._surface,anchor='nw',tags='surface');self.card.tag_lower('surface')
        self.card.itemconfigure(self.window,width=width-30,height=height-29)
        show_strip=self.view=='recent' and bool(self.starred_items) and height>=520
        if show_strip and not self.starred_area.winfo_manager():self.starred_area.pack(fill='x',before=self.heading)
        elif not show_strip:self.starred_area.pack_forget()
        visible=max(1,min(8,(width-44)//142))
        signature=(visible,tuple(item['path'] for item in self.starred_items))
        if show_strip and signature!=getattr(self,'_strip_signature',None):self._strip_signature=signature;self.render_cards(visible)

    def choose_view(self,view):
        self.view=view;self.app.home_library_view=view;self.populate();self.paint()

    def populate(self,selected_path=None):
        self.starred_items=self.app.library.starred_items()
        self.app.home_items=self.starred_items if self.view=='starred' else self.app.recent_items()
        self.items=self.app.home_items;self.table.delete(*self.table.get_children())
        for index,item in enumerate(self.items):
            stamp=datetime.datetime.fromtimestamp(item['updated']).strftime('%Y-%m-%d %H:%M') if item.get('updated') else '—'
            location=self.app.record_location(item['path']) if hasattr(self.app,'record_location') else item['path']
            row=str(index);self.table.insert('','end',iid=row,image=self.stars[self.app.library.is_starred(item['path'])],values=(item.get('name',Path(item['path']).name),item.get('page',0)+1,stamp,location))
            if selected_path==item['path']:self.table.selection_set(row)
        self.count.set(str(len(self.items)))
        for key,button in self.tabs.items():button.configure(bg=self.p['selection'] if key==self.view else self.p['surface'],fg=self.p['text'] if key==self.view else self.p['muted'],activebackground=self.p['selection'],activeforeground=self.p['text'])
        self.empty_title.configure(text=tr('还没有星标文件' if self.view=='starred' else '书库还是空的'))
        self.empty_detail.configure(text=tr('点击文件旁的星星，常用 PDF 就会显示在这里。' if self.view=='starred' else '打开一份 PDF，阅读进度会自动保存在本机。'))
        self.empty.place_forget()
        if not self.items:self.empty.place(relx=.5,rely=.5,anchor='center')
        self.remove_button.pack_forget()
        if self.view=='recent':self.remove_button.pack(side='left')
        self._strip_signature=None;self.selected();self.paint()

    def selected_item(self):
        selection=self.table.selection()
        return self.items[int(selection[0])] if selection else None

    def selected(self,event=None):
        item=self.selected_item();state='normal' if item else 'disabled'
        self.continue_button.configure(state=state);self.star_button.configure(state=state,text=tr('取消星标' if item and self.app.library.is_starred(item['path']) else '添加星标'));self.remove_button.configure(state=state)

    def row_click(self,event):
        row=self.table.identify_row(event.y)
        if row and self.table.identify_column(event.x)=='#0':
            self.table.selection_set(row);self.toggle_selected();return 'break'

    def double_click(self,event):
        if self.table.identify_column(event.x)=='#0':return 'break'
        self.resume()

    def resume(self,event=None,item=None):
        item=item or self.selected_item()
        if not item:return
        if not Path(item['path']).is_file():messagebox.showinfo(tr('星标文件' if self.view=='starred' else '最近阅读'),tr('文件已移动或删除，请重新打开。'),parent=self.app);return
        self.app.guard(lambda:self.app.open(item['path']))

    def toggle_selected(self):
        item=self.selected_item()
        if item:self.app.guard(lambda:self.toggle(item))
        return 'break'

    def toggle(self,item):
        path=item['path'];self.app.library.set_starred(path,not self.app.library.is_starred(path),item)
        self.app.refresh_tabs();self.populate(path)

    def remove_recent(self):
        item=self.selected_item()
        if not item:return
        getattr(self.app,'remove_recent_record',self.app.library.remove_recent)(item['path']);self.populate()

    def row_menu(self,event):
        row=self.table.identify_row(event.y)
        if not row:return
        self.table.selection_set(row);self.selected();item=self.selected_item()
        menu=tk.Menu(self.table,tearoff=False);menu.add_command(label=tr('继续阅读'),command=self.resume)
        menu.add_command(label=tr('取消星标' if self.app.library.is_starred(item['path']) else '添加星标'),command=self.toggle_selected)
        menu.tk_popup(event.x_root,event.y_root)

    def render_cards(self,visible):
        for child in self.strip.winfo_children():child.destroy()
        starred=self.starred_items;self.star_count.set(str(len(starred)))
        font=tkfont.Font(family='Segoe UI',size=9)
        for item in starred[:visible]:
            canvas=tk.Canvas(self.strip,width=134,height=151,bg=self.p['surface'],highlightthickness=0,bd=0,cursor='hand2',takefocus=True);canvas.pack(side='left',padx=4)
            canvas.create_rectangle(9,3,125,113,fill=self.quiet,outline='')
            canvas.create_polygon(43,20,77,20,90,33,90,94,43,94,fill=self.p['surface'],outline=self.border,width=1)
            canvas.create_line(55,49,78,49,fill=self.p['muted']);canvas.create_line(55,60,78,60,fill=self.p['muted']);canvas.create_line(55,71,70,71,fill=self.p['muted'])
            name=item.get('name',Path(item['path']).name);short=name
            while font.measure(short)>123 and len(short)>1:short=short[:-1]
            if short!=name:short=short.rstrip()+'…'
            canvas.create_text(67,127,text=short,font=('Segoe UI',9),fill=self.p['text'])
            canvas.create_text(67,144,text=tr('第 {0} 页').format(item.get('page',0)+1),font=('Segoe UI',8),fill=self.p['muted'])
            canvas.create_text(116,16,text='★',font=('Segoe UI',13),fill=self.p['accent'],tags='star')
            def click(event,entry=item):
                if event.x>=103 and event.y<=31:self.app.guard(lambda:self.toggle(entry))
                else:self.resume(item=entry)
                return 'break'
            canvas.bind('<Button-1>',click);canvas.bind('<Return>',lambda event,entry=item:self.resume(item=entry));canvas.bind('<space>',lambda event,entry=item:self.app.guard(lambda:self.toggle(entry)))
            location=self.app.record_location(item['path']) if hasattr(self.app,'record_location') else item['path']
            Tooltip(canvas,name+'\n'+location+'\n'+tr('点击打开；右上角星星可取消收藏。'))
            future=self.app.home_thumbnails.submit(item['path'])
            # Capture each card's poll closure separately across asynchronous ticks.
            def start_poll(target=canvas,pending=future):
                def check():
                    if not target.winfo_exists() or not self.frame.winfo_exists():return
                    if not pending.done():self.app.after(75,check);return
                    try:preview=pending.result()
                    except Exception:preview=None
                    if preview is not None:
                        target._preview=ImageTk.PhotoImage(preview,master=self.app);target.create_image(67,58,image=target._preview);target.tag_raise('star')
                self.app.after(25,check)
            start_poll()


def build_home_library(app,frame,palette):
    return HomeLibrary(app,frame,palette)
