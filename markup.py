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
    def close_markup_palette(self):
        """Closing the strip also puts its tool away."""
        if hasattr(self,'cancel_tool'):self.cancel_tool()
        self.hide_markup_palette()
    def show_markup_palette(self,event=None,selection=False):
        """The floating strip of tool options: colours, and line width where it applies."""
        from editing_features import COLORS
        from themes import readable
        document=self.doc;self.hide_markup_palette();popup=tk.Toplevel(self);self.markup_popup=popup;popup.withdraw();popup.overrideredirect(selection);popup.transient(self)
        mode=self.mode;highlighting=mode in ('marker','text_highlight');drawing=mode in ('line','rectangle');p=self.palette()
        popup.title(tr('高亮' if highlighting else {'line':'直线','rectangle':'方框'}.get(mode,'编辑工具')));popup.resizable(False,False);popup.protocol('WM_DELETE_WINDOW',self.hide_markup_palette if selection else self.close_markup_palette)
        if not selection:
            try:popup.attributes('-toolwindow',True)
            except tk.TclError:pass
        frame=ttk.Frame(popup,padding=(8,6));frame.pack();images=popup.palette_images=[]
        place_key='highlight' if highlighting else mode
        grip=ttk.Label(frame,text='⋮⋮',cursor='fleur',foreground=p['muted']);grip.pack(side='left',padx=(0,6))
        grip.bind('<Button-1>',lambda e:setattr(popup,'drag_offset',(e.x_root-popup.winfo_x(),e.y_root-popup.winfo_y())))
        grip.bind('<B1-Motion>',lambda e:popup.geometry(f'+{max(0,e.x_root-popup.drag_offset[0])}+{max(0,e.y_root-popup.drag_offset[1])}'))
        def remember_position(event):
            if not selection:self.preferences.setdefault('palette_positions',{})[place_key]=[popup.winfo_x(),popup.winfo_y()];self.save_preferences()
        grip.bind('<ButtonRelease-1>',remember_position)
        def divider():tk.Frame(frame,width=1,height=24,bg=p['rail']).pack(side='left',padx=10)
        if selection:ttk.Button(frame,text=tr('复制'),width=4,command=self.copy_selection).pack(side='left',padx=(0,6))
        if highlighting and not selection:
            # One tool, two ways to mark: follow the text, or draw freely.
            popup.kind_buttons={}
            def switch(kind):
                self.preferences['highlight_kind']=kind;self.save_preferences();self.highlight_options()
            for kind,label,tip in [('text','文字','沿文字逐行高亮'),('marker','画笔','自由涂画，适合图片和扫描件')]:
                button=ttk.Button(frame,text=tr(label),style='Toolbar.TButton',command=lambda k=kind:self.guard(lambda:switch(k)));button.pack(side='left',padx=1);Tooltip(button,tr(tip))
                button.configure(padding=(10,4));button.state(['selected'] if (kind=='marker')==(mode=='marker') else ['!selected']);popup.kind_buttons[kind]=button
            divider()
        colour_key='drawing_color' if drawing else 'highlight_color'
        def swatch(color,chosen):
            art=Image.new('RGBA',(104,104));pen=ImageDraw.Draw(art)
            if chosen:pen.ellipse((4,4,99,99),outline=p['accent'],width=10)
            pen.ellipse((24,24,79,79),fill=color,outline='#00000030',width=3)
            photo=ImageTk.PhotoImage(art.resize((26,26),Image.Resampling.LANCZOS),master=popup);images.append(photo);return photo
        popup.colour_buttons={}
        def mark_colours():
            current=str(self.preferences.get(colour_key,'#f15a24' if drawing else '#ffdf32')).lower()
            for color,button in popup.colour_buttons.items():
                photo=swatch(color,not selection and color.lower()==current);button.configure(image=photo);button.swatch=photo
        for label,color in COLORS:
            def choose(c=color):
                self.preferences[colour_key]=c;self.save_preferences()
                if selection:
                    if self.doc is document and getattr(self,'selection_boxes',None):
                        index,boxes=self.selection_boxes;self.doc.highlight_rects(index,boxes,c);self.refresh();self.hide_markup_palette()
                    return
                mark_colours()
                if hasattr(popup,'refresh_widths'):popup.refresh_widths()
            button=ttk.Button(frame,width=0,style='Toolbar.TButton',command=lambda f=choose:self.guard(f));button.pack(side='left',padx=1);button.configure(padding=(2,2));Tooltip(button,tr(label));popup.colour_buttons[color]=button
        mark_colours()
        if not selection and mode in ('marker','line','rectangle'):
            divider()
            width_key='marker_width' if mode=='marker' else 'drawing_width';fallback=10 if mode=='marker' else 2
            presets=(6,10,14,20) if mode=='marker' else (1,2,3,5)
            popup.width_buttons={}
            def chip(value):
                # Drawn four times larger and reduced, so thin and thick strokes both stay smooth.
                color=self.preferences.get(colour_key,'#ffdf32' if mode=='marker' else '#f15a24')
                art=Image.new('RGBA',(176,104));pen=ImageDraw.Draw(art);thick=max(4,int(min(value,20)*(3.4 if mode=='marker' else 4)))
                if mode=='rectangle':pen.rounded_rectangle((44,26,132,78),radius=8,outline=color,width=thick)
                else:
                    pen.line((40,52,136,52),fill=color,width=thick)
                    for x in (40,136):pen.ellipse((x-thick/2,52-thick/2,x+thick/2,52+thick/2),fill=color)
                photo=ImageTk.PhotoImage(art.resize((44,26),Image.Resampling.LANCZOS),master=popup);images.append(photo);return photo
            def refresh_widths():
                current=float(self.preferences.get(width_key,fallback))
                for value,button in popup.width_buttons.items():
                    photo=chip(value);button.configure(image=photo);button.chip=photo;button.state(['selected'] if abs(value-current)<.01 else ['!selected'])
                try:shown=float(width.get())
                except (ValueError,tk.TclError):shown=None
                if shown!=current and popup.focus_get() is not spin:width.set(f'{current:g}')
            def set_width(value):
                self.preferences[width_key]=float(value);self.save_preferences();refresh_widths()
            for value in presets:
                button=ttk.Button(frame,width=0,style='Toolbar.TButton',command=lambda v=value:self.guard(lambda:set_width(v)));button.pack(side='left',padx=1);button.configure(padding=(2,2));Tooltip(button,f'{value} pt');popup.width_buttons[value]=button
            width=tk.StringVar(master=popup,value=f"{float(self.preferences.get(width_key,fallback)):g}")
            def typed(*args):
                try:value=float(width.get())
                except (ValueError,tk.TclError):return
                if 1<=value<=40 and value!=float(self.preferences.get(width_key,fallback)):set_width(value)
            spin=ttk.Spinbox(frame,from_=1,to=40,increment=1,width=4,textvariable=width,command=typed);spin.pack(side='left',padx=(8,2));Tooltip(spin,tr('宽度')+' (pt)')
            width.trace_add('write',typed);ttk.Label(frame,text='pt',foreground=p['muted']).pack(side='left')
            popup.refresh_widths=refresh_widths;popup.width_value=width;refresh_widths()
        if selection:ttk.Button(frame,text='×',width=2,style='Toolbar.TButton',command=self.hide_markup_palette).pack(side='left',padx=(6,0))
        popup._keep_position=True;self.theme_dialog(popup);popup.update_idletasks()
        if selection:x=getattr(event,'x_root',self.canvas.winfo_rootx()+80);y=getattr(event,'y_root',self.canvas.winfo_rooty()+25)+18
        elif place_key in self.preferences.get('palette_positions',{}):x,y=self.preferences['palette_positions'][place_key]
        else:
            # Along the bottom of the page area, clear of the text being marked.
            x=self.canvas.winfo_rootx()+(self.canvas.winfo_width()-popup.winfo_reqwidth())//2
            y=self.canvas.winfo_rooty()+self.canvas.winfo_height()-popup.winfo_reqheight()-70
        popup.geometry(f'+{max(0,min(x,self.winfo_screenwidth()-popup.winfo_reqwidth()-10))}+{max(0,min(y,self.winfo_screenheight()-popup.winfo_reqheight()-10))}')
        # Shown only once placed, so it never flashes in the wrong spot.
        popup.deiconify();popup.lift()
        if not selection:popup.attributes('-topmost',True)

    def highlight_options(self):
        """Highlight tool: follows text by default, or draws freely with the marker."""
        self.require();self.hide_toolbar()
        if self.preferences.get('highlight_kind','text')=='marker':self.mode='marker';self.status.set(tr('拖动画亮线；靠近文字时自动对齐'))
        else:self.mode='text_highlight';self.status.set(tr('拖动选择文字并高亮'))
        self.show_markup_palette()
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
            # The highlight strip stays while passages are marked one after another.
            if self.mode!='text_highlight':self.hide_markup_palette()
            return self._select_click(event)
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
            # Tk cannot draw translucent lines, so the stroke is painted as an image.
            width=max(2,self.preferences.get('marker_width',10)*self.scale);pad=width/2+2
            xs,ys=coordinates[0::2],coordinates[1::2];left,top=min(xs)-pad,min(ys)-pad
            size=(int(max(xs)-left+pad)+1,int(max(ys)-top+pad)+1);mask=Image.new('L',size,0);pen=ImageDraw.Draw(mask)
            path=[(px-left,py-top) for px,py in zip(xs,ys)]
            # Drawn on a mask so the round ends do not darken where they overlap the line.
            pen.line(path,fill=140,width=int(width),joint='curve')
            for px,py in (path[0],path[-1]):pen.ellipse((px-width/2,py-width/2,px+width/2,py+width/2),fill=140)
            art=Image.new('RGBA',size,tuple(int(color.lstrip('#')[i:i+2],16) for i in (0,2,4))+(0,));art.putalpha(mask)
            self._markup_preview_image=ImageTk.PhotoImage(art,master=self);self.canvas.create_image(left,top,image=self._markup_preview_image,anchor='nw',tags='markup_preview')
    def finish_text(self,event):
        if self.mode=='hand':self.canvas.configure(cursor='hand2');self.schedule_render();return
        if self.mode not in ('marker','line','rectangle'):return self._finish_select(event)
        self.drag_text(event);points=getattr(self,'_markup_points',[]);self._markup_points=[];self.canvas.delete('markup_preview')
        if not points:return
        if max(math.dist(points[0],point) for point in points)*self.scale<4:
            self.select_markup_at((self._markup_page,*points[0]),event);return
        index=self._markup_page;kind=self.mode
        snapped=None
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
                    low=min(b[1] for b in group[1]);high=max(b[3] for b in group[1]);y=(low+high)/2
                    points=[(points[0][0],y),(points[-1][0],y)];snapped=max(6,min(48,(high-low)*1.12))
            self.doc.draw_shape(index,points,'marker',self.preferences.get('highlight_color','#ffdf32'),snapped or self.preferences.get('marker_width',10))
        else:self.doc.draw_shape(index,[points[0],points[-1]],kind,self.preferences.get('drawing_color','#f15a24'),self.preferences.get('drawing_width',2))
        self.refresh();self.mode=kind
