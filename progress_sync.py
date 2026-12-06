"""Account-free reading-progress sync through a folder that a cloud client mirrors.

Point every device at the same OneDrive, Dropbox, iCloud Drive, Google Drive
for desktop or NAS folder. Each book gets one small JSON file holding the page
and position; the PDF itself is never copied and nothing is sent by this app.
A newer position from another device is offered, never applied silently.
"""
import hashlib
import json
import math
import os
import platform
import re
import tempfile
import time
import tkinter as tk
from tkinter import ttk,filedialog
from pathlib import Path
from i18n import tr

SUBFOLDER='Simple PDF reader progress'
VIEWS=('单页','双页','连续滚动','双页连续')
LIMIT=16384


def device_name():
    name=os.environ.get('COMPUTERNAME') or platform.node() or 'PC'
    return re.sub(r'[\x00-\x1f]','',name)[:60] or 'PC'


def book_id(doc):
    """Stable across edits and renames: the PDF's own /ID, else the file's hash."""
    cached=getattr(doc,'_progress_book_id',None)
    if cached:return cached
    value=None
    try:
        identifier=doc.source_reader.trailer.get('/ID')
        identifier=identifier.get_object() if hasattr(identifier,'get_object') else identifier
        first=identifier[0].get_object() if hasattr(identifier[0],'get_object') else identifier[0]
        raw=bytes(first.original_bytes) if hasattr(first,'original_bytes') else bytes(first)
        # Some producers write an all-zero or very short placeholder ID.
        if len(raw)>=8 and len(set(raw))>2:value='id-'+hashlib.sha256(raw).hexdigest()[:40]
    except Exception:value=None
    if not value:value='sha-'+hashlib.sha256(Path(doc.path).read_bytes()).hexdigest()[:40]
    doc._progress_book_id=value;return value


def clean_record(value,page_count=None):
    """A validated copy of a progress record, or None when it is unusable."""
    if not isinstance(value,dict) or value.get('version')!=1:return None
    try:
        page=int(value['page']);offset=float(value.get('offset',0));updated=float(value['updated'])
        total=int(value.get('page_count') or 0)
    except (KeyError,TypeError,ValueError,OverflowError):return None
    if page<0 or not math.isfinite(offset) or not 0<=offset<=1 or not math.isfinite(updated) or updated<0:return None
    if page_count is not None and page>=page_count:return None
    device=value.get('device');name=value.get('name')
    return {'version':1,'page':page,'offset':offset,'updated':updated,'page_count':max(0,total),
            'device':device[:60] if isinstance(device,str) else '','name':name[:260] if isinstance(name,str) else ''}


class ProgressFolder:
    def __init__(self,folder,device=None):
        self.root=Path(folder);self.directory=self.root/SUBFOLDER;self.device=device or device_name()

    def available(self):
        return self.root.is_dir()

    def read(self,book,page_count=None):
        """Newest valid record for a book, including a sync client's conflict copies."""
        if not re.fullmatch(r'[a-z]+-[0-9a-f]{40}',book):return None
        best=None
        try:candidates=list(self.directory.glob(book+'*.json'))
        except OSError:return None
        for path in candidates:
            try:
                if path.stat().st_size>LIMIT:continue
                record=clean_record(json.loads(path.read_text('utf-8')),page_count)
            except (OSError,ValueError):continue
            if record and (best is None or record['updated']>best['updated']):best=record
        return best

    def write(self,book,page,offset,page_count,name):
        if not re.fullmatch(r'[a-z]+-[0-9a-f]{40}',book):raise ValueError('Invalid book id')
        if not self.available():raise OSError('Progress folder is not available')
        self.directory.mkdir(parents=True,exist_ok=True)
        record={'version':1,'name':str(name)[:260],'page':int(page),'offset':round(float(offset),4),'page_count':int(page_count),'updated':time.time(),'device':self.device}
        fd,temporary=tempfile.mkstemp(dir=self.directory,suffix='.tmp')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as out:json.dump(record,out,ensure_ascii=False)
            os.replace(temporary,self.directory/(book+'.json'))
        finally:
            if os.path.exists(temporary):os.unlink(temporary)
        return record


