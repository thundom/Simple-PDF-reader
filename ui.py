"""Original line icons and accessible, delayed tooltips.

Every icon is drawn on one 24-unit grid with the same stroke weight, round
caps and round joins, then supersampled, so the whole set reads as one family.
"""
import math
import tkinter as tk
from PIL import Image, ImageDraw, ImageTk

GRID=24
SCALE=8
STROKE=1.7
_CACHE={}

# Tk may only be called from its own thread. The garbage collector can run in
# any thread, so an image freed during a transfer would call Tk from there and
# stall that thread. Such images are queued and released from the Tk thread.
import threading
_TK_THREAD=threading.get_ident();_orphans=[];_pil_delete=ImageTk.PhotoImage.__del__

def _delete_image(self):
    if threading.get_ident()==_TK_THREAD:return _pil_delete(self)
    try:
        photo=self._PhotoImage__photo;name=photo.name;photo.name=None
        if name:_orphans.append((photo.tk,name))
    except Exception:pass

ImageTk.PhotoImage.__del__=_delete_image

def release_images():
    """Free images whose last reference was dropped off the Tk thread."""
    while _orphans:
        tk_app,name=_orphans.pop()
        try:tk_app.call('image','delete',name)
        except Exception:pass


class Pen:
    """Round-capped strokes on the icon grid."""
    def __init__(self,color,stroke=STROKE):
        self.image=Image.new('RGBA',(GRID*SCALE,GRID*SCALE));self.draw=ImageDraw.Draw(self.image);self.color=color;self.stroke=stroke

    def _dot(self,x,y,radius,fill):
        self.draw.ellipse(((x-radius)*SCALE,(y-radius)*SCALE,(x+radius)*SCALE,(y+radius)*SCALE),fill=fill)

    def line(self,*points,width=None):
        width=width or self.stroke
        self.draw.line([(x*SCALE,y*SCALE) for x,y in points],fill=self.color,width=round(width*SCALE))
        for x,y in points:self._dot(x,y,width/2,self.color)

    def arc_points(self,cx,cy,radius,start,end):
        """Degrees run clockwise on screen from east, like Pillow's arcs."""
        steps=max(4,int(abs(end-start)/6))
        return [(cx+radius*math.cos(math.radians(start+(end-start)*n/steps)),cy+radius*math.sin(math.radians(start+(end-start)*n/steps))) for n in range(steps+1)]

    def arc(self,cx,cy,radius,start,end,width=None):
        self.line(*self.arc_points(cx,cy,radius,start,end),width=width)

    def circle(self,cx,cy,radius):self.arc(cx,cy,radius,0,360)

    def dot(self,cx,cy,radius):self._dot(cx,cy,radius,self.color)

    def rect(self,x0,y0,x1,y1,radius=1.6):
        r=min(radius,(x1-x0)/2,(y1-y0)/2);points=[]
        for cx,cy,start in ((x1-r,y0+r,270),(x1-r,y1-r,0),(x0+r,y1-r,90),(x0+r,y0+r,180)):points+=self.arc_points(cx,cy,r,start,start+90)
        self.line(*points,points[0])

    def erase(self,cx,cy,radius):self._dot(cx,cy,radius,(0,0,0,0))

    def erase_box(self,x0,y0,x1,y1):self.draw.rectangle((x0*SCALE,y0*SCALE,x1*SCALE,y1*SCALE),fill=(0,0,0,0))

    def fill(self,*points):self.draw.polygon([(x*SCALE,y*SCALE) for x,y in points],fill=self.color)

    def arrow_head(self,tip,angle,size=3.2):
        """A chevron whose point sits on tip and opens away from the travel direction."""
        x,y=tip
        a,b=(math.radians(angle+180-40),math.radians(angle+180+40))
        self.line((x+size*math.cos(a),y+size*math.sin(a)),tip,(x+size*math.cos(b),y+size*math.sin(b)))

    def document(self,lines=0):
        self.line((6,3.5),(13.5,3.5),(18.5,8.5),(18.5,20.5),(6,20.5),(6,3.5));self.line((13.5,3.5),(13.5,8.5),(18.5,8.5))
        for n in range(lines):self.line((9,12+3*n),(15.5 if n<lines-1 or lines==1 else 13,12+3*n))


