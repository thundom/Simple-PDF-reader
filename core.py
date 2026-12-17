"""Local PDF operations. No network requests; passwords never persisted."""
from io import BytesIO
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Highlight, Text
from pypdf.generic import ByteStringObject, ArrayObject, FloatObject, NameObject, DictionaryObject, DecodedStreamObject, TextStringObject, NumberObject
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.lib.utils import ImageReader
import pypdfium2 as pdfium
from home_thumbnails import PDFIUM_LOCK

pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
pdfmetrics.registerFont(UnicodeCIDFont('HeiseiMin-W3'))


class PasswordRequired(ValueError):
    pass


def merge_line_rects(rects):
    """Join character boxes into one (left, bottom, right, top) band per run of text.

    Boxes on the same line share the line's full height, so a highlight does
    not step up and down with each glyph. A wide gap starts a new band, which
    keeps two columns on the same baseline apart.
    """
    boxes=[(min(a,c),min(b,d),max(a,c),max(b,d)) for a,b,c,d in rects]
    solid=[box for box in boxes if box[3]-box[1]>.5 and box[2]-box[0]>0]
    if not solid:return []
    lines=[]
    for box in sorted(solid,key=lambda r:-(r[1]+r[3])/2):
        middle=(box[1]+box[3])/2;height=box[3]-box[1]
        line=next((l for l in lines if abs((l[1]+l[3])/2-middle)<.6*max(l[3]-l[1],height)),None)
        if line is None:lines.append([box[0],box[1],box[2],box[3],[box]])
        else:
            line[1]=min(line[1],box[1]);line[3]=max(line[3],box[3]);line[4].append(box)
    # Spaces have no height of their own; they belong to the line they sit on.
    for box in boxes:
        if box in solid or box[2]<=box[0]:continue
        middle=(box[1]+box[3])/2
        line=min(lines,key=lambda l:abs((l[1]+l[3])/2-middle))
        if line[1]-2<=middle<=line[3]+2:line[4].append(box)
    bands=[]
    for _,bottom,_,top,members in lines:
        height=top-bottom;pad=height*.08;run=None
        for box in sorted(members,key=lambda r:r[0]):
            if run is not None and box[0]-run[1]<=max(6,height*2.5):run[1]=max(run[1],box[2])
            else:
                if run:bands.append((run[0],bottom-pad,run[1],top+pad))
                run=[box[0],box[2]]
        bands.append((run[0],bottom-pad,run[1],top+pad))
    return bands


def read_pdf(path, password=''):
    reader = PdfReader(BytesIO(Path(path).read_bytes()))
    reader._simplepdf_owner=True;reader._simplepdf_requires_password=False
    if reader.is_encrypted:
        reader._simplepdf_requires_password=not bool(reader.decrypt(''))
        result=reader.decrypt(password)
        if not result:raise PasswordRequired('密码错误或需要密码')
        reader._simplepdf_owner=int(result)==2
    if not reader.pages:
        raise ValueError('PDF 没有页面')
    return reader


