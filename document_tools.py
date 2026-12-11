"""Local Windows OCR, selectable text and explicit watermark removal."""
from pathlib import Path
from io import BytesIO
import json, re, subprocess, tempfile, sys
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from pypdf import PdfReader
from pypdf.generic import ContentStream, NameObject, ArrayObject
import pypdfium2 as pdfium
from home_thumbnails import PDFIUM_LOCK

_OCR_LANGUAGES=None

def ocr_languages(refresh=False):
    """Language tags Windows can recognize on this PC, such as ['zh-Hans-CN']."""
    global _OCR_LANGUAGES
    if _OCR_LANGUAGES is not None and not refresh:return list(_OCR_LANGUAGES)
    command="Add-Type -AssemblyName System.Runtime.WindowsRuntime;$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime];[Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages|ForEach-Object{$_.LanguageTag}"
    try:
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',command],capture_output=True,encoding='utf-8',errors='replace',timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        tags=[line.strip() for line in result.stdout.splitlines() if re.fullmatch(r'[A-Za-z]{2,3}(-[A-Za-z0-9]+)*',line.strip())]
    except Exception:tags=[]
    if tags:_OCR_LANGUAGES=tags
    return tags

def best_ocr_language(preferred,installed=None):
    """The requested language when installed, else the closest installed one."""
    installed=ocr_languages() if installed is None else installed
    if not installed or preferred in installed:return preferred
    base=preferred.split('-')[0].lower()
    return next((tag for tag in installed if tag.split('-')[0].lower()==base),installed[0])

def recognize(image,language='en-US'):
    language=best_ocr_language(language)
    script=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))/'assets/windows_ocr.ps1'
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/'scan.png';image.convert('RGB').save(path)
        result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(script),'-ImagePath',str(path),'-LanguageTag',language],capture_output=True,encoding='utf-8',errors='replace',timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:
        # PowerShell appends a console-encoded stack trace; keep only its message.
        from i18n import tr
        message=next((line.strip() for line in result.stderr.splitlines() if line.strip()),'')
        if 'OCR language not installed' in result.stderr:raise ValueError(tr('Windows 未安装 {0} 的文字识别语言包。请在“设置 > 时间和语言 > 语言和区域”中添加该语言并勾选“光学字符识别”。').format(language))
        raise ValueError(tr('文字识别失败：')+message[:300])
    return json.loads(result.stdout)

def add_ocr_layer(doc,index,words,image_size,language):
    doc.ensure_allowed('modify');page=doc.writer.pages[index]
    if page.rotation or page.cropbox!=page.mediabox:raise ValueError('OCR requires an unrotated, uncropped page.')
    w,h=float(page.mediabox.width),float(page.mediabox.height);sx,sy=w/image_size[0],h/image_size[1]
    output=BytesIO();c=canvas.Canvas(output,pagesize=(w,h))
    font='STSong-Light' if language.startswith('zh') else 'HeiseiMin-W3' if language.startswith('ja') else 'Helvetica'
    count=0
    for word in words:
        text=word['text'];size=max(1,word['height']*sy)
        if not text:continue
        obj=c.beginText(word['x']*sx,h-(word['y']+word['height'])*sy+size*.15)
        obj.setFont(font,size);obj.setTextRenderMode(3)
        width=pdfmetrics.stringWidth(text,font,size)
        if width:obj.setHorizScale(word['width']*sx/width*100)
        obj.textOut(text);c.drawText(obj);count+=1
    if not count:return 0
    c.save();doc.checkpoint();page.merge_page(PdfReader(output).pages[0]);getattr(doc,'ocr_cache',{}).pop(index,None);return count

def characters(doc,index):
    doc.ensure_allowed('copy');values=[]
    cache=getattr(doc,'_native_text_cache',{})
    if index in cache:return cache[index]
    with PDFIUM_LOCK, pdfium.PdfDocument(doc.data()) as pdf:
        page=pdf[index];text=page.get_textpage()
        try:
            for n in range(text.count_chars()):
                char=text.get_text_range(n,1)
                if char and char not in ('\r','\n','\x00'):values.append((char,tuple(text.get_charbox(n))))
        finally:text.close();page.close()
    cache[index]=values;return values