def _draw(name,color):
    p=Pen(color);line,arc,rect,circle,dot=p.line,p.arc,p.rect,p.circle,p.dot
    if name in ('single','continuous','double','doublecontinuous'):
        double=name.startswith('double');scroll=name.endswith('continuous');bottom=11.5 if scroll else 20.5;top=2.5 if scroll else 3.5
        for x0,x1 in (((3,10.8),(13.2,21)) if double else ((6.5,17.5),)):
            rect(x0,top,x1,bottom)
            if scroll:line((x0,22),(x0,16.5),(x1,16.5),(x1,22))
    elif name=='line':line((5,19),(19,5))
    elif name=='rectangle':rect(4,6,20,18)
    elif name=='open':line((3.5,18.5),(3.5,6),(9,6),(11.2,8.8),(20.5,8.8),(20.5,18.5),(3.5,18.5))
    elif name in ('save','saveas'):
        line((4,4),(16,4),(20,8),(20,20),(4,20),(4,4));line((8,4),(8,8.5),(14.5,8.5),(14.5,4));line((7.5,20),(7.5,13.5),(16.5,13.5),(16.5,20))
        if name=='saveas':
            p.erase(18,18,5.6);line((12.5,21),(13.3,17.8),(19.3,11.8),(21.7,14.2),(15.7,20.2),(12.5,21))
    elif name=='print':
        line((7,8),(7,3.5),(17,3.5),(17,8));line((7,16.5),(3.5,16.5),(3.5,8),(20.5,8),(20.5,16.5),(17,16.5));rect(7,13.5,17,20.5,.6);dot(17.2,10.8,.95)
    elif name=='search':circle(10.5,10.5,6.2);line((15.2,15.2),(20.5,20.5))
    elif name in ('cloud','upload'):
        points=p.arc_points(7.6,14.2,4.1,90,238)+p.arc_points(12.2,10.3,5.3,196,332)+p.arc_points(16.9,14.3,4,292,450)
        line(*points,points[0])
        if name=='upload':
            p.erase_box(9,11,15,23);line((12,21.5),(12,13));p.arrow_head((12,12.6),270,3.4)
    elif name=='edit':line((4.5,19.5),(5.4,15.6),(15.9,5.1),(18.9,8.1),(8.4,18.6),(4.5,19.5));line((13.6,7.4),(16.6,10.4))
    elif name=='highlight':
        line((8.2,13.6),(15.2,4.4),(19.4,7.6),(12.4,16.8),(8.2,13.6));line((8.2,13.6),(6.6,17.6),(9.8,18.2),(12.4,16.8));line((4,21),(20,21))
    elif name=='undo':line((5,9),(14.5,9));arc(14.5,13.5,4.5,270,450);line((14.5,18),(8.5,18));p.arrow_head((4.6,9),180,3.4)
    elif name=='redo':line((19,9),(9.5,9));arc(9.5,13.5,4.5,270,90);line((9.5,18),(15.5,18));p.arrow_head((19.4,9),0,3.4)
    elif name in ('rotate','rotate-left','rotate-right'):
        arc(12,12.4,7.4,205,500);p.arrow_head((5.3,9.3),248,3.6)
    elif name=='hand':
        for x,top,base in ((8,6,13.5),(11,4,11.5),(14,4.8,11.5),(17,7.2,12)):line((x,base),(x,top))
        line((17,12),(17,15),(15.6,18.8),(13,20.5),(10.2,20.5),(8,18.6),(4.4,13.6),(5.7,12.2),(8,14.2))
    elif name=='delete':
        line((4.5,7),(19.5,7));line((9.3,7),(9.3,4.3),(14.7,4.3),(14.7,7));line((6.4,7),(7.3,20),(16.7,20),(17.6,7));line((10.2,10.8),(10.2,16.4));line((13.8,10.8),(13.8,16.4))
    elif name in ('lock','unlock'):
        rect(5,10.5,19,20.5,2);dot(12,15.5,1.25)
        if name=='lock':line((8,10.5),(8,8));arc(12,8,4,180,360);line((16,8),(16,10.5))
        else:line((8,10.5),(8,7.4));arc(12,7.4,4,180,345)
    elif name=='split':
        rect(5,3,19,9.5);rect(5,14.5,19,21)
        for x0,x1 in ((2.8,5.6),(9.2,11.6),(14.6,17),(20.4,21.2)):line((x0,12),(x1,12))
    elif name=='text':line((5,7.5),(5,5.5),(19,5.5),(19,7.5));line((12,5.5),(12,19));line((9,19),(15,19))
    elif name=='previous':line((14.6,5.5),(8.1,12),(14.6,18.5))
    elif name=='next':line((9.4,5.5),(15.9,12),(9.4,18.5))
    elif name=='plus':line((5,12),(19,12));line((12,5),(12,19))
    elif name=='minus':line((5,12),(19,12))
    elif name=='fit':rect(3.5,5.5,20.5,18.5);line((7.4,12),(16.6,12));p.arrow_head((7,12),180,2.6);p.arrow_head((17,12),0,2.6)
    elif name=='fit_height':rect(5.5,3.5,18.5,20.5);line((12,7.4),(12,16.6));p.arrow_head((12,7),270,2.6);p.arrow_head((12,17),90,2.6)
    elif name=='recent':circle(12,12,8.4);line((12,7.2),(12,12),(15.4,14))
    elif name=='home':line((3.5,11),(12,3.6),(20.5,11));line((5.6,9.4),(5.6,20),(18.4,20),(18.4,9.4));line((10,20),(10,14.4),(14,14.4),(14,20))
    elif name=='settings':
        for y,x in ((6.5,15),(12,8.5),(17.5,13.5)):
            line((4,y),(20,y));p.erase(x,y,3.1);circle(x,y,2.2)
    elif name=='signature':
        line((3.5,15),(5.6,9.6),(7.4,7.4),(8.9,8.6),(8.3,12.4),(7.6,15.4),(8.9,16.4),(11.3,12),(12.9,11),(13.6,12.4),(13.4,15),(15,15.6),(17.4,13.2),(20.5,13.6));line((3.5,20),(20.5,20))
    elif name=='comment':line((4,5),(20,5),(20,16),(11.2,16),(7.2,20),(7.2,16),(4,16),(4,5));line((7.6,9),(16.4,9));line((7.6,12.4),(13.4,12.4))
    elif name=='image':rect(3.5,4.5,20.5,19.5);circle(8.6,9.6,1.6);line((4.6,17.4),(9.6,12.4),(13,15.8),(15.8,13),(19.6,16.8))
    elif name=='form':
        rect(4.5,3.5,19.5,20.5)
        for y in (8.4,15.2):rect(7.6,y-1.6,10.8,y+1.6,.5);line((13.4,y),(16.6,y))
    elif name=='create':p.document();p.erase(17.5,17.5,5.4);line((17.5,14.3),(17.5,20.7));line((14.3,17.5),(20.7,17.5))
    elif name=='export':p.document();p.erase_box(10,11.5,23,19.5);line((11,15.5),(21,15.5));p.arrow_head((21.4,15.5),0,3.2)
    elif name=='extract':p.document();p.erase_box(1,11.5,14,19.5);line((13,15.5),(3,15.5));p.arrow_head((2.6,15.5),180,3.2)
    elif name=='goto':p.document();p.erase_box(1,10,14,17);line((2.6,13.5),(12,13.5));p.arrow_head((12.4,13.5),0,3.2)
    elif name=='merge':
        line((9.5,6.5),(9.5,3.5),(19.5,3.5),(19.5,16.5),(16.5,16.5));rect(4.5,7.5,15.5,20.5);line((10,11.4),(10,16.6));line((7.4,14),(12.6,14))
    elif name=='organize':
        for x in (4,13.4):
            for y in (3.5,13.4):rect(x,y,x+6.6,y+7.1,1.2)
    elif name=='properties':p.document();dot(12.2,12,1.05);line((12.2,14.8),(12.2,18))
    elif name=='ocr':
        for a,b,c in (((3.5,8),(3.5,3.5),(8,3.5)),((16,3.5),(20.5,3.5),(20.5,8)),((20.5,16),(20.5,20.5),(16,20.5)),((8,20.5),(3.5,20.5),(3.5,16))):line(a,b,c)
        line((8.4,16.6),(12,7.4),(15.6,16.6));line((9.8,13.4),(14.2,13.4))
    elif name=='link':rect(3.5,8.4,13.2,15.6,3.6);rect(10.8,8.4,20.5,15.6,3.6)
    elif name in ('sidebar','tools'):
        rect(3.5,4.5,20.5,19.5,2);x=9 if name=='sidebar' else 15;line((x,4.5),(x,19.5))
        for y in (8.4,11.6):line((5.9,y),(6.6,y)) if name=='sidebar' else line((17.4,y),(18.1,y))
    elif name in ('first','last'):
        if name=='first':line((17,5.5),(10.5,12),(17,18.5));line((6.5,5.5),(6.5,18.5))
        else:line((7,5.5),(13.5,12),(7,18.5));line((17.5,5.5),(17.5,18.5))
    elif name=='fullscreen':
        for a,b,c in (((4,9),(4,4),(9,4)),((15,4),(20,4),(20,9)),((20,15),(20,20),(15,20)),((9,20),(4,20),(4,15))):line(a,b,c)
    elif name=='close':line((6,6),(18,18));line((18,6),(6,18))
    elif name=='info':circle(12,12,8.4);dot(12,8,1.1);line((12,11.4),(12,16.4))
    elif name=='keyboard':
        rect(2.5,6,21.5,18,2)
        for y,shift in ((9.8,0),(12.7,0)):
            for x in (6.4,10.1,13.9,17.6):dot(x,y,.85)
        line((8.4,15.5),(15.6,15.5),width=1.4)
    elif name=='crop':line((7,2.5),(7,17),(21.5,17));line((2.5,7),(17,7),(17,21.5))
    elif name=='header':rect(5,3.5,19,20.5);line((8.2,7.2),(15.8,7.2),width=2.4);line((8.2,16.8),(15.8,16.8),width=2.4);line((8.2,12),(13.5,12),width=1.2)
    elif name=='watermark':
        rect(5,3.5,19,20.5);points=p.arc_points(12,14.4,3.5,-30,210);line((12,7.6),*points,(12,7.6))
    elif name=='more':
        for x in (5.5,12,18.5):dot(x,12,1.6)
    elif name.startswith('align-'):
        kind=name[6:]
        for y,length in ((5.5,16),(10,10),(14.5,16),(19,10)):
            length=16 if kind=='justify' else length
            x=4 if kind in ('left','justify') else 20-length if kind=='right' else 12-length/2
            line((x,y),(x+length,y))
    elif name in ('flip-h','flip-v'):
        for y in (3.5,8.5,13.5,18.5):line((12,y),(12,y+2))
        line((9,7),(9,17),(3.5,17),(9,7));p.fill((15,7),(15,17),(20.5,17));line((15,7),(15,17),(20.5,17),(15,7))
    elif name=='replace':
        rect(3.5,3.5,12.5,12.5,1.4);p.erase_box(10.2,10.2,22,22);rect(11.5,11.5,20.5,20.5,1.4)
    else:p.document(3)
    image=p.image
    if name=='rotate-right':image=image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    elif name=='flip-v':image=image.transpose(Image.Transpose.ROTATE_90)
    return image


