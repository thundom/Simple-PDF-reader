"""Find bar: incremental search with highlighted matches and next/previous.

Pages are searched a few at a time from the Tk event loop, starting at the
page being read, so typing stays responsive in long documents.
"""
import tkinter as tk
from tkinter import ttk
import pypdfium2 as pdfium
from home_thumbnails import PDFIUM_LOCK
from i18n import tr

CHUNK=12


def _ocr_matches(doc,index,text,match_case):
    """Whole OCR words containing the query, as PDF rectangles."""
    cached=getattr(doc,'ocr_cache',{}).get(index)
    if not cached:return []
    from document_tools import pdf_point
    page=doc.writer.pages[index];w,h=doc.page_sizes()[index];iw,ih=cached['image_size']
    needle=text if match_case else text.casefold();found=[]
    for word in cached['words']:
        value=word.get('text','')
        if needle not in (value if match_case else value.casefold()):continue
        a,b=word['x']*w/iw,word['y']*h/ih;c,d=(word['x']+word['width'])*w/iw,(word['y']+word['height'])*h/ih
        corners=[pdf_point(page,x,y) for x,y in ((a,b),(c,b),(a,d),(c,d))]
        found.append([(min(p[0] for p in corners),min(p[1] for p in corners),max(p[0] for p in corners),max(p[1] for p in corners))])
    return found


def find_in_pages(doc,text,indices,match_case=False,whole_word=False):
    """Return [(page, [rect, ...]), ...]: one entry per match, in reading order.

    Rectangles are (left, bottom, right, top) in PDF page coordinates.
    """
    results=[]
    if not text:return results
    with PDFIUM_LOCK, pdfium.PdfDocument(doc.data()) as pdf:
        for index in indices:
            if not 0<=index<len(pdf):continue
            page=pdf[index];textpage=page.get_textpage();native=[]
            try:
                searcher=textpage.search(text,match_case=match_case,match_whole_word=whole_word)
                try:
                    while True:
                        hit=searcher.get_next()
                        if not hit:break
                        start,count=hit
                        rects=[tuple(textpage.get_rect(n)) for n in range(textpage.count_rects(start,count))]
                        if rects:native.append(rects)
                finally:searcher.close()
            finally:textpage.close();page.close()
            results.extend((index,rects) for rects in native)
            if not native:results.extend((index,rects) for rects in _ocr_matches(doc,index,text,match_case))
    return results


