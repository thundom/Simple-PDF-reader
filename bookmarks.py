"""Editable PDF outlines and a compact navigation sidebar."""
import tkinter as tk
from tkinter import ttk,simpledialog
from io import BytesIO
from pypdf import PdfReader
from pypdf.generic import NameObject,TextStringObject
from i18n import tr

def outline_entries(document):
    data=document.data();cached=getattr(document,'_outline_cache',None)
    if cached and cached[0] is data and cached[1] is document.writer:return cached[2]
    reader=PdfReader(BytesIO(data));pages={}
    def index(items):
        for item in items:
            if isinstance(item,list):index(item)
            else:
                reference=getattr(item,'indirect_reference',None)
                if reference:
                    try:pages[reference.idnum]=reader.get_destination_page_number(item)
                    except Exception:pass
    index(reader.outline);result=[];seen=set()
    def walk(reference,parent=''):
        while reference:
            if reference.idnum in seen:return
            seen.add(reference.idnum);node=reference.get_object();key=str(reference.idnum)
            result.append({'key':key,'parent':parent,'title':str(node.get('/Title','')),'page':pages.get(reference.idnum),'reference':reference})
            if node.get('/First'):walk(node.raw_get('/First'),key)
            reference=node.raw_get('/Next') if node.get('/Next') else None
    root=document.writer.get_outline_root()
    if root.get('/First'):walk(root.raw_get('/First'))
    try:document._outline_cache=(data,document.writer,result)
    except AttributeError:pass
    return result

class BookmarkFeatures:
    def build_bookmark_sidebar(self,sidebar):
        self.navigation_tabs=ttk.Notebook(sidebar,style='Navigation.TNotebook');self.navigation_tabs.pack(fill='both',expand=True,padx=5,pady=5)
        pages=ttk.Frame(self.navigation_tabs);bookmarks=ttk.Frame(self.navigation_tabs);self.navigation_tabs.add(pages,text=tr('页面导航'));self.navigation_tabs.add(bookmarks,text=tr('书签'))
        self.pages=tk.Listbox(pages,width=22,borderwidth=0,highlightthickness=0,font=('Segoe UI',10));self.pages.pack(fill='both',expand=True,padx=3,pady=3);self.pages.bind('<<ListboxSelect>>',self.select_page)
        self.bookmark_tree=ttk.Treeview(bookmarks,show='tree',selectmode='browse',height=10);self.bookmark_tree.column('#0',width=170,minwidth=80);self.bookmark_tree.pack(fill='both',expand=True)
        self.bookmark_tree.bind('<ButtonRelease-1>',lambda e:self.guard(self.jump_bookmark));self.bookmark_tree.bind('<Return>',lambda e:self.guard(self.jump_bookmark))
        actions=ttk.Frame(bookmarks);actions.pack(fill='x',pady=5)
        for text,action in [('+',self.add_bookmark),('✎',self.rename_bookmark),('×',self.delete_bookmark)]:ttk.Button(actions,text=text,width=2,style='Toolbar.TButton',command=lambda f=action:self.guard(f)).pack(side='left',padx=2)
        from ui import Tooltip
        for button,label in zip(actions.winfo_children(),('添加书签','重命名书签','删除书签')):Tooltip(button,tr(label))
        self.bookmark_items={}
    def refresh_bookmarks(self):
        if not hasattr(self,'bookmark_tree'):return
        selection=self.bookmark_tree.selection();expanded={k for k in self.bookmark_items if self.bookmark_tree.exists(k) and self.bookmark_tree.item(k,'open')}
        for key in self.bookmark_tree.get_children():self.bookmark_tree.delete(key)
        self.bookmark_items={}
        if not self.doc:return
        for item in outline_entries(self.doc):
            self.bookmark_items[item['key']]=item;self.bookmark_tree.insert(item['parent'],'end',iid=item['key'],text=item['title'],open=item['key'] in expanded)
        if selection and selection[0] in self.bookmark_items:self.bookmark_tree.selection_set(selection)
    def selected_bookmark(self):
        selected=self.bookmark_tree.selection();return self.bookmark_items.get(selected[0]) if selected else None
    def jump_bookmark(self):
        item=self.selected_bookmark()
        if item and item['page'] is not None and item['page']!=self.page:self.jump_to(item['page'])
    def add_bookmark(self):
        self.require();title=simpledialog.askstring(tr('添加书签'),tr('书签名称'),initialvalue=tr('第 {0} 页').format(self.page+1),parent=self)
        if not title or not title.strip():return
        self.doc.ensure_allowed('modify');self.doc.checkpoint();self.doc.writer.add_outline_item(title.strip(),self.page);self.refresh();self.navigation_tabs.select(1)
    def rename_bookmark(self):
        self.require();item=self.selected_bookmark()
        if not item:return
        title=simpledialog.askstring(tr('重命名书签'),tr('书签名称'),initialvalue=item['title'],parent=self)
        if not title or not title.strip():return
        self.doc.ensure_allowed('modify');self.doc.checkpoint();item['reference'].get_object()[NameObject('/Title')]=TextStringObject(title.strip());self.refresh()
    def delete_bookmark(self):
        self.require();item=self.selected_bookmark()
        if not item:return
        self.doc.ensure_allowed('modify');self.doc.checkpoint();node=item['reference'].get_object();node['/Parent'].remove_child(item['reference']);self.refresh()
