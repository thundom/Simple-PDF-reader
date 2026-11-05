"""Compact selection palette, a snapping marker and PDF drawing annotations."""
import math,tkinter as tk
from tkinter import ttk
from PIL import Image,ImageDraw,ImageTk
from i18n import tr
from ui import Tooltip
from document_tools import selectable_characters,display_point

def snap_stroke(values,points):
    if len(points)<2:return []
    left=min(p[0] for p in points)-3;right=max(p[0] for p in points)+3
    bottom=min(p[1] for p in points)-4;top=max(p[1] for p in points)+4
    segments=list(zip(points,points[1:]))
    result=[]
    for _,box in values:
        a,b,c,d=box
        if c<a or d<b or c<left or a>right or d<bottom or b>top:continue
        for first,last in segments:
            if max(first[0],last[0])+3<a or min(first[0],last[0])-3>c:continue
            dx=last[0]-first[0]
            center=max(min((a+c)/2,max(first[0],last[0])),min(first[0],last[0]))
            y=first[1]+((center-first[0])/dx)*(last[1]-first[1]) if abs(dx)>.01 else (first[1]+last[1])/2
            if b-4<=y<=d+4:result.append(box);break
    return result

class MarkupFeatures:
    def hide_markup_palette(self):
        popup=getattr(self,'markup_popup',None)
        if popup and popup.winfo_exists():popup.destroy()
        self.markup_popup=None
    def show_markup_palette(self,event=None,selection=False):
        document=self.doc;self.hide_markup_palette();popup=tk.Toplevel(self);self.markup_popup=popup;popup.overrideredirect(selection);popup.transient(self)
        popup.title(tr({'marker':'区域高亮','line':'直线','rectangle':'方框'}.get(self.mode,'编辑工具'))+' · '+tr('工具属性'));popup.resizable(False,False);popup.protocol('WM_DELETE_WINDOW',self.hide_markup_palette)
        if not selection:
            try:popup.attributes('-toolwindow',True)
            except tk.TclError:pass
        frame=ttk.Frame(popup,padding=5);frame.pack();images=[]
        grip=ttk.Label(frame,text='⋮⋮',cursor='fleur');grip.pack(side='left',padx=4)
        grip.bind('<Button-1>',lambda e:setattr(popup,'drag_offset',(e.x_root-popup.winfo_x(),e.y_root-popup.winfo_y())))
        grip.bind('<B1-Motion>',lambda e:popup.geometry(f'+{max(0,e.x_root-popup.drag_offset[0])}+{max(0,e.y_root-popup.drag_offset[1])}'))
        mode=self.mode
        def remember_position(event):
            if not selection:self.preferences.setdefault('markup_positions',{})[mode]=[popup.winfo_x(),popup.winfo_y()];self.save_preferences()
        grip.bind('<ButtonRelease-1>',remember_position)
        if selection:ttk.Button(frame,text=tr('复制'),width=4,command=self.copy_selection).pack(side='left',padx=3)
        from editing_features import COLORS
        for label,color in COLORS:
            image=Image.new('RGBA',(20,20));ImageDraw.Draw(image).ellipse((2,2,17,17),fill=color,outline='#77818e');photo=ImageTk.PhotoImage(image,master=popup);images.append(photo)
            def choose(c=color):
                key='drawing_color' if self.mode in ('line','rectangle') else 'highlight_color';self.preferences[key]=c;self.save_preferences()
                if not selection and hasattr(popup,'refresh_width_preview'):popup.refresh_width_preview()
                if selection and self.doc is document and getattr(self,'selection_boxes',None):
                    index,boxes=self.selection_boxes;self.doc.highlight_rects(index,boxes,c);self.refresh();self.hide_markup_palette()
            button=ttk.Button(frame,image=photo,width=0,style='Toolbar.TButton',command=lambda f=choose:self.guard(f));button.pack(side='left',padx=2);Tooltip(button,tr(label))
        if not selection and self.mode in ('marker','line','rectangle'):
            ttk.Label(frame,text=tr('宽度')+' (pt)').pack(side='left',padx=(10,3))
            width_key='marker_width' if self.mode=='marker' else 'drawing_width'
            width=tk.DoubleVar(value=self.preferences.get(width_key,16 if self.mode=='marker' else 2))
            def save_width(*args):
                try:
                    value=float(width.get())
                    if 1<=value<=60:
                        self.preferences[width_key]=value;self.save_preferences()
                        if hasattr(popup,'refresh_width_preview'):popup.refresh_width_preview()
                except (ValueError,tk.TclError):pass
            spin=ttk.Spinbox(frame,from_=1,to=60,increment=2,width=4,textvariable=width,command=save_width);spin.pack(side='left',padx=3);width.trace_add('write',save_width)
            samples=ttk.Frame(frame);samples.pack(side='left',padx=5)
            presets=(8,12,16,24,32) if self.mode=='marker' else (1,2,3,5,8)
            for value in presets:
                sample=tk.Canvas(samples,width=48,height=40,bg='white',highlightthickness=1,highlightbackground='#d5dce5',cursor='hand2')
                sample.pack(side='left',padx=2)
                sample.create_line(8,15,40,15,width=value,fill=self.preferences.get('highlight_color','#ffdf32') if mode=='marker' else self.preferences.get('drawing_color','#f15a24'),capstyle='round')
                sample.create_text(24,33,text=f'{value} pt',font=('Segoe UI',8),fill='#263445')
                sample.bind('<Button-1>',lambda event,v=value:width.set(v))
            preview=tk.Canvas(frame,width=88,height=64,bg='white',highlightthickness=1,highlightbackground='#d5dce5');preview.pack(side='left',padx=5)
            def refresh_width_preview():
                preview.delete('all')
                value=self.preferences.get(width_key,16 if mode=='marker' else 2)
                color=self.preferences.get('highlight_color','#ffdf32') if mode=='marker' else self.preferences.get('drawing_color','#f15a24')
                if mode=='rectangle':preview.create_rectangle(14,12,74,43,outline=color,width=value)
                else:preview.create_line(10,27,78,27,width=value,fill=color,capstyle='round')
                preview.create_text(44,56,text=f'{value:g} pt',font=('Segoe UI',9),fill='#263445')
                for sample in samples.winfo_children():sample.itemconfigure(1,fill=color)
            popup.refresh_width_preview=refresh_width_preview;refresh_width_preview()

        ttk.Button(frame,text='×' ,width=2,command=self.hide_markup_palette).pack(side='left',padx=3);popup.palette_images=images
        self.theme_dialog(popup);popup.update_idletasks()
        x=getattr(event,'x_root',self.canvas.winfo_rootx()+80);y=getattr(event,'y_root',self.canvas.winfo_rooty()+25)+18
        if not selection and self.mode in self.preferences.get('markup_positions',{}):x,y=self.preferences['markup_positions'][self.mode]
        popup.geometry(f'+{max(0,min(x,self.winfo_screenwidth()-popup.winfo_reqwidth()-10))}+{max(0,min(y,self.winfo_screenheight()-popup.winfo_reqheight()-10))}')
        popup.lift()
        if not selection:popup.attributes('-topmost',True)

    def highlight_options(self):
        self.require();self.mode='marker';self.hide_toolbar();self.status.set(tr('拖动画亮线；靠近文字时自动对齐'));self.show_markup_palette()
    def shape_tool(self,kind):
        self.require();self.mode=kind;self.status.set(tr('拖动绘制直线或方框'));self.show_markup_palette()
    def screen_point(self,index,x,y):
        a,b=display_point(self.doc.writer.pages[index],x,y);px,py,_,_=self.positions[index];return px+a*self.scale,py+b*self.scale
    def hover_text(self,event):
        try:
            point=self.text_point(event);self.canvas.delete('marker_cursor')
            if self.mode=='hand':self.canvas.configure(cursor='hand2');return
            if point and self.mode=='marker':
                x,y=self.canvas.canvasx(event.x),self.canvas.canvasy(event.y);self.canvas.configure(cursor='none');self.canvas.create_oval(x-5,y-5,x+5,y+5,outline=self.preferences.get('highlight_color','#ffdf32'),width=2,tags='marker_cursor');return
            if point and self.mode in ('line','rectangle'):self.canvas.configure(cursor='crosshair');return
            if point and self.mode in (None,'select','comment'):
                if self.hit_comment(point):self.canvas.configure(cursor='hand2');return
                index,x,y=point
                if any(a<=x<=c and b<=y<=d for item in self.doc.signatures(index) for a,b,c,d in [item['rect']]):self.canvas.configure(cursor='hand2');return
            over=False
            if point:
                index,x,y=point
                over=any(a<=x<=c and b<=y<=d for _,(a,b,c,d) in selectable_characters(self.doc,index))
            self.canvas.configure(cursor='xterm' if over and self.mode in (None,'select','text_highlight') else 'arrow')
        except Exception:self.canvas.configure(cursor='arrow')
    def click(self,event):
        if self.mode=='hand':
            self.canvas.scan_mark(event.x,event.y);self.canvas.configure(cursor='fleur');return
        if self.mode not in ('marker','line','rectangle'):
            self.hide_markup_palette();return self._select_click(event)
        self.clear_signature_selection()
        point=self.text_point(event)
        if point:self._markup_page=point[0];self._markup_points=[point[1:]];self.canvas.delete('markup_preview')
    def drag_text(self,event):
        if self.mode=='hand':self.canvas.scan_dragto(event.x,event.y,gain=1);self.schedule_render();return
        if self.mode not in ('marker','line','rectangle'):return self._select_drag(event)
        point=self.text_point(event)
        if not point or not getattr(self,'_markup_points',None) or point[0]!=self._markup_page:return
        points=self._markup_points
        if math.dist(points[-1],point[1:])*self.scale<2:return
        points.append(point[1:])
        if len(points)>128:points[:]=points[::2]+([points[-1]] if len(points)%2==0 else [])
        first=self.screen_point(point[0],*points[0]);last=self.screen_point(point[0],*points[-1]);self.canvas.delete('markup_preview')
        color=self.preferences.get('highlight_color','#ffdf32') if self.mode=='marker' else self.preferences.get('drawing_color','#f15a24')
        if self.mode=='rectangle':self.canvas.create_rectangle(*first,*last,outline=color,width=self.preferences.get('drawing_width',2)*self.scale,tags='markup_preview')
        elif self.mode=='line':self.canvas.create_line(*first,*last,fill=color,width=self.preferences.get('drawing_width',2)*self.scale,tags='markup_preview')
        else:
            coordinates=[coordinate for p in points for coordinate in self.screen_point(point[0],*p)]
            self.canvas.create_line(*coordinates,fill=color,width=self.preferences.get('marker_width',16)*self.scale,capstyle='round',stipple='gray50',smooth=True,tags='markup_preview')
    def finish_text(self,event):
        if self.mode=='hand':self.canvas.configure(cursor='hand2');self.schedule_render();return
        if self.mode not in ('marker','line','rectangle'):return self._finish_select(event)
        self.drag_text(event);points=getattr(self,'_markup_points',[]);self._markup_points=[];self.canvas.delete('markup_preview')
        if not points:return
        if max(math.dist(points[0],point) for point in points)*self.scale<4:
            self.select_markup_at((self._markup_page,*points[0]),event);return
        index=self._markup_page;kind=self.mode
        if kind=='marker':
            boxes=snap_stroke(selectable_characters(self.doc,index),points)
            if boxes:
                groups=[]
                for box in boxes:
                    center=(box[1]+box[3])/2
                    group=next((g for g in groups if abs(g[0]-center)<max(3,(box[3]-box[1])*.7)),None)
                    if group:group[1].append(box)
                    else:groups.append([center,[box]])
                group=max(groups,key=lambda g:len(g[1]));y=sum((b[1]+b[3])/2 for b in group[1])/len(group[1])
                height=sum(b[3]-b[1] for b in group[1])/len(group[1])
                span=max(p[1] for p in points)-min(p[1] for p in points)
                if len(group[1])>=len(boxes)*.8 and span<=max(4,height*.8) and abs(points[-1][0]-points[0][0])>span*3:
                    points=[(points[0][0],y),(points[-1][0],y)]
            self.doc.draw_shape(index,points,'marker',self.preferences.get('highlight_color','#ffdf32'),self.preferences.get('marker_width',16))
        else:self.doc.draw_shape(index,[points[0],points[-1]],kind,self.preferences.get('drawing_color','#f15a24'),self.preferences.get('drawing_width',2))
        self.refresh();self.mode=kind