class Document:
    def __init__(self, path, password=''):
        self.path = Path(path)
        self._open_password=password
        reader = read_pdf(path, password)
        self.source_reader = reader
        self.writer = PdfWriter()
        self.writer.clone_document_from_reader(reader)
        self.dirty = False
        self.history = [];self.future=[]
        self.ocr_cache={};self._native_text_cache={};self._data_cache=None;self._size_cache=None
        from cert_sign import count
        self.digital_signatures = count(reader)

    def signing_data(self):
        """The bytes to sign: the file on disk when nothing changed, so earlier signatures stay valid; otherwise the current state."""
        if not self.dirty and not self.ocr_cache and self.path.exists():
            return self.path.read_bytes()
        fd, temporary = tempfile.mkstemp(suffix='.pdf')
        os.close(fd)
        dirty = self.dirty
        try:
            self.save(temporary, preserve_original_security=True)
            return Path(temporary).read_bytes()
        finally:
            self.dirty = dirty
            if os.path.exists(temporary):
                os.unlink(temporary)

    def ensure_allowed(self,operation):
        from i18n import tr
        reader=self.source_reader
        if not reader.is_encrypted or getattr(reader,'_simplepdf_owner',False):return
        if operation=='security':raise ValueError(tr('请使用权限密码重新打开文件后修改安全设置或解密另存'))
        bits={'print':(3,),'print_high':(3,12),'modify':(4,),'copy':(5,),'annotate':(6,),'forms':(6,9),'assemble':(11,)}[operation]
        mask=int(reader.trailer['/Encrypt'].get('/P',0)) & 0xffffffff
        allowed=any(mask & (1<<(bit-1)) for bit in bits) if operation=='forms' else all(mask & (1<<(bit-1)) for bit in bits)
        if not allowed:raise ValueError(tr('PDF 安全权限不允许此操作；如有权限，请用权限密码重新打开'))

    def __len__(self):
        return len(self.writer.pages)

    def data(self):
        if self._data_cache is not None:return self._data_cache
        out = BytesIO()
        self.writer.write(out)
        self._data_cache=out.getvalue();return self._data_cache

    def checkpoint(self):
        self.future.clear()
        self.history.append(self.data())
        self.history = self.history[-10:]
        self.dirty = True
        self._data_cache=None;self._size_cache=None;self._native_text_cache.clear()

    def replace(self, writer):
        """Swap in a rewritten document (Edit PDF) as one undoable step."""
        self.checkpoint()
        self.writer = writer

    def undo(self):
        if not self.history:
            return
        self.future.append(self.data())
        self.writer = PdfWriter(clone_from=BytesIO(self.history.pop()))
        self.dirty = True
        self._data_cache=None;self._size_cache=None;self._native_text_cache.clear()

    def redo(self):
        if not self.future:return
        self.history.append(self.data());self.history=self.history[-10:]
        self.writer=PdfWriter(clone_from=BytesIO(self.future.pop()));self.dirty=True
        self._data_cache=None;self._size_cache=None;self._native_text_cache.clear()

    def render(self, index, scale=1):
        # Form fields and certificate signatures are widgets, drawn only with a form environment.
        forms = '/AcroForm' in self.writer._root_object
        with PDFIUM_LOCK, pdfium.PdfDocument(self.data()) as pdf:
            if forms:
                try:pdf.init_forms()
                except Exception:forms = False
            page = pdf[index]
            bitmap = page.render(scale=scale,draw_annots=True,may_draw_forms=forms)
            try:
                return bitmap.to_pil().copy()
            finally:
                bitmap.close()
                page.close()

    def page_sizes(self):
        if self._size_cache is not None:return self._size_cache
        with PDFIUM_LOCK, pdfium.PdfDocument(self.data()) as pdf:
            sizes = []
            for i in range(len(pdf)):
                page = pdf[i]
                sizes.append(page.get_size())
                page.close()
            self._size_cache=sizes;return sizes

    def split(self, directory, groups):
        directory = Path(directory)
        if not groups or any(not group or any(i<0 or i>=len(self) for i in group) for group in groups):
            raise ValueError('分割页码无效')
        targets = [directory/f'{self.path.stem}-part-{i+1:03}.pdf' for i in range(len(groups))]
        if any(path.exists() for path in targets):
            raise ValueError('目标目录已有同名分割文件，请选择另一个目录')
        for path,group in zip(targets,groups): self.save(path,indices=group)
        return targets

    def rotate(self, index, angle=90):
        self.ensure_allowed('assemble')
        if angle not in (-90,90,180): raise ValueError("Invalid rotation")
        self.checkpoint()
        self.writer.pages[index].rotate(angle)
        self.ocr_cache.clear()

    def delete(self, index):
        self.ensure_allowed('assemble')
        if len(self) <= 1:
            raise ValueError('至少保留一页')
        self.checkpoint()
        self.writer.remove_page(index)
        self.ocr_cache.clear()

    def append(self, path, password=''):
        self.ensure_allowed('assemble')
        reader = read_pdf(path, password)
        self.checkpoint()
        self.writer.append(reader)

    def add_text(self, index, text, x, y, size=14,font='STSong-Light'):
        self.ensure_allowed('modify')
        page = self.writer.pages[index]
        self.checkpoint()
        page.transfer_rotation_to_content()
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        stream = BytesIO()
        c = canvas.Canvas(stream, pagesize=(w, h))
        c.setFont(font, size)
        c.drawString(x, y, text)
        c.save()
        page.merge_page(PdfReader(stream).pages[0])

    def highlight(self, index, rect, color="#ffff00"):
        self.highlight_rects(index,[rect],color)

    def highlight_rects(self,index,rects,color='#ffff00'):
        """Highlight text boxes as one annotation with an even band per line."""
        self.ensure_allowed('annotate')
        bands=merge_line_rects(rects)
        if not bands:return
        self.checkpoint()
        left=min(b[0] for b in bands);bottom=min(b[1] for b in bands);right=max(b[2] for b in bands);top=max(b[3] for b in bands)
        quads=ArrayObject([FloatObject(v) for x1,y1,x2,y2 in bands for v in (x1,y2,x2,y2,x1,y1,x2,y1)])
        annotation=Highlight(rect=(left,bottom,right,top),quad_points=quads)
        annotation[NameObject('/C')]=ArrayObject([FloatObject(int(color.lstrip('#')[i:i+2],16)/255) for i in (0,2,4)])
        annotation[NameObject('/F')]=NumberObject(4)
        # An explicit appearance keeps the colour and blending the same in every viewer.
        stream=BytesIO();drawing=canvas.Canvas(stream,pagesize=(right-left,top-bottom))
        drawing.setFillColor(color);drawing.setBlendMode('Multiply')
        for x1,y1,x2,y2 in bands:
            radius=min(2.5,(y2-y1)/4,(x2-x1)/2)
            drawing.roundRect(x1-left,y1-bottom,x2-x1,y2-y1,radius,stroke=0,fill=1)
        drawing.save();appearance_page=PdfReader(stream).pages[0];appearance=DecodedStreamObject();appearance.set_data(appearance_page.get_contents().get_data())
        appearance.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Form'),NameObject('/BBox'):ArrayObject([FloatObject(v) for v in (0,0,right-left,top-bottom)]),NameObject('/Resources'):appearance_page['/Resources'].clone(self.writer)})
        annotation[NameObject('/AP')]=DictionaryObject({NameObject('/N'):self.writer._add_object(appearance)})
        self.writer.add_annotation(index,annotation)

    def comment(self,index,text,x,y):
        self.ensure_allowed('annotate')
        self.checkpoint()
        self.writer.add_annotation(index,Text(rect=(x,y,x+22,y+22),text=text,open=False))

    def draw_shape(self,index,points,kind,color='#f15a24',width=2):
        self.ensure_allowed('annotate');self.checkpoint()
        bounds=[min(p[0] for p in points)-width,min(p[1] for p in points)-width,max(p[0] for p in points)+width,max(p[1] for p in points)+width]
        annotation=DictionaryObject({NameObject('/Type'):NameObject('/Annot'),NameObject('/Subtype'):NameObject({'line':'/Line','rectangle':'/Square','marker':'/Ink'}[kind]),NameObject('/Rect'):ArrayObject([FloatObject(v) for v in bounds]),NameObject('/F'):NumberObject(4),NameObject('/C'):ArrayObject([FloatObject(int(color.lstrip('#')[i:i+2],16)/255) for i in (0,2,4)]),NameObject('/BS'):DictionaryObject({NameObject('/W'):FloatObject(width),NameObject('/S'):NameObject('/S')})})
        if kind=='rectangle':annotation[NameObject('/RD')]=ArrayObject([FloatObject(width) for _ in range(4)])
        if kind=='line':annotation[NameObject('/L')]=ArrayObject([FloatObject(v) for point in (points[0],points[-1]) for v in point])
        elif kind=='marker':
            annotation[NameObject('/CA')]=FloatObject(.65);annotation[NameObject('/InkList')]=ArrayObject([ArrayObject([FloatObject(v) for point in points for v in point])])
        stream=BytesIO();drawing=canvas.Canvas(stream,pagesize=(bounds[2]-bounds[0],bounds[3]-bounds[1]))
        drawing.setStrokeColor(color);drawing.setLineWidth(width);drawing.setLineCap(1);drawing.setLineJoin(1)
        if kind=='marker':drawing.setStrokeAlpha(.65);drawing.setBlendMode('Multiply')
        if kind=='rectangle':drawing.rect(points[0][0]-bounds[0],points[0][1]-bounds[1],points[-1][0]-points[0][0],points[-1][1]-points[0][1],stroke=1,fill=0)
        else:
            path=drawing.beginPath();path.moveTo(points[0][0]-bounds[0],points[0][1]-bounds[1])
            for x,y in points[1:]:path.lineTo(x-bounds[0],y-bounds[1])
            drawing.drawPath(path,stroke=1,fill=0)
        drawing.save();appearance_page=PdfReader(stream).pages[0];appearance=DecodedStreamObject();appearance.set_data(appearance_page.get_contents().get_data())
        appearance.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Form'),NameObject('/BBox'):ArrayObject([FloatObject(v) for v in (0,0,bounds[2]-bounds[0],bounds[3]-bounds[1])]),NameObject('/Resources'):appearance_page['/Resources'].clone(self.writer)})
        annotation[NameObject('/AP')]=DictionaryObject({NameObject('/N'):self.writer._add_object(appearance)})
        self.writer.add_annotation(index,annotation)

    def add_image(self,index,image,x,y,width,height):
        self.ensure_allowed('modify')
        self.checkpoint()
        page=self.writer.pages[index]
        stream=BytesIO()
        c=canvas.Canvas(stream,pagesize=(float(page.mediabox.width),float(page.mediabox.height)))
        c.drawImage(ImageReader(image),x,y,width=width,height=height,mask='auto')
        c.save()
        page.merge_page(PdfReader(stream).pages[0])

    def add_signature(self,index,image,x,y,width,height):
        self.ensure_allowed('annotate')
        import uuid
        if width<=0 or height<=0: raise ValueError('Invalid signature size')
        self.checkpoint()
        temporary=BytesIO();drawing=canvas.Canvas(temporary,pagesize=(width,height))
        drawing.drawImage(ImageReader(image),0,0,width=width,height=height,mask='auto');drawing.save()
        appearance_page=PdfReader(temporary).pages[0]
        appearance=DecodedStreamObject();appearance.set_data(appearance_page.get_contents().get_data())
        resources=appearance_page['/Resources'].clone(self.writer)
        appearance.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Form'),NameObject('/BBox'):ArrayObject([FloatObject(v) for v in (0,0,width,height)]),NameObject('/Resources'):resources})
        token='SimplePDFreader-Signature-'+uuid.uuid4().hex
        annotation=DictionaryObject({NameObject('/Type'):NameObject('/Annot'),NameObject('/Subtype'):NameObject('/Stamp'),NameObject('/Rect'):ArrayObject([FloatObject(v) for v in (x,y,x+width,y+height)]),NameObject('/F'):NumberObject(4),NameObject('/NM'):TextStringObject(token),NameObject('/Contents'):TextStringObject('Visual signature'),NameObject('/AP'):DictionaryObject({NameObject('/N'):self.writer._add_object(appearance)})})
        self.writer.add_annotation(index,annotation)
        return token

    def signatures(self,index):
        result=[]
        references=self.writer.pages[index].get('/Annots',[])
        if hasattr(references,'get_object'):references=references.get_object()
        for reference in references:
            annotation=reference.get_object();token=str(annotation.get('/NM',''))
            if annotation.get('/Subtype')=='/Stamp' and token.startswith('SimplePDFreader-Signature-'):
                result.append({'id':token,'rect':tuple(float(v) for v in annotation['/Rect'])})
        return result

    def delete_signature(self,index,token):
        self.ensure_allowed('annotate')
        page=self.writer.pages[index];references=page.get('/Annots',[])
        if hasattr(references,'get_object'):references=references.get_object()
        keep=[ref for ref in references if not (ref.get_object().get('/Subtype')=='/Stamp' and str(ref.get_object().get('/NM',''))==token and token.startswith('SimplePDFreader-Signature-'))]
        if len(keep)==len(references): return False
        self.checkpoint();page[NameObject('/Annots')]=ArrayObject(keep);return True

    def fill_form(self,values):
        self.ensure_allowed('forms')
        self.checkpoint()
        self.writer.update_page_form_field_values(None,values,auto_regenerate=False)

    def save(self, path, password=None, indices=None, owner_password=None, permissions=None,preserve_original_security=False):
        if password is not None:self.ensure_allowed("security")
        if indices is not None:self.ensure_allowed("assemble");self.ensure_allowed("copy")
        writer = PdfWriter(clone_from=BytesIO(self.data()))
        # Reading OCR stays transient; add its invisible layer only to a saved copy.
        if self.ocr_cache:
            try:self.ensure_allowed('modify');allow_ocr=True
            except ValueError:allow_ocr=False
            if allow_ocr:
                from document_tools import add_ocr_layer
                class Output:
                    def ensure_allowed(self,operation):pass
                    def checkpoint(self):pass
                output=Output();output.writer=writer
                for index,cached in self.ocr_cache.items():
                    if index<len(writer.pages) and not writer.pages[index].rotation and writer.pages[index].cropbox==writer.pages[index].mediabox:
                        add_ocr_layer(output,index,cached['words'],cached['image_size'],cached['language'])
        if indices is not None:
            writer = PdfWriter()
            for i in indices:
                writer.add_page(self.writer.pages[i])
        if password is not None:
            if not password and not owner_password:raise ValueError('加密密码不能为空')
            options={'algorithm':'AES-256','owner_password':owner_password}
            if permissions is not None:options['permissions_flag']=permissions
            writer.encrypt(password,**options)
        preserve_security=self.source_reader.is_encrypted and (preserve_original_security or not getattr(self.source_reader,'_simplepdf_owner',False)) and password is None
        if preserve_security:
            writer._encryption=self.source_reader._encryption
            writer._encrypt_entry=self.source_reader.trailer['/Encrypt'].clone(writer)
            if '/ID' in self.source_reader.trailer:writer._ID=self.source_reader.trailer['/ID'].clone(writer)
        # Keep the file identifier byte for byte. Read back as text, some
        # identifiers are re-encoded on writing, and the book would then look
        # like a different one to reading-progress sync.
        try:
            identifier=self.source_reader.trailer.get('/ID')
            identifier=identifier.get_object() if hasattr(identifier,'get_object') else identifier
            if identifier and not preserve_security:
                parts=[part.get_object() if hasattr(part,'get_object') else part for part in identifier]
                writer._ID=ArrayObject([ByteStringObject(bytes(part.original_bytes) if hasattr(part,'original_bytes') else bytes(part)) for part in parts])
        except Exception:pass
        target = Path(path)
        fd, temporary = tempfile.mkstemp(suffix='.pdf', dir=target.parent)
        try:
            with os.fdopen(fd, 'wb') as out:
                writer.write(out)
            verified=read_pdf(temporary,self._open_password if preserve_security else password or owner_password or '')
            if preserve_security and not verified.is_encrypted:raise ValueError('Security preservation failed')
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        if indices is None:
            self.dirty = False