class FindFeatures:
    def show_find_bar(self):
        self.require()
        bar=getattr(self,'find_bar',None)
        if bar and bar.winfo_exists():
            self.find_entry.focus_set();self.find_entry.selection_range(0,'end');return
        p=self.palette()
        bar=tk.Frame(self.center,bg=p['surface'],padx=8,pady=5);self.find_bar=bar
        bar.pack(side='top',fill='x',before=self.center.pack_slaves()[0])
        self.find_text=tk.StringVar(master=self,value=getattr(self,'_find_last',''))
        self.find_case=tk.BooleanVar(master=self,value=False)
        self.find_count=tk.StringVar(master=self,value='')
        tk.Label(bar,text=tr('查找'),bg=p['surface'],fg=p['muted'],font=('Segoe UI',9)).pack(side='left',padx=(2,6))
        entry=ttk.Entry(bar,textvariable=self.find_text,width=34);entry.pack(side='left');self.find_entry=entry
        from ui import Tooltip
        for text,delta,tip in [('‹',-1,'上一个匹配 (Shift+Enter)'),('›',1,'下一个匹配 (Enter)')]:
            button=ttk.Button(bar,text=text,width=2,style='Toolbar.TButton',command=lambda d=delta:self.guard(lambda:self.find_step(d)));button.pack(side='left',padx=(4,0));Tooltip(button,tr(tip))
        ttk.Checkbutton(bar,text=tr('区分大小写'),variable=self.find_case,command=lambda:self.guard(self.find_restart)).pack(side='left',padx=10)
        tk.Label(bar,textvariable=self.find_count,bg=p['surface'],fg=p['muted'],font=('Segoe UI',9)).pack(side='left',padx=4)
        close=ttk.Button(bar,text='×',width=2,style='Toolbar.TButton',command=self.hide_find_bar);close.pack(side='right');Tooltip(close,tr('关闭查找 (Esc)'))
        entry.bind('<Return>',lambda e:(self.guard(lambda:self.find_step(1)),'break')[1])
        entry.bind('<Shift-Return>',lambda e:(self.guard(lambda:self.find_step(-1)),'break')[1])
        entry.bind('<Escape>',lambda e:(self.hide_find_bar(),'break')[1])
        entry.bind('<KeyRelease>',self._find_typed)
        entry.focus_set();entry.selection_range(0,'end')
        if self.find_text.get():self.find_restart()

    def hide_find_bar(self):
        self._find_cancel();self.find_state=None
        bar=getattr(self,'find_bar',None)
        if bar and bar.winfo_exists():bar.destroy()
        self.find_bar=None
        if hasattr(self,'canvas') and self.canvas.winfo_exists():self.canvas.delete('find_mark');self.canvas.focus_set()

    def _find_cancel(self):
        for name in ('_find_job','_find_type_job'):
            job=getattr(self,name,None)
            if job:
                try:self.after_cancel(job)
                except tk.TclError:pass
            setattr(self,name,None)

    def _find_typed(self,event=None):
        if event is not None and event.keysym in ('Return','Escape','Shift_L','Shift_R','Control_L','Control_R','Alt_L','Alt_R','Left','Right','Home','End'):return
        state=getattr(self,'find_state',None)
        if state and state['query']==self.find_text.get() and state['case']==self.find_case.get():return
        job=getattr(self,'_find_type_job',None)
        if job:self.after_cancel(job)
        self._find_type_job=self.after(220,lambda:self.guard(self.find_restart))

    def find_restart(self):
        """Start a new search from the page being read."""
        self._find_cancel();self.canvas.delete('find_mark')
        query=self.find_text.get();self._find_last=query
        if not self.doc or not query:
            self.find_state=None;self.find_count.set('');return
        count=len(self.doc);order=list(range(self.page,count))+list(range(self.page))
        self.find_state={'doc':self.doc,'query':query,'case':self.find_case.get(),'pending':order,'by_page':{},'total':0,'current':None,'origin':self.page,'wanted':1}
        self.find_count.set(tr('正在查找…'));self._find_work()

    def _find_work(self):
        self._find_job=None;state=getattr(self,'find_state',None)
        if not state or state['doc'] is not self.doc:return
        batch,state['pending']=state['pending'][:CHUNK],state['pending'][CHUNK:]
        for index,rects in find_in_pages(state['doc'],state['query'],batch,state['case']):
            state['by_page'].setdefault(index,[]).append(rects);state['total']+=1
        # Show the first match as soon as it is known instead of after the whole scan.
        # Pages are scanned in reading order from the current one, so the first
        # batch with a hit holds the nearest match.
        if state['current'] is None and state['wanted']:
            page=next((index for index in batch if index in state['by_page']),None)
            if page is not None:self._find_show(page,0)
        self.draw_find_marks();self._find_label()
        if state['pending']:self._find_job=self.after(1,lambda:self.guard(self._find_work))

    def _find_label(self):
        state=self.find_state
        if not state:return
        if state['pending']:
            done=len(self.doc)-len(state['pending'])
            self.find_count.set(tr('已找到 {0} 处 · 正在查找 {1}/{2} 页').format(state['total'],done,len(self.doc)));return
        if not state['total']:
            self.find_count.set(tr('未找到。扫描 PDF 请先运行 OCR。'));return
        if state['current'] is None:self.find_count.set(tr('共 {0} 处').format(state['total']));return
        page,number=state['current'];before=sum(len(values) for index,values in state['by_page'].items() if index<page)
        self.find_count.set(tr('第 {0} / {1} 处').format(before+number+1,state['total']))

    def find_matches(self):
        """All matches found so far as [(page, n, rects)], in document order."""
        state=getattr(self,'find_state',None)
        if not state:return []
        return [(index,number,rects) for index in sorted(state['by_page']) for number,rects in enumerate(state['by_page'][index])]

    def find_step(self,delta):
        state=getattr(self,'find_state',None)
        if not state or state['query']!=self.find_text.get() or state['case']!=self.find_case.get() or state['doc'] is not self.doc:
            self.find_restart();return
        matches=self.find_matches()
        if not matches:return
        keys=[(index,number) for index,number,_ in matches]
        if state['current'] in keys:position=(keys.index(state['current'])+delta)%len(keys)
        else:
            later=[n for n,key in enumerate(keys) if key[0]>=self.page]
            position=(later[0] if later else 0) if delta>0 else ((later[0] if later else 0)-1)%len(keys)
        self._find_show(*keys[position]);self._find_label()

    def _find_show(self,page,number):
        state=self.find_state;state['current']=(page,number);state['wanted']=0
        rects=state['by_page'][page][number]
        if page not in self.positions:self.jump_to(page)
        if page in self.positions:
            # Scroll so the match sits about a third of the way down the window.
            left,bottom,right,top=rects[0];_,y=self.screen_point(page,left,top)
            height=max(1,getattr(self,'content_height',1));view=self.canvas.winfo_height()
            first=self.canvas.canvasy(0)
            if not first+40<=y<=first+view-60:
                self.canvas.yview_moveto(max(0,(y-view/3)/height))
            self.page=page;self.render_visible(preserve_page=True)
        self.draw_find_marks()

    def draw_find_marks(self):
        state=getattr(self,'find_state',None)
        if not hasattr(self,'canvas'):return
        self.canvas.delete('find_mark')
        if not state or state['doc'] is not self.doc:return
        accent=self.palette()['accent']
        for page,matches in state['by_page'].items():
            if page not in self.positions or page not in self.images:continue
            for number,rects in enumerate(matches):
                current=state['current']==(page,number)
                for left,bottom,right,top in rects:
                    x0,y0=self.screen_point(page,left,top);x1,y1=self.screen_point(page,right,bottom)
                    x0,x1=sorted((x0,x1));y0,y1=sorted((y0,y1))
                    self.canvas.create_rectangle(x0-1,y0-1,x1+1,y1+1,fill='#ff9632' if current else '#ffe14d',outline=accent if current else '',width=2 if current else 0,stipple='gray50',tags='find_mark')
