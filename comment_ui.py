"""Open, edit and remove existing PDF note annotations."""
import math
import tkinter as tk
from tkinter import ttk
from pypdf.generic import NameObject,TextStringObject,ArrayObject
from i18n import tr

class CommentFeatures:
    def clear_signature_selection(self):
        self.markup_selection=None;self.signature_selection=None;self.canvas.delete('selected_signature')
        window=getattr(self,'signature_popup',None)
        if window and window.winfo_exists():window.destroy()
        self.signature_popup=None
    def select_signature_at(self,point,event):
        index,x,y=point
        for item in reversed(self.doc.signatures(index)):
            a,b,c,d=item['rect']
            if a<=x<=c and b<=y<=d:
                self.signature_selection=(self.doc,index,item['id']);self.canvas.create_rectangle(*self.screen_point(index,a,d),*self.screen_point(index,c,b),outline=self.palette()['accent'],width=2,tags='selected_signature')
                window=tk.Toplevel(self);self.signature_popup=window;window.overrideredirect(True);window.transient(self)
                ttk.Button(window,text=tr('删除签名'),command=lambda:self.guard(self.delete_selected_signature)).pack(padx=4,pady=4)
                x=getattr(event,'x_root',self.canvas.winfo_rootx()+50);y=getattr(event,'y_root',self.canvas.winfo_rooty()+50);window.geometry(f'+{x}+{y+18}');window.lift();self.canvas.focus_set();return True
        return False
    def delete_selected_signature(self,event=None):
        markup=getattr(self,'markup_selection',None)
        if markup:
            document,writer,index,reference=markup
            if document.writer is not writer:self.clear_signature_selection();return 'break'
            document.ensure_allowed('annotate');document.checkpoint()
            refs=document.writer.pages[index].get('/Annots',[])
            if hasattr(refs,'get_object'):refs=refs.get_object()
            document.writer.pages[index][NameObject('/Annots')]=ArrayObject([r for r in refs if r!=reference])
            self.clear_signature_selection()
            if self.doc is document:self.refresh()
            self.refresh_tabs();return 'break'
        selection=getattr(self,'signature_selection',None)
        if selection:
            document,index,token=selection;document.delete_signature(index,token);self.clear_signature_selection()
            if self.doc is document:self.refresh()
            self.refresh_tabs();return 'break'
    def select_markup_at(self,point,event):
        index,x,y=point;refs=self.doc.writer.pages[index].get('/Annots',[])
        if hasattr(refs,'get_object'):refs=refs.get_object()
        def near(first,last,tolerance):
            dx,dy=last[0]-first[0],last[1]-first[1];length=dx*dx+dy*dy
            t=max(0,min(1,((x-first[0])*dx+(y-first[1])*dy)/length)) if length else 0
            return math.hypot(x-first[0]-t*dx,y-first[1]-t*dy)<=tolerance
        for ref in reversed(refs):
            annotation=ref.get_object();kind=str(annotation.get('/Subtype'))
            if kind not in ('/Ink','/Line','/Square','/Highlight'):continue
            a,b,c,d=map(float,annotation.get('/Rect',(0,0,0,0)))
            tolerance=float(annotation.get('/BS',{}).get('/W',2))/2+4/max(.1,self.scale)
            hit=False
            if kind=='/Highlight':hit=a<=x<=c and b<=y<=d
            elif kind=='/Square':
                inset=list(map(float,annotation.get('/RD',[0,0,0,0])));left,bottom,right,top=a+inset[0],b+inset[1],c-inset[2],d-inset[3]
                hit=any(near(u,v,tolerance) for u,v in [((left,bottom),(right,bottom)),((right,bottom),(right,top)),((right,top),(left,top)),((left,top),(left,bottom))])
            else:
                paths=annotation.get('/InkList',[]) if kind=='/Ink' else [annotation.get('/L',[])]
                for path in paths:
                    points=list(zip(map(float,path[::2]),map(float,path[1::2])))
                    if any(near(u,v,tolerance) for u,v in zip(points,points[1:])):hit=True;break
            if not hit:continue
            self.markup_selection=(self.doc,self.doc.writer,index,ref)
            self.canvas.create_rectangle(*self.screen_point(index,a,d),*self.screen_point(index,c,b),outline=self.palette()['accent'],width=2,dash=(4,3),tags='selected_signature')
            window=tk.Toplevel(self);self.signature_popup=window;window.overrideredirect(True);window.transient(self)
            ttk.Button(window,text=tr('删除标记'),command=lambda:self.guard(self.delete_selected_signature)).pack(padx=4,pady=4)
            window.geometry(f'+{event.x_root}+{event.y_root+18}');window.attributes('-topmost',True);window.lift();self.canvas.focus_set();return True
        return False
    def hit_comment(self,point):
        if not point:return None
        index,x,y=point;references=self.doc.writer.pages[index].get('/Annots',[])
        if hasattr(references,'get_object'):references=references.get_object()
        for reference in reversed(references):
            note=reference.get_object()
            if str(note.get('/Subtype'))!='/Text':continue
            a,b,c,d=map(float,note.get('/Rect',(0,0,0,0)));margin=3/max(.1,self.scale)
            if a-margin<=x<=c+margin and b-margin<=y<=d+margin:return index,reference
    def open_comment(self,index,reference):
        document=self.doc;writer=document.writer;note=reference.get_object();window=tk.Toplevel(self);window.title(tr('注释'));window.transient(self);window.geometry('420x300');window.minsize(320,220)
        frame=ttk.Frame(window,padding=14);frame.pack(fill='both',expand=True)
        if note.get('/T'):ttk.Label(frame,text=str(note['/T'])).pack(anchor='w',pady=(0,8))
        text=tk.Text(frame,wrap='word',font=('Segoe UI',11),height=7,undo=True);text.pack(fill='both',expand=True);text.insert('1.0',str(note.get('/Contents','')))
        buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=(12,0))
        def commit(remove=False):
            document.ensure_allowed('annotate')
            if document.writer is not writer:raise ValueError(tr('文档已改变，请重新打开注释'))
            document.checkpoint()
            if remove:
                page=writer.pages[index];references=page.get('/Annots',[])
                if hasattr(references,'get_object'):references=references.get_object()
                popup=note.raw_get('/Popup') if note.get('/Popup') else None
                page[NameObject('/Annots')]=ArrayObject([r for r in references if r!=reference and r!=popup])
            else:note[NameObject('/Contents')]=TextStringObject(text.get('1.0','end-1c'))
            window.destroy()
            if self.doc is document:self.refresh()
            self.refresh_tabs()
        ttk.Button(buttons,text=tr('删除'),command=lambda:self.guard(lambda:commit(True))).pack(side='left')
        ttk.Button(buttons,text=tr('保存'),style='Accent.TButton',command=lambda:self.guard(commit)).pack(side='right')
        ttk.Button(buttons,text=tr('关闭'),command=window.destroy).pack(side='right',padx=6)
        self.theme_dialog(window);window.lift();text.focus_set();self.comment_window=window;return window
