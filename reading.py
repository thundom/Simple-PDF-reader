"""On-demand local OCR and predictable page/spread scrolling."""
import tkinter as tk
import threading,queue
from document_tools import characters,recognize
from i18n import tr

class ReadingFeatures:
    def page_has_scan(self,doc,index):
        resources=doc.writer.pages[index].get('/Resources',{})
        if hasattr(resources,'get_object'):resources=resources.get_object()
        objects=resources.get('/XObject',{})
        if hasattr(objects,'get_object'):objects=objects.get_object()
        return any(str(obj.get('/Subtype'))=='/Image' and int(obj.get('/Width',0))>=100 and int(obj.get('/Height',0))>=100 for obj in (ref.get_object() for ref in objects.values()))
    def schedule_auto_ocr(self):
        if not self.doc or not self.preferences.get('auto_ocr',True):return
        doc,index=self.doc,self.page
        if index in doc.ocr_cache or index in getattr(doc,'_ocr_failed',set()):return
        job=getattr(self,'_auto_ocr_job',None)
        if job:
            try:self.after_cancel(job)
            except tk.TclError:pass
        def start():
            self._auto_ocr_job=None
            if self.doc is doc and self.page==index:self.start_auto_ocr(doc,index)
        self._auto_ocr_job=self.after(450,start)
    def start_auto_ocr(self,doc,index):
        if getattr(self,'_auto_ocr_busy',False):return
        try:
            native=characters(doc,index)
            if len(native)>=100 or not self.page_has_scan(doc,index):return
            w,h=doc.page_sizes()[index];image=doc.render(index,min(3,2400/max(w,h)))
        except Exception:return
        language=self.preferences.get('ocr_language',{'en':'en-US','zh':'zh-Hans-CN','ja':'ja-JP'}.get(__import__('i18n').language,'en-US'))
        self._auto_ocr_busy=True;results=queue.Queue();self.status.set(tr('自动识别当前页')+' '+str(index+1))
        def work():
            try:results.put(recognize(image,language))
            except Exception as error:results.put(error)
        threading.Thread(target=work,daemon=True).start()
        def poll():
            if results.empty():self.after(100,poll);return
            self._auto_ocr_busy=False;result=results.get()
            live=self.doc is doc or any(session['doc'] is doc for session in self.sessions.values())
            if live:
                if isinstance(result,Exception):
                    doc._ocr_failed=getattr(doc,'_ocr_failed',set());doc._ocr_failed.add(index)
                    if self.doc is doc and self.page==index:self.status.set(tr('自动 OCR 不可用，请检查识别语言包'))
                else:
                    doc.ocr_cache[index]={'words':result['words'],'text':result.get('text',''),'image_size':image.size,'language':language}
                    if self.doc is doc and self.page==index:self.status.set(tr('文字已就绪，可以选择或使用记号笔'))
            self.schedule_auto_ocr()
        self.after(100,poll)
    def wheel_reading(self,event):
        if not self.doc:return
        direction=-1 if event.delta>0 else 1;amount=max(1,round(abs(event.delta)/120*60));first,last=self.canvas.yview()
        paged=self.view.get() in ('单页','双页')
        if paged and ((direction>0 and last>=.999) or (direction<0 and first<=.001)):
            previous=self.page;self.navigate(direction)
            if self.page!=previous and direction<0:self.canvas.yview_moveto(1);self.schedule_render()
            return
        self.canvas.yview_scroll(direction*amount,'units');self.schedule_render()
    def page_key(self,delta):
        if self.view.get() in ('单页','双页'):self.navigate(delta)
        else:self.scroll('scroll',delta,'pages')