class ProgressSyncFeatures:
    def progress_store(self):
        folder=self.preferences.get('progress_folder')
        if not folder or not isinstance(folder,str):return None
        store=ProgressFolder(folder,self.preferences.get('progress_device') or None)
        return store if store.available() else None

    def _progress_token(self):
        return (self.page,round(self.reading_offset(),3))

    def push_progress(self):
        """Write the active book's position when it has moved since the last write."""
        store=self.progress_store()
        if not store or not self.doc:return False
        try:
            book=book_id(self.doc);token=self._progress_token();pushed=self.__dict__.setdefault('_progress_pushed',{})
            if pushed.get(book)==token:return False
            record=store.write(book,token[0],token[1],len(self.doc),self.doc.path.name)
            pushed[book]=token;self.__dict__.setdefault('_progress_seen',{})[book]=record['updated'];return True
        except Exception:return False

    def pull_progress(self,local_updated=None):
        """Offer a newer position saved by another device for the active book."""
        store=self.progress_store()
        if not store or not self.doc:return None
        try:
            book=book_id(self.doc);remote=store.read(book,len(self.doc))
        except Exception:return None
        seen=self.__dict__.setdefault('_progress_seen',{});pushed=self.__dict__.setdefault('_progress_pushed',{})
        token=self._progress_token()
        if remote and remote['page']==token[0] and abs(remote['offset']-token[1])<.05:
            # Already at the shared position: nothing to offer and nothing to write.
            pushed.setdefault(book,token);seen[book]=max(seen.get(book,0),remote['updated']);return None
        if not remote or remote['device']==store.device or remote['updated']<=seen.get(book,0):return None
        seen[book]=remote['updated']
        if local_updated is not None and remote['updated']<=local_updated:return None
        # Leave the other device's record in place until the reader moves here.
        pushed[book]=token
        self.__dict__.setdefault('_progress_offers',{})[id(self.doc)]=(self.doc,remote)
        self.show_progress_offer();return remote

    def hide_progress_offer(self):
        strip=getattr(self,'progress_strip',None)
        if strip and strip.winfo_exists():strip.destroy()
        self.progress_strip=None

    def show_progress_offer(self):
        self.hide_progress_offer()
        offer=getattr(self,'_progress_offers',{}).get(id(self.doc)) if self.doc else None
        if not offer or getattr(self,'home_frame',None):return
        remote=offer[1];p=self.palette()
        strip=tk.Frame(self.center,bg=p['selection'],padx=10,pady=6);self.progress_strip=strip
        strip.pack(side='top',fill='x',before=self.center.pack_slaves()[0])
        when=time.strftime('%Y-%m-%d %H:%M',time.localtime(remote['updated']))
        text=tr('“{0}”上读到第 {1} 页（{2}）').format(remote['device'] or tr('另一台设备'),remote['page']+1,when)
        from themes import readable
        tk.Label(strip,text=text,bg=p['selection'],fg=readable(p['selection']),font=('Segoe UI',9)).pack(side='left')
        ttk.Button(strip,text=tr('忽略'),command=lambda:self.guard(self.dismiss_progress_offer)).pack(side='right',padx=(6,0))
        ttk.Button(strip,text=tr('跳转到该位置'),style='Accent.TButton',command=lambda:self.guard(self.accept_progress_offer)).pack(side='right')

    def dismiss_progress_offer(self):
        if self.doc:getattr(self,'_progress_offers',{}).pop(id(self.doc),None)
        self.hide_progress_offer()

    def accept_progress_offer(self):
        offer=getattr(self,'_progress_offers',{}).pop(id(self.doc),None) if self.doc else None
        self.hide_progress_offer()
        if not offer:return
        remote=offer[1]
        if hasattr(self,'push_position'):self.push_position()
        self.page=min(remote['page'],len(self.doc)-1);self.refresh(jump=True,offset=remote['offset'])
        self.status.set(tr('已跳转到第 {0} 页').format(self.page+1))

    def activate_tab(self,key):
        result=super().activate_tab(key)
        try:self.show_progress_offer()
        except tk.TclError:pass
        return result

    def progress_tick(self):
        """Every few autosaves, look for a position written by another device."""
        count=self.__dict__.get('_progress_ticks',0)+1;self._progress_ticks=count
        if count%3==0 and self.doc and not getattr(self,'home_frame',None):self.pull_progress()

    def choose_progress_folder(self):
        start=self.preferences.get('progress_folder') or os.environ.get('OneDrive') or os.environ.get('OneDriveConsumer') or str(Path.home())
        folder=filedialog.askdirectory(title=tr('选择阅读进度同步文件夹'),initialdir=start,parent=self)
        if not folder:return None
        self.set_progress_folder(folder);return folder

    def set_progress_folder(self,folder):
        if folder:
            if not Path(folder).is_dir():raise ValueError(tr('同步文件夹不存在或无法访问'))
            self.preferences['progress_folder']=str(Path(folder))
            self.status.set(tr('阅读进度将同步到：{0}').format(folder))
        else:
            self.preferences.pop('progress_folder',None);self.hide_progress_offer();self._progress_offers={}
            self.status.set(tr('已停用进度同步文件夹'))
        self._progress_pushed={};self._progress_seen={};self.save_preferences()
        if folder and self.doc:self.pull_progress();self.push_progress()
