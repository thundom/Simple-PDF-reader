"""OCR dialogs and drag-to-select text in the document canvas."""
import tkinter as tk
import threading,queue
from tkinter import ttk,messagebox,filedialog,simpledialog
from i18n import tr
from core import merge_line_rects
from document_tools import select_flow,recognize,add_ocr_layer,characters,select_characters,remove_watermarks,selectable_characters,pdf_point,ocr_languages,best_ocr_language
from comment_ui import CommentFeatures
from markup import MarkupFeatures
from reading import ReadingFeatures

class AdvancedTools(CommentFeatures,MarkupFeatures,ReadingFeatures):
    def ocr(self):
        self.require();self.doc.ensure_allowed('modify');window=tk.Toplevel(self);window.title(tr('扫描和 OCR'));window.geometry('520x330');window.transient(self)
        body=ttk.Frame(window,padding=20);body.pack(fill='both',expand=True)
        ttk.Label(body,text=tr('识别后文字可以选择、复制和高亮。'),wraplength=450).pack(anchor='w',pady=8)
        installed=ocr_languages();wanted=self.preferences.get('ocr_language') or {'en':'en-US','zh':'zh-Hans-CN','ja':'ja-JP'}.get(__import__('i18n').language,'en-US')
        lang=tk.StringVar(value=best_ocr_language(wanted,installed))
        ttk.Label(body,text=tr('识别语言（仅列出本机已安装的语言包）') if installed else tr('识别语言')).pack(anchor='w')
        ttk.Combobox(body,textvariable=lang,values=installed or ('en-US','zh-Hans-CN','ja-JP'),state='readonly').pack(fill='x',pady=8)
        all_pages=tk.BooleanVar();ttk.Checkbutton(body,text=tr('所有页面'),variable=all_pages).pack(anchor='w',pady=8)
        status=tk.StringVar();ttk.Label(body,textvariable=status,wraplength=450).pack(anchor='w')
        def run():
            document=self.doc;indices=list(range(len(document))) if all_pages.get() else [self.page];count=[0];language=lang.get();button.configure(state='disabled');window.grab_set()
            def next_page():
                if not indices:
                    self.refresh();status.set(tr('已识别文字数量')+': '+str(count[0]));button.configure(state='normal');window.grab_release()
                    messagebox.showinfo(tr('扫描和 OCR'),tr('识别完成。拖动选择文字，或选择高亮颜色后拖动。保存 PDF 可保留文字层。'),parent=window);return
                index=indices.pop(0);status.set(tr('正在识别页面')+' '+str(index+1));window.update_idletasks()
                if characters(document,index):window.after(1,next_page);return
                size=document.page_sizes()[index];image=document.render(index,min(3,2400/max(size)));results=queue.Queue()
                def worker():
                    try:results.put(recognize(image,language))
                    except Exception as error:results.put(error)
                threading.Thread(target=worker,daemon=True).start()
                def poll():
                    if not window.winfo_exists():return
                    if results.empty():window.after(100,poll);return
                    result=results.get()
                    try:
                        if isinstance(result,Exception):raise result
                        if result.get('angle') and abs(float(result['angle']))>2:raise ValueError(tr('扫描页面倾斜，请先校正后识别。'))
                        count[0]+=add_ocr_layer(document,index,result['words'],image.size,language);self.refresh();next_page()
                    except Exception as error:
                        button.configure(state='normal');window.grab_release();messagebox.showerror(tr('扫描和 OCR'),str(error),parent=window)
                window.after(100,poll)
            next_page()
        button=ttk.Button(body,text=tr('识别文字'),style='Accent.TButton',command=lambda:self.guard(run));button.pack(pady=12);self.theme_dialog(window)

    def select_text(self):self.require();self.mode='select';self.canvas.configure(cursor='xterm');self.status.set(tr('拖动选择文字；Ctrl+C 复制'))
    def text_point(self,event):
        if not self.doc:return None
        cx,cy=self.canvas.canvasx(event.x),self.canvas.canvasy(event.y)
        for index,(px,py,pw,ph) in self.positions.items():
            if px<=cx<=px+pw and py<=cy<=py+ph:
                x,y=pdf_point(self.doc.writer.pages[index],(cx-px)/self.scale,(cy-py)/self.scale)
                return index,x,y
    def _select_click(self,event):
        self.clear_signature_selection()
        point=self.text_point(event)
        if self.mode in (None,'select','comment'):
            note=self.hit_comment(point)
            if note:return self.open_comment(*note)
            if point and self.select_signature_at(point,event):return
            if point and self.select_markup_at(point,event):
                self.text_anchor=point;self.selected_text='';return
        if self.mode not in (None,'select','text_highlight'):return self.guard(lambda:self.place(event))
        point=self.text_point(event)
        self.text_anchor=point;self.selected_text='';self.canvas.delete('text_selection')
        if point:self.canvas.configure(cursor='xterm')
    def _select_drag(self,event):
        anchor=getattr(self,'text_anchor',None);point=self.text_point(event)
        if not anchor or not point or point[0]!=anchor[0]:return
        if getattr(self,'markup_selection',None):self.clear_signature_selection()
        index,x,y=point;_,x0,y0=anchor
        self.canvas.delete('selection_drag')
        try:_,picked=select_flow(selectable_characters(self.doc,index),(x0,y0),(x,y))
        except Exception:picked=[]
        self.draw_text_bands(index,[box for _,box in picked],'selection_drag',self.preferences.get('highlight_color','#ffdf32') if self.mode=='text_highlight' else None)
    def release_text(self,event):self.guard(lambda:self.finish_text(event))
    def _finish_select(self,event):
        anchor=getattr(self,'text_anchor',None);self.text_anchor=None;self.canvas.delete('selection_drag');point=self.text_point(event)
        if not anchor or not point or anchor[0]!=point[0]:return
        index,x,y=point;_,x0,y0=anchor
        if abs(x-x0)<2 and abs(y-y0)<2:return
        if getattr(self,'markup_selection',None):self.clear_signature_selection()
        values=selectable_characters(self.doc,index)
        if not values:
            self.page=index
            if messagebox.askyesno(tr('扫描和 OCR'),tr('此页为图片，先识别文字吗？'),parent=self):self.ocr()
            return
        self.selected_text,picked=select_flow(values,(x0,y0),(x,y));self.page=index;self.selection_boxes=(index,[box for text,box in picked])
        if self.mode=='text_highlight':
            if picked:self.doc.highlight_rects(index,[box for text,box in picked],self.preferences.get('highlight_color','#ffdf32'));self.refresh()
            # Stay in the tool so several passages can be marked in a row; Esc leaves it.
            self.status.set(tr('拖动选择文字并高亮'))
        else:
            self.draw_text_bands(index,[box for _,box in picked],'text_selection',None)
            self.status.set(tr('拖动选择文字；Ctrl+C 复制'))
            if picked:self.show_markup_palette(event,selection=True)
    def draw_text_bands(self,index,boxes,tag,color):
        """Show selected text as one even band per line."""
        # Tk has no translucent fills, so each band is a small see-through image.
        from PIL import Image,ImageDraw,ImageTk
        images=self.__dict__.setdefault('_band_images',{});images[tag]=[]
        # No colour means a plain selection: the familiar light blue.
        tint=tuple(int((color or '#2f7de1').lstrip('#')[i:i+2],16) for i in (0,2,4))+(120 if color else 64,)
        for a,b,c,d in merge_line_rects(boxes):
            x0,y0=self.screen_point(index,a,d);x1,y1=self.screen_point(index,c,b);x0,x1=sorted((x0,x1));y0,y1=sorted((y0,y1))
            width,height=max(1,int(x1-x0)),max(1,int(y1-y0));art=Image.new('RGBA',(width,height))
            ImageDraw.Draw(art).rounded_rectangle((0,0,width-1,height-1),radius=min(4,height//3),fill=tint)
            photo=ImageTk.PhotoImage(art,master=self);images[tag].append(photo);self.canvas.create_image(x0,y0,image=photo,anchor='nw',tags=tag)
    def copy_selection(self,event=None):
        if getattr(self,'selected_text',''):self.clipboard_clear();self.clipboard_append(self.selected_text);return 'break'
    def remove_watermark(self):
        self.require();window=tk.Toplevel(self);window.title(tr('去掉水印'));window.geometry('560x360');body=ttk.Frame(window,padding=22);body.pack(fill='both',expand=True)
        ttk.Label(body,text=tr('删除独立水印对象或与输入完全相同的文字。图片内的水印无法无损删除。'),wraplength=510).pack(anchor='w',pady=10)
        text=tk.StringVar();ttk.Label(body,text=tr('水印文字（可留空）')).pack(anchor='w');ttk.Entry(body,textvariable=text).pack(fill='x',pady=8)
        tagged=tk.BooleanVar(value=True);all_pages=tk.BooleanVar(value=True)
        ttk.Checkbutton(body,text=tr('删除标记为水印的对象'),variable=tagged).pack(anchor='w',pady=8)
        ttk.Checkbutton(body,text=tr('所有页面'),variable=all_pages).pack(anchor='w',pady=8)
        def run():
            count=remove_watermarks(self.doc,range(len(self.doc)) if all_pages.get() else [self.page],text.get(),tagged.get());self.refresh()
            messagebox.showinfo(tr('去掉水印'),tr('删除的水印数量')+': '+str(count),parent=window)
        ttk.Button(body,text=tr('去掉水印'),command=lambda:self.guard(run)).pack(pady=12);self.theme_dialog(window)
    def decrypt(self):
        self.require()
        if not self.doc.source_reader.is_encrypted:messagebox.showinfo(tr('去掉加密'),tr('文件没有加密'),parent=self);return
        if not getattr(self.doc.source_reader,'_simplepdf_owner',False):
            from core import read_pdf
            password=simpledialog.askstring(tr('去掉加密'),tr('请输入权限密码：'),show='*',parent=self)
            if password is None:return
            reader=read_pdf(self.doc.path,password)
            if not getattr(reader,'_simplepdf_owner',False):raise ValueError(tr('请使用权限密码重新打开文件后修改安全设置或解密另存'))
            self.doc.source_reader=reader;self.doc._open_password=password
        self.doc.ensure_allowed('security')
        path=filedialog.asksaveasfilename(title=tr('去掉加密'),defaultextension='.pdf',initialfile=self.doc.path.stem+'-decrypted.pdf',filetypes=[('PDF','*.pdf')],parent=self)
        if path:self.doc.save(path);messagebox.showinfo(tr('去掉加密'),tr('已保存无密码 PDF'),parent=self)