OFFICE = {
    'Word.Application': ({'.doc', '.docx', '.rtf', '.odt', '.html', '.htm'},
        '$a=New-Object -ComObject Word.Application;$a.Visible=$false;$a.DisplayAlerts=0;try{$d=$a.Documents.Open($env:SPR_SOURCE,$false,$true);$d.ExportAsFixedFormat($env:SPR_TARGET,17);$d.Close($false)}finally{$a.Quit()}'),
    'Excel.Application': ({'.xls', '.xlsx', '.ods'},
        '$a=New-Object -ComObject Excel.Application;$a.Visible=$false;$a.DisplayAlerts=$false;try{$d=$a.Workbooks.Open($env:SPR_SOURCE,0,$true);$d.ExportAsFixedFormat(0,$env:SPR_TARGET);$d.Close($false)}finally{$a.Quit()}'),
    'PowerPoint.Application': ({'.ppt', '.pptx', '.odp'},
        '$a=New-Object -ComObject PowerPoint.Application;try{$d=$a.Presentations.Open($env:SPR_SOURCE,$true,$false,$false);$d.SaveAs($env:SPR_TARGET,32);$d.Close()}finally{if($a.Presentations.Count -eq 0){$a.Quit()}}'),
}


def office_program(suffix):
    """The installed Microsoft Office program that opens this kind of file, if any."""
    if os.name != 'nt':
        return None
    import winreg
    for program, (suffixes, _) in OFFICE.items():
        if suffix in suffixes:
            try:
                winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, program + '\\CLSID'))
                return program
            except OSError:
                return None
    return None


