"""Clickable PDF links while reading, and a link checker for the open document.

Only http, https and mailto targets are ever opened, and only after the full
address has been shown. Launch, JavaScript and file actions are ignored.
"""
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from i18n import tr

SAFE_SCHEMES=('http','https','mailto')


def _resolve(value):
    return value.get_object() if hasattr(value,'get_object') else value


def _page_numbers(writer):
    return {page.indirect_reference.idnum:index for index,page in enumerate(writer.pages) if getattr(page,'indirect_reference',None) is not None}


def _destination_page(doc,destination,pages):
    """Zero-based page for an explicit or named destination, or None."""
    destination=_resolve(destination)
    if isinstance(destination,(str,bytes)) or type(destination).__name__ in ('NameObject','TextStringObject','ByteStringObject'):
        name=destination.decode('utf-8','replace') if isinstance(destination,bytes) else str(destination)
        try:named=doc.writer.named_destinations
        except Exception:named={}
        target=named.get(name) or named.get(name.lstrip('/'))
        if target is None:return None
        reference=getattr(target,'page',None)
        if hasattr(reference,'idnum'):return pages.get(reference.idnum)
        if isinstance(reference,int):return reference if 0<=reference<len(doc) else None
        return None
    if hasattr(destination,'keys'):destination=_resolve(destination.get('/D'))
    if isinstance(destination,list) and destination:
        first=destination[0]
        if hasattr(first,'idnum'):return pages.get(first.idnum)
        if isinstance(first,int):return first if 0<=first<len(doc) else None
    return None


def page_links(doc,index):
    """Links on one page: [{'rect', 'kind': 'page'|'url'|'other', 'page', 'url'}]."""
    cache=getattr(doc,'_link_cache',None)
    data=doc.data()
    if cache is None or cache[0] is not data:cache=doc._link_cache=(data,{},_page_numbers(doc.writer))
    if index in cache[1]:return cache[1][index]
    links=[];annotations=_resolve(doc.writer.pages[index].get('/Annots',[])) or []
    for reference in annotations:
        try:
            annotation=_resolve(reference)
            if annotation.get('/Subtype')!='/Link' or '/Rect' not in annotation:continue
            a,b,c,d=(float(v) for v in _resolve(annotation['/Rect']))
            link={'rect':(min(a,c),min(b,d),max(a,c),max(b,d)),'kind':'other','page':None,'url':''}
            action=_resolve(annotation.get('/A'))
            if '/Dest' in annotation:
                link.update(kind='page',page=_destination_page(doc,annotation['/Dest'],cache[2]))
            elif action is not None and action.get('/S')=='/GoTo':
                link.update(kind='page',page=_destination_page(doc,action.get('/D'),cache[2]))
            elif action is not None and action.get('/S')=='/URI':
                link.update(kind='url',url=str(_resolve(action.get('/URI',''))).strip())
            links.append(link)
        except Exception:continue
    cache[1][index]=links;return links


def link_at(doc,index,x,y):
    for link in reversed(page_links(doc,index)):
        a,b,c,d=link['rect']
        if a<=x<=c and b<=y<=d:return link
    return None


def safe_url(url):
    try:return urlsplit(url).scheme.lower() in SAFE_SCHEMES
    except ValueError:return False


def check_url(url,timeout=12):
    """(ok, detail) for one web address. HEAD first, then a small GET."""
    if not safe_url(url):return False,'unsupported'
    if urlsplit(url).scheme.lower()=='mailto':return True,'mailto'
    headers={'User-Agent':'Mozilla/5.0 (link check)','Accept':'*/*'}
    last='unreachable'
    for method in ('HEAD','GET'):
        try:
            request=urllib.request.Request(url,headers=headers,method=method)
            with urllib.request.urlopen(request,timeout=timeout) as response:
                return True,str(response.status)
        except urllib.error.HTTPError as error:
            last=str(error.code)
            # Sign-in walls and bot filters still prove the address exists.
            if error.code in (401,403,429):return True,last
            if error.code not in (400,405,501):return False,last
        except Exception as error:
            last=type(getattr(error,'reason',error)).__name__
    return False,last