def pdf_point(page,x,y):
    box=page.cropbox;w,h=float(box.width),float(box.height);rotation=page.rotation%360
    a,b={0:(x,h-y),90:(y,x),180:(w-x,y),270:(w-y,h-x)}[rotation]
    return a+float(box.left),b+float(box.bottom)

def display_point(page,x,y):
    box=page.cropbox;x-=float(box.left);y-=float(box.bottom);w,h=float(box.width),float(box.height)
    return {0:(x,h-y),90:(y,x),180:(w-x,y),270:(h-y,w-x)}[page.rotation%360]

def selectable_characters(doc,index):
    native=characters(doc,index);cached=getattr(doc,'ocr_cache',{}).get(index)
    if not cached:return native
    page=doc.writer.pages[index];w,h=doc.page_sizes()[index];iw,ih=cached['image_size'];values=list(native)
    for word in cached['words']:
        a,b=word['x']*w/iw,word['y']*h/ih;c,d=(word['x']+word['width'])*w/iw,(word['y']+word['height'])*h/ih
        corners=[pdf_point(page,x,y) for x,y in ((a,b),(c,b),(a,d),(c,d))];box=(min(p[0] for p in corners),min(p[1] for p in corners),max(p[0] for p in corners),max(p[1] for p in corners))
        if any(n[0]<=((box[0]+box[2])/2)<=n[2] and n[1]<=((box[1]+box[3])/2)<=n[3] for _,n in native):continue
        values.append((word['text']+' ',box))
    return values

def text_runs(values):
    """Runs of characters in reading order: [{'left','right','bottom','top','chars'}]."""
    solid=[item for item in values if item[1][3]-item[1][1]>.5]
    lines=[]
    for item in sorted(solid,key=lambda v:-(v[1][1]+v[1][3])/2):
        box=item[1];middle=(box[1]+box[3])/2;height=box[3]-box[1]
        line=next((l for l in lines if abs((l['bottom']+l['top'])/2-middle)<.6*max(l['top']-l['bottom'],height)),None)
        if line is None:lines.append({'bottom':box[1],'top':box[3],'chars':[item]})
        else:line['bottom']=min(line['bottom'],box[1]);line['top']=max(line['top'],box[3]);line['chars'].append(item)
    if not lines:return []
    for item in values:
        box=item[1]
        if box[3]-box[1]>.5:continue
        middle=(box[1]+box[3])/2;line=min(lines,key=lambda l:abs((l['bottom']+l['top'])/2-middle))
        if line['bottom']-2<=middle<=line['top']+2:line['chars'].append(item)
    runs=[]
    for line in sorted(lines,key=lambda l:-(l['bottom']+l['top'])/2):
        height=line['top']-line['bottom'];run=None
        for item in sorted(line['chars'],key=lambda v:v[1][0]):
            box=item[1]
            if run is not None and box[0]-run['right']<=max(6,height*2.5):run['right']=max(run['right'],box[2]);run['chars'].append(item)
            else:
                run={'left':box[0],'right':box[2],'bottom':line['bottom'],'top':line['top'],'chars':[item]};runs.append(run)
    return runs

