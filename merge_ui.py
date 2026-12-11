"""Merge several PDFs into one new file, in an order the user arranges.

The sources are never changed: the result is always written to a new file,
which is then opened in its own tab.
"""
import os
import re
import tempfile
import tkinter as tk
from io import BytesIO
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
from pypdf import PdfReader,PdfWriter
from pypdf.constants import UserAccessPermissions
from core import PasswordRequired,read_pdf
from i18n import tr


def may_assemble(reader):
    """Whether this reader's password allows its pages to go into another file."""
    if not reader.is_encrypted or getattr(reader,'_simplepdf_owner',True):return True
    try:return bool(reader.user_access_permissions & UserAccessPermissions.ASSEMBLE_DOC)
    except Exception:return True


CHINESE_DIGITS={'零':0,'〇':0,'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9}
CHINESE_UNITS={'十':10,'百':100,'千':1000}
# Only where the characters are clearly a number: after 第, or before a counting word.
# Elsewhere they are ordinary words (一般, 十分, 三星) and must be left alone.
CHINESE_NUMBER=re.compile(r'(?<=第)[零〇一二两三四五六七八九十百千]+|[零〇一二两三四五六七八九十百千]+(?=[章节卷册篇部集期回课讲页条号季辑编话])')


def chinese_number(text):
    """十 -> 10, 二十三 -> 23, 一百零五 -> 105, 二〇二六 -> 2026."""
    if not any(char in CHINESE_UNITS for char in text):
        return int(''.join(str(CHINESE_DIGITS[char]) for char in text))
    total=0;digit=None
    for char in text:
        if char in CHINESE_DIGITS:digit=CHINESE_DIGITS[char]
        else:
            total+=(1 if digit is None else digit)*CHINESE_UNITS[char];digit=None
    return total+(digit or 0)


def natural_key(name,chinese=False):
    """Sort key that reads numbers as numbers: 'part 2' comes before 'part 10'.

    With chinese=True, 第二章 also comes before 第十章.
    """
    text=str(name)
    if chinese:text=CHINESE_NUMBER.sub(lambda match:str(chinese_number(match.group())),text)
    return [(0,int(piece),'') if piece.isdigit() else (1,0,piece.casefold()) for piece in re.split(r'(\d+)',text) if piece]


def merge_pdfs(readers,target):
    """Write the readers' pages, in order, to target. Returns the page count."""
    readers=list(readers)
    if len(readers)<2:raise ValueError(tr('请至少添加两个 PDF'))
    writer=PdfWriter()
    for reader in readers:writer.append(reader)
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    fd,temporary=tempfile.mkstemp(dir=target.parent,suffix='.tmp')
    try:
        with os.fdopen(fd,'wb') as out:writer.write(out)
        os.replace(temporary,target)
    finally:
        if os.path.exists(temporary):os.unlink(temporary)
    return len(writer.pages)


class MergeFeatures:
    def merge(self):
        """Open the merge window; works with or without a document open."""
        existing=getattr(self,'merge_window',None)
        if existing is not None and existing.winfo_exists():
            existing.lift();existing.focus_set();return existing
        if self.doc:self.finish_text_edit()
        window=tk.Toplevel(self);window.title(tr('合并 PDF'));window.geometry('760x500');window.minsize(640,420);window.transient(self);self.merge_window=window
        p=self.palette();items=[]
        body=ttk.Frame(window,padding=(20,18,20,16));body.pack(fill='both',expand=True)
        ttk.Label(body,text=tr('合并 PDF'),font=('Segoe UI Semibold',13)).pack(anchor='w')
        ttk.Label(body,text=tr('按下面的顺序合成一个新文件，原文件不会被修改。可拖动行调整顺序。'),foreground=p['muted']).pack(anchor='w',pady=(2,12))
        middle=ttk.Frame(body);middle.pack(fill='both',expand=True)
        side=ttk.Frame(middle);side.pack(side='right',fill='y',padx=(12,0))
        holder=ttk.Frame(middle);holder.pack(side='left',fill='both',expand=True)
        table=ttk.Treeview(holder,columns=('number','name','pages','folder'),show='headings',selectmode='browse')
        for column,label,width,anchor,stretch in [('number','#',44,'center',False),('name','文件',250,'w',True),('pages','页数',92,'center',False),('folder','位置',190,'w',True)]:
            table.heading(column,text=tr(label));table.column(column,width=width,anchor=anchor,stretch=stretch)
        scroll=ttk.Scrollbar(holder,command=table.yview);table.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');table.pack(side='left',fill='both',expand=True)
        empty=ttk.Label(table,text=tr('点击“添加文件…”选择要合并的 PDF'),foreground=p['muted'],background=p['surface'])
        summary=tk.StringVar(master=window)

        def selected():
            choice=table.selection()
            return int(choice[0]) if choice else None

        def redraw(select=None):
            table.delete(*table.get_children())
            for number,item in enumerate(items):
                table.insert('','end',iid=str(number),values=(number+1,item['name'],item['pages'],item['folder']))
            if select is not None and 0<=select<len(items):table.selection_set(str(select));table.see(str(select))
            if items:empty.place_forget()
            else:empty.place(relx=.5,rely=.5,anchor='center')
            summary.set(tr('共 {0} 个文件 · {1} 页').format(len(items),sum(item['pages'] for item in items)) if items else '')
            states()

        def states():
            row=selected();count=len(items)
            buttons['up'].configure(state='normal' if row is not None and row>0 else 'disabled')
            buttons['down'].configure(state='normal' if row is not None and row<count-1 else 'disabled')
            buttons['remove'].configure(state='normal' if row is not None else 'disabled')
            buttons['clear'].configure(state='normal' if count else 'disabled')
            buttons['sort'].configure(state='normal' if count>1 else 'disabled')
            go.configure(state='normal' if count>=2 else 'disabled')

        def load(path):
            password=''
            while True:
                try:reader=read_pdf(path,password);break
                except PasswordRequired:
                    password=simpledialog.askstring(tr('密码文件'),Path(path).name+'\n'+tr('输入待合并 PDF 的密码：'),show='*',parent=window)
                    if password is None:return None
            if not may_assemble(reader):raise ValueError(tr('此 PDF 的权限不允许合并页面'))
            return reader

        def add_paths(paths):
            problems=[]
            for path in paths:
                try:
                    reader=load(path)
                    if reader is None:continue
                    items.append({'name':Path(path).name,'file':Path(path).name,'folder':str(Path(path).parent),'pages':len(reader.pages),'reader':reader})
                except Exception as error:problems.append(f'{Path(path).name}: {error}')
            redraw(len(items)-1 if items else None)
            if problems:messagebox.showwarning(tr('合并 PDF'),tr('以下文件无法添加：')+'\n\n'+'\n'.join(problems[:12]),parent=window)

        def add():
            paths=filedialog.askopenfilenames(parent=window,title=tr('选择要合并的 PDF'),filetypes=[('PDF','*.pdf')])
            if paths:add_paths(list(paths))

        def move(delta):
            row=selected()
            if row is None or not 0<=row+delta<len(items):return
            items[row],items[row+delta]=items[row+delta],items[row];redraw(row+delta)

        def remove():
            row=selected()
            if row is None:return
            del items[row];redraw(min(row,len(items)-1) if items else None)

        def clear():
            items.clear();redraw()

        order={'reverse':False}
        # Chinese numerals are read as numbers only in the Chinese interface.
        import i18n
        chinese=i18n.language=='zh'
        def sort_by_name(reverse=None):
            """A to Z by file name; asking again when already sorted gives Z to A."""
            row=selected();chosen=items[row] if row is not None else None
            ascending=sorted(items,key=lambda item:natural_key(item['file'],chinese))
            if reverse is None:reverse=items==ascending and len(items)>1
            items[:]=ascending[::-1] if reverse else ascending;order['reverse']=reverse
            redraw(next((n for n,item in enumerate(items) if item is chosen),None))

        def run():
            if len(items)<2:raise ValueError(tr('请至少添加两个 PDF'))
            first=Path(items[0]['name']).stem
            target=filedialog.asksaveasfilename(parent=window,defaultextension='.pdf',initialfile=first+'-merged.pdf',filetypes=[('PDF','*.pdf')])
            if not target:return
            open_paths={Path(state['doc'].path).resolve() for state in getattr(self,'sessions',{}).values()}
            if Path(target).resolve() in open_paths:raise ValueError(tr('这个文件正在阅读器中打开，请换一个文件名保存。'))
            go.configure(state='disabled');window.configure(cursor='watch');window.update_idletasks()
            try:pages=merge_pdfs([item['reader'] for item in items],target)
            finally:
                if window.winfo_exists():window.configure(cursor='');states()
            count=len(items);window.destroy();self.open(target)
            self.status.set(tr('已合并 {0} 个文件，共 {1} 页：{2}').format(count,pages,Path(target).name))

        buttons={}
        for key,label,action in [('add','添加文件…',add),('up','上移',lambda:move(-1)),('down','下移',lambda:move(1)),('sort','按文件名排序',sort_by_name),('remove','移除',remove),('clear','清空',clear)]:
            button=ttk.Button(side,text=tr(label),command=lambda f=action:self.guard(f));button.pack(fill='x',pady=(0,14 if key in ('add','sort') else 6));buttons[key]=button
        table.heading('name',command=lambda:self.guard(sort_by_name))
        from ui import Tooltip
        Tooltip(buttons['sort'],tr('数字按大小排序：2 排在 10 前面。再点一次倒序。')+(tr('中文数字同样识别：第二章排在第十章前面。') if chinese else ''))
        footer=ttk.Frame(body);footer.pack(fill='x',pady=(14,0))
        ttk.Label(footer,textvariable=summary,foreground=p['muted']).pack(side='left')
        go=ttk.Button(footer,text=tr('合并并保存…'),style='Accent.TButton',command=lambda:self.guard(run));go.pack(side='right')
        ttk.Button(footer,text=tr('取消'),command=window.destroy).pack(side='right',padx=(0,8))
        table.bind('<<TreeviewSelect>>',lambda event:states())
        table.bind('<Delete>',lambda event:self.guard(remove))
        table.bind('<Alt-Up>',lambda event:(self.guard(lambda:move(-1)),'break')[1]);table.bind('<Alt-Down>',lambda event:(self.guard(lambda:move(1)),'break')[1])

        # Drag a row to a new place in the list.
        def drag(event):
            row=selected();over=table.identify_row(event.y)
            if row is None or not over or int(over)==row:return
            target=int(over);item=items.pop(row);items.insert(target,item);redraw(target)
        table.bind('<B1-Motion>',lambda event:self.guard(lambda:drag(event)))

        if self.doc:
            # The open document goes first, with any unsaved edits it has.
            document=self.doc;reader=PdfReader(BytesIO(document.data()))
            items.append({'name':document.path.name+' '+tr('（当前文档）'),'file':document.path.name,'folder':str(document.path.parent),'pages':len(reader.pages),'reader':reader})
        redraw(0 if items else None)
        window.merge_items=items;window.merge_table=table;window.merge_buttons=buttons;window.merge_go=go;window.merge_add_paths=add_paths;window.merge_move=move;window.merge_sort=sort_by_name;window.merge_run=run
        self.theme_dialog(window);return window
