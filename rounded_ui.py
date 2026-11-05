"""Quiet, rounded control surfaces with restrained depth and clear feedback."""
from PIL import Image,ImageDraw,ImageTk
from tkinter import ttk

def blend(first,second,amount):
    """Mix theme colors without relying on a particular light or dark palette."""
    values=[]
    for i in (1,3,5):
        a=int(first[i:i+2],16);b=int(second[i:i+2],16)
        values.append(round(a+(b-a)*amount))
    return '#'+''.join(f'{v:02x}' for v in values)

def rounded_styles(owner,palette):
    style=ttk.Style(owner);serial=getattr(owner,'_rounded_serial',0)+1;owner._rounded_serial=serial
    images=[]
    def surface(fill,border,size=36,pressed=False,raised=True):
        scale=4;image=Image.new('RGBA',(size*scale,size*scale));draw=ImageDraw.Draw(image)
        # A one-pixel lower edge gives controls depth without increasing their size.
        radius=7*scale;edge=scale
        if raised and not pressed:
            shadow=blend(palette['bg'],palette['text'],.14)
            draw.rounded_rectangle((edge,edge+scale,size*scale-edge-1,size*scale-edge-1),radius=radius,fill=shadow)
        draw.rounded_rectangle((edge,edge,size*scale-edge-1,size*scale-edge-scale-1),radius=radius,fill=fill,outline=border,width=scale)
        photo=ImageTk.PhotoImage(image.resize((size,size),Image.Resampling.LANCZOS),master=owner);images.append(photo);return photo
    for name,accent in [('TButton',False),('Accent.TButton',True),('Toolbar.TButton',False),('ToolText.TButton',False),('Toolbar.TMenubutton',False),('Tab.TButton',False),('TabClose.TButton',False)]:
        quiet=name in ('ToolText.TButton','Tab.TButton','TabClose.TButton')
        size=26 if name=='Tab.TButton' else 22 if name=='TabClose.TButton' else 32 if name.startswith('Toolbar.') or name=='ToolText.TButton' else 36
        # Sidebar icons use the surface foreground, including custom themes.
        # Keep their quiet button surface paired with that same contrast role.
        fill=palette['accent'] if accent else palette['bg'] if quiet and name!='ToolText.TButton' else palette['surface']
        edge=palette['accent'] if accent else fill if quiet else blend(palette['surface'],palette['text'],.14)
        hover=palette['active'] if accent else blend(fill,palette['accent'],.09)
        pressed_fill=blend(palette['active'],palette['text'],.07) if accent else palette['selection']
        base=surface(fill,edge,size,raised=not quiet)
        active=surface(hover,hover if quiet else palette['accent'] if accent else blend(edge,palette['accent'],.35),size,raised=not quiet)
        pressed=surface(pressed_fill,pressed_fill if quiet else palette['accent'],size,pressed=True)
        focused=surface(fill,palette['accent'],size,raised=not quiet)
        selected=surface(palette['selection'],blend(palette['selection'],palette['accent'],.3),size,raised=True)
        disabled=surface(blend(fill,palette['bg'],.65),fill if quiet else blend(palette['surface'],palette['text'],.07),size,raised=not quiet)
        element=f'Rounded{serial}{name}'
        style.element_create(element,'image',base,('disabled',disabled),('pressed',pressed),('selected',selected),('active',active),('focus',focused),border=8,padding=0,sticky='nsew')
        prefix='Menubutton' if 'Menubutton' in name else 'Button'
        style.layout(name,[(element,{'sticky':'nsew','children':[(prefix+'.padding',{'sticky':'nsew','children':[(prefix+'.label',{'sticky':'nsew'})]})]})])
        style.configure(name,padding=(12,7),font=('Segoe UI',10),foreground=palette['accent_text'] if accent else palette['text'],anchor='center',borderwidth=0)
        # Each derived style needs its own mapping: the accent parent's active
        # foreground can otherwise hide Office Colorful's toolbar icons/labels.
        from themes import readable
        style.map(name,foreground=[('disabled',palette['muted']),('pressed',readable(pressed_fill)),('selected',readable(palette['selection'])),('active',readable(hover))])
    style.configure('Toolbar.TButton',width=0,padding=(4,4));style.configure('ToolText.TButton',width=0,padding=(10,4),anchor='w',background=palette['bg'])
    style.configure('Toolbar.TMenubutton',width=0,padding=(8,4))
    style.configure('Tab.TButton',width=0,padding=(10,3),anchor='w',background=palette['bg'])
    style.configure('TabClose.TButton',width=0,padding=(3,2),anchor='center',background=palette['bg'])
    # Keep Tcl image references alive for the installed style elements.
    owner._rounded_images=getattr(owner,'_rounded_images',[])+images