def select_flow(values,start,end):
    """Characters between two points in reading order, as a text editor selects.

    Returns (text, [(char, box), ...]); each box is stretched to its line's
    height so the result can be drawn or highlighted as even bands.
    """
    runs=text_runs(values)
    if not runs:return '',[]
    def locate(point):
        x,y=point
        def distance(run):
            dx=max(run['left']-x,0,x-run['right']);dy=max(run['bottom']-y,0,y-run['top'])
            return dy*3+dx
        return min(range(len(runs)),key=lambda n:distance(runs[n]))
    first,last=locate(start),locate(end)
    if first>last or (first==last and start[0]>end[0]):first,last,start,end=last,first,end,start
    def centre(item):return (item[1][0]+item[1][2])/2
    if first==last:chosen=[(first,[item for item in runs[first]['chars'] if start[0]<=centre(item)<=end[0]])]
    else:
        left=min(runs[first]['left'],runs[last]['left']);right=max(runs[first]['right'],runs[last]['right'])
        chosen=[(first,[item for item in runs[first]['chars'] if centre(item)>=start[0]])]
        # Lines in between count only when they sit in the same column.
        chosen+=[(n,list(runs[n]['chars'])) for n in range(first+1,last) if runs[n]['right']>=left and runs[n]['left']<=right]
        chosen.append((last,[item for item in runs[last]['chars'] if centre(item)<=end[0]]))
    parts=[];picked=[]
    for number,items in chosen:
        if not items:continue
        run=runs[number];parts.append(''.join(text for text,_ in items).rstrip())
        picked+=[(text,(box[0],run['bottom'],box[2],run['top'])) for text,box in items]
    return '\n'.join(parts),picked

def select_characters(values,rect):
    x0,y0,x1,y1=rect
    return [(text,box) for text,box in values if x0<=(box[0]+box[2])/2<=x1 and y0<=(box[1]+box[3])/2<=y1]

def remove_watermarks(doc,indices,text='',tagged=True):
    """Remove exact text runs and /Artifact watermark marked-content blocks."""
    doc.ensure_allowed('modify');plans=[];count=0
    for index in indices:
        page=doc.writer.pages[index];stream=page.get_contents()
        if stream is None:continue
        stream=ContentStream(stream,doc.writer);ops=[];skip_depth=0;remove_text=set();text_starts=set();block=[]
        # Match whole text objects, so unrelated text in the same line is retained.
        for position,(operands,operator) in enumerate(stream.operations):
            if operator==b'BT':block=[]
            elif operator in (b'Tj',b'TJ',b"'",b'"'):
                value=operands[-1];parts=value if isinstance(value,ArrayObject) else [value]
                block.append((position,''.join(str(v) for v in parts if isinstance(v,str))))
            elif operator==b'ET' and text and ''.join(value for _,value in block).strip()==text.strip():
                remove_text.update(position for position,_ in block)
                if block:text_starts.add(block[0][0])
                block=[]
        for position,(operands,operator) in enumerate(stream.operations):
            if skip_depth:
                if operator in (b'BDC',b'BMC'):skip_depth+=1
                elif operator==b'EMC':skip_depth-=1
                continue
            if tagged and operator==b'BDC' and len(operands)>1 and str(operands[0])=='/Artifact':
                props=operands[1]
                if isinstance(props,NameObject):
                    resources=page.get('/Resources',{})
                    if hasattr(resources,'get_object'):resources=resources.get_object()
                    properties=resources.get('/Properties',{})
                    if hasattr(properties,'get_object'):properties=properties.get_object()
                    props=properties.get(props,{})
                if hasattr(props,'get_object'):props=props.get_object()
                if hasattr(props,'get') and str(props.get('/Subtype',''))=='/Watermark':skip_depth=1;count+=1;continue
            if position in remove_text:
                # Keep font/position operators for any later text objects.
                if operator==b'TJ':operands[-1]=ArrayObject()
                else:
                    from pypdf.generic import TextStringObject
                    operands[-1]=TextStringObject('')
                if position in text_starts:count+=1
            ops.append((operands,operator))
        annotations=page.get('/Annots',[])
        if hasattr(annotations,'get_object'):annotations=annotations.get_object()
        keep=[ref for ref in annotations if not(tagged and str(ref.get_object().get('/Subtype',''))=='/Watermark')]
        count+=len(annotations)-len(keep);stream.operations=ops;plans.append((page,stream,keep))
    if count:
        doc.checkpoint()
        for page,stream,keep in plans:
            page.replace_contents(stream)
            if '/Annots' in page:page[NameObject('/Annots')]=ArrayObject(keep)
    return count