class LinkFeatures:
    def _link_under(self,event):
        if not self.doc or self.mode not in (None,'select') or getattr(self,'home_frame',None):return None
        if getattr(self,'editing',False):return None
        point=self.text_point(event)
        if not point:return None
        link=link_at(self.doc,*point)
        return link if link and link['kind'] in ('page','url') else None

    def click(self,event):
        self._link_press=None
        try:link=self._link_under(event)
        except Exception:link=None
        if link:self._link_press=(link,event.x,event.y)
        return super().click(event)

    def release_text(self,event):
        press=getattr(self,'_link_press',None);self._link_press=None
        if press and abs(event.x-press[1])<4 and abs(event.y-press[2])<4:
            self.text_anchor=None;self.canvas.delete('selection_drag')
            return self.guard(lambda:self.follow_link(press[0]))
        return super().release_text(event)

    def hover_text(self,event):
        result=super().hover_text(event)
        try:link=self._link_under(event)
        except Exception:link=None
        if link:
            self.canvas.configure(cursor='hand2')
            hint=tr('转到第 {0} 页').format(link['page']+1) if link['kind']=='page' and link['page'] is not None else link['url'] if link['kind']=='url' else tr('链接目标无效')
            if getattr(self,'_link_hint',None)!=hint:
                if getattr(self,'_link_hint',None) is None:self._link_status=self.status.get()
                self._link_hint=hint;self.status.set(hint)
        elif getattr(self,'_link_hint',None) is not None:
            self._link_hint=None;self.status.set(getattr(self,'_link_status',''))
        return result

    def follow_link(self,link):
        if link['kind']=='page':
            if link['page'] is None or not 0<=link['page']<len(self.doc):raise ValueError(tr('链接目标无效'))
            self._link_hint=None;self.push_position();self.jump_to(link['page']);return
        url=link['url']
        if not safe_url(url):raise ValueError(tr('为安全起见，不打开此类链接：')+'\n'+url[:300])
        if messagebox.askyesno(tr('打开链接'),tr('在浏览器中打开此链接？')+'\n\n'+url[:500],parent=self):
            import webbrowser
            webbrowser.open(url)

    # A link jump can be undone with Alt+Backspace, like a browser's Back button.
    def push_position(self):
        stack=getattr(self,'_position_stack',None)
        if stack is None:stack=self._position_stack=[]
        stack.append((self.doc,self.page));del stack[:-50]

    def go_back(self):
        stack=getattr(self,'_position_stack',[])
        while stack:
            doc,page=stack.pop()
            if doc is self.doc and 0<=page<len(doc):self.jump_to(page);return True
        return False

    def document_links(self):
        rows=[]
        for index in range(len(self.doc)):
            for link in page_links(self.doc,index):
                if link['kind']=='page':
                    valid=link['page'] is not None and 0<=link['page']<len(self.doc)
                    rows.append({'page':index,'target':tr('第 {0} 页').format(link['page']+1) if valid else tr('（找不到目标页）'),'status':'ok' if valid else 'broken','url':'','jump':link['page'] if valid else None})
                elif link['kind']=='url':
                    rows.append({'page':index,'target':link['url'],'status':'unchecked' if safe_url(link['url']) else 'blocked','url':link['url'],'jump':None})
                else:
                    rows.append({'page':index,'target':tr('不支持的链接动作'),'status':'blocked','url':'','jump':None})
        return rows

    def check_links(self):
        """List every link in the document; web addresses are tested only on request."""
        self.require();rows=self.document_links()
        window=tk.Toplevel(self);window.title(tr('检查文档链接'));window.geometry('820x520');window.transient(self)
        summary=tk.StringVar(master=self);ttk.Label(window,textvariable=summary,padding=(14,12,14,4)).pack(anchor='w')
        frame=ttk.Frame(window);frame.pack(fill='both',expand=True,padx=14,pady=6)
        table=ttk.Treeview(frame,columns=('page','target','status'),show='headings')
        for column,label,width in [('page','页码',70),('target','链接目标',520),('status','状态',170)]:table.heading(column,text=tr(label));table.column(column,width=width,anchor='w')
        scroll=ttk.Scrollbar(frame,command=table.yview);table.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');table.pack(fill='both',expand=True)
        labels={'ok':'正常','broken':'失效','unchecked':'未检查（网页）','blocked':'已拦截（不安全或不支持）','checking':'检查中…'}
        table.tag_configure('broken',foreground='#c62828');table.tag_configure('ok',foreground='#2e7d32')
        def show(number):
            row=rows[number];detail=row.get('detail','')
            table.item(str(number),values=(row['page']+1,row['target'],tr(labels[row['status']])+(' · '+detail if detail and detail not in ('mailto',) else '')),tags=(row['status'],))
        def recount():
            broken=sum(row['status']=='broken' for row in rows);pending=sum(row['status'] in ('unchecked','checking') for row in rows)
            summary.set(tr('共 {0} 个链接 · 失效 {1} · 未检查 {2}').format(len(rows),broken,pending))
        for number in range(len(rows)):table.insert('','end',iid=str(number));show(number)
        recount()
        def open_row(event=None):
            selected=table.selection()
            if selected:self.guard(lambda:(self.push_position(),self.jump_to(rows[int(selected[0])]['page'])))
        table.bind('<Double-1>',open_row);table.bind('<Return>',open_row)
        results=queue.Queue();running=[False]
        def check_web():
            if running[0]:return
            todo={}
            for number,row in enumerate(rows):
                if row['url'] and row['status'] in ('unchecked','broken') and safe_url(row['url']):todo.setdefault(row['url'],[]).append(number)
            if not todo:return
            if not messagebox.askyesno(tr('检查文档链接'),tr('将连接 {0} 个网址以确认是否可访问。这些网站会看到你的 IP 地址。继续吗？').format(len(todo)),parent=window):return
            running[0]=True;button.configure(state='disabled')
            for numbers in todo.values():
                for number in numbers:rows[number]['status']='checking';show(number)
            pending=list(todo)
            def worker():
                while True:
                    try:url=pending.pop()
                    except IndexError:return
                    results.put((url,)+check_url(url))
            threads=[threading.Thread(target=worker,daemon=True) for _ in range(min(6,len(todo)))]
            for thread in threads:thread.start()
            def poll():
                if not window.winfo_exists():return
                try:
                    while True:
                        url,ok,detail=results.get_nowait()
                        for number in todo[url]:rows[number].update(status='ok' if ok else 'broken',detail=detail);show(number)
                except queue.Empty:pass
                recount()
                if any(thread.is_alive() for thread in threads) or not results.empty():window.after(150,poll)
                else:running[0]=False;button.configure(state='normal')
            window.after(150,poll)
        actions=ttk.Frame(window);actions.pack(fill='x',padx=14,pady=(4,14))
        button=ttk.Button(actions,text=tr('联网检查网页链接'),style='Accent.TButton',command=lambda:self.guard(check_web));button.pack(side='left')
        ttk.Label(actions,text=tr('双击一行可跳到链接所在页。')).pack(side='left',padx=12)
        if not rows:summary.set(tr('此文档没有链接。'));button.configure(state='disabled')
        self.theme_dialog(window);window._link_rows=rows;window._link_table=table;return window