def icon_image(name,color='#dbe0e7',size=24):
    """The icon as a Pillow image; cached because menus and toolbars rebuild often."""
    key=(name,color,size)
    if key not in _CACHE:_CACHE[key]=_draw(name,color).resize((size,size),Image.Resampling.LANCZOS)
    return _CACHE[key]


def icon(master, name, color='#dbe0e7', size=24):
    return ImageTk.PhotoImage(icon_image(name,color,size),master=master)


class Tooltip:
    def __init__(self,widget,text):
        self.widget,self.text,self.timer,self.window=widget,text,None,None
        widget.bind('<Enter>',self.schedule,add='+')
        for event in ('<Leave>','<ButtonPress>','<Destroy>'): widget.bind(event,self.hide,add='+')
        widget.bind('<FocusIn>',self.schedule,add='+'); widget.bind('<FocusOut>',self.hide,add='+')
    def schedule(self,event=None):
        self.hide(); self.timer=self.widget.after(500,self.show)
    def show(self):
        self.timer=None
        if not self.widget.winfo_exists(): return
        self.window=tk.Toplevel(self.widget); self.window.overrideredirect(True)
        owner=self.widget
        while owner is not None and not hasattr(owner,'palette'):owner=getattr(owner,'master',None)
        palette=owner.palette() if owner else {'surface':'#f7f7f9','text':'#343840','rail':'#d9dce2'}
        tk.Label(self.window,text=self.text,bg=palette['surface'],fg=palette['text'],highlightbackground=palette['rail'],highlightthickness=1,padx=8,pady=5,font=('Segoe UI',9)).pack()
        # Keep the tip on screen near the right and bottom edges.
        self.window.update_idletasks()
        x=min(self.widget.winfo_rootx(),self.widget.winfo_screenwidth()-self.window.winfo_reqwidth()-8)
        y=self.widget.winfo_rooty()+self.widget.winfo_height()+6
        if y+self.window.winfo_reqheight()>self.widget.winfo_screenheight()-8:y=self.widget.winfo_rooty()-self.window.winfo_reqheight()-6
        self.window.geometry(f'+{max(0,x)}+{max(0,y)}')
    def hide(self,event=None):
        if self.timer:
            self.widget.after_cancel(self.timer); self.timer=None
        if self.window: self.window.destroy(); self.window=None