def office_convert(source, target):
    """Convert with the installed Microsoft Office. Returns False when Office is absent or the conversion did not produce a file."""
    program = office_program(Path(source).suffix.lower())
    if not program:
        return False
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / 'output.pdf'
        environment = dict(os.environ, SPR_SOURCE=str(Path(source).resolve()), SPR_TARGET=str(output))
        try:
            subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', "$ErrorActionPreference='Stop';" + OFFICE[program][1]],
                           capture_output=True, timeout=180, env=environment, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.SubprocessError):
            return False
        if not output.exists() or not output.stat().st_size:
            return False
        shutil.copyfile(output, target)
        return True


def convert_to_pdf(source, target):
    source, target = Path(source), Path(target)
    suffix = source.suffix.lower()
    if suffix in {'.png','.jpg','.jpeg','.bmp','.tif','.tiff','.webp'}:
        frames = []
        with Image.open(source) as image:
            for i in range(getattr(image, 'n_frames', 1)):
                image.seek(i)
                frames.append(ImageOps.exif_transpose(image).convert('RGB'))
        frames[0].save(target, 'PDF', save_all=True, append_images=frames[1:])
    elif suffix in {'.txt', '.md'}:
        c = canvas.Canvas(str(target))
        c.setFont('STSong-Light', 11)
        y = 800
        for line in source.read_text(encoding='utf-8-sig').splitlines():
            # Wrap by measured width, preserving Unicode text.
            chunks, part = [], ''
            for char in line:
                if pdfmetrics.stringWidth(part + char, 'STSong-Light', 11) > 495:
                    chunks.append(part)
                    part = ''
                part += char
            chunks.append(part)
            for chunk in chunks:
                if y < 45:
                    c.showPage()
                    c.setFont('STSong-Light', 11)
                    y = 800
                c.drawString(50, y, chunk)
                y -= 16
        c.save()
    elif suffix in {'.doc','.docx','.xls','.xlsx','.ppt','.pptx','.odt','.ods','.odp','.rtf','.html','.htm'}:
        if office_convert(source, target):
            return
        candidates = [shutil.which('soffice'), r'C:\Program Files\LibreOffice\program\soffice.exe']
        executable = next((p for p in candidates if p and Path(p).is_file()), None)
        if not executable:
            raise ValueError('转换此文件需要已安装的 Microsoft Office 或 LibreOffice')
        with tempfile.TemporaryDirectory() as directory:
            profile = (Path(directory) / 'profile').as_uri()
            result = subprocess.run([executable, '-env:UserInstallation='+profile,
                '--headless','--convert-to','pdf','--outdir',directory,str(source.resolve())],
                capture_output=True, timeout=120, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            output = Path(directory) / (source.stem + '.pdf')
            if result.returncode or not output.exists():
                raise ValueError('LibreOffice 转换失败；检查文件是否损坏或受密码保护')
            shutil.copyfile(output, target)
    else:
        raise ValueError('不支持此格式')
