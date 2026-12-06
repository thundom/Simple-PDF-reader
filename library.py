"""Durable local reading state and portable, validated cloud book bundles."""
import hashlib
import json
import os
import re
from pathlib import Path
import tempfile
import zipfile

import sys
import time
APP_DIR = Path(sys.executable).parent if getattr(sys,'frozen',False) else Path(__file__).parent
PORTABLE=(APP_DIR/'portable.flag').exists() or (Path(getattr(sys,'_MEIPASS',APP_DIR))/'portable.flag').exists() or (getattr(sys,'frozen',False) and 'Portable' in Path(sys.executable).stem)
DATA_DIR = APP_DIR/'Data' if PORTABLE else Path(os.environ.get('LOCALAPPDATA', Path.home()/'.local/share'))/'Simple PDF reader'


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Library:
    def __init__(self, directory=DATA_DIR):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory/'library.json'
        self.starred_path = self.directory/'starred.json'
        self.books = {}
        self._digests = {}
        for key,record in self._load(self.path).items():
            if isinstance(key,str) and isinstance(record,dict) and self._path_key(record.get('path')):
                self.books[key] = self._record(record['path'],record)
        latest={}
        for key,record in self.books.items():
            identity=self._path_key(record['path']);previous=latest.get(identity)
            if previous is None or record['updated']>=previous[1]['updated']:latest[identity]=(key,record)
        self.books={key:record for key,record in latest.values()}
        self.starred = {}
        for record in self._load(self.starred_path).values():
            if isinstance(record,dict) and self._path_key(record.get('path')):
                value=self._record(record['path'],record)
                value['starred_at']=self._timestamp(record.get('starred_at'))
                self.starred[self._path_key(value['path'])]=value

    @staticmethod
    def _load(path):
        try:
            value=json.loads(path.read_text('utf-8'))
            return value if isinstance(value,dict) else {}
        except (OSError,ValueError):return {}

    @staticmethod
    def _absolute_path(path):
        if not isinstance(path,(str,os.PathLike)) or not str(path).strip() or '\x00' in str(path):return None
        try:return str(Path(path).expanduser().resolve())
        except (OSError,RuntimeError,ValueError):return None

    @classmethod
    def _path_key(cls,path):
        absolute=cls._absolute_path(path)
        return absolute.casefold() if absolute else None

    @staticmethod
    def _timestamp(value):
        import math
        try:
            number=float(value)
            return number if math.isfinite(number) and number>=0 else 0
        except (TypeError,ValueError,OverflowError):return 0

    @classmethod
    def _record(cls,path,record=None):
        import math
        record=record if isinstance(record,dict) else {}
        absolute=cls._absolute_path(path)
        if not absolute:return {}
        def bounded(name,default,minimum,maximum):
            try:
                number=float(record.get(name,default))
                return number if math.isfinite(number) and minimum<=number<=maximum else default
            except (TypeError,ValueError,OverflowError):return default
        try:page=max(0,int(record.get('page',0)))
        except (TypeError,ValueError,OverflowError):page=0
        name=record.get('name')
        view=record.get('view','单页')
        return {'path':absolute,'name':name if isinstance(name,str) and name.strip() else Path(absolute).name,
                'page':page,'zoom':bounded('zoom',1,.1,5),'view':view if view in ('单页','双页','连续滚动','双页连续') else '单页',
                'offset':bounded('offset',0,0,1),'updated':cls._timestamp(record.get('updated'))}

    def _write(self,path,value):
        fd,temporary=tempfile.mkstemp(dir=self.directory,suffix='.json')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as out:json.dump(value,out,ensure_ascii=False,indent=2)
            os.replace(temporary,path)
        finally:
            if os.path.exists(temporary):os.unlink(temporary)

    def file_digest(self,path):
        """SHA-256 of a file, re-read only when its size or modification time changes."""
        path=Path(path);stat=path.stat();identity=self._path_key(path);stamp=(stat.st_mtime_ns,stat.st_size)
        cached=self._digests.get(identity)
        if cached and cached[0]==stamp:return cached[1]
        value=digest(path.read_bytes());self._digests[identity]=(stamp,value)
        if len(self._digests)>256:self._digests.pop(next(iter(self._digests)))
        return value

    def _recent_record(self,path):
        key=self._path_key(path)
        records=[self._record(record['path'],record) for record in self.books.values()
                 if isinstance(record,dict) and key and self._path_key(record.get('path'))==key]
        return max(enumerate(records),key=lambda item:(item[1]['updated'],item[0]))[1] if records else None

    def is_starred(self,path):
        return self._path_key(path) in self.starred

    def set_starred(self,path,enabled,record=None):
        key=self._path_key(path)
        if not key:return False
        if not enabled:
            if key in self.starred:
                updated={identity:value for identity,value in self.starred.items() if identity!=key}
                self._write(self.starred_path,updated);self.starred=updated
            return False
        previous=self.starred.get(key,{})
        base=dict(previous)
        recent=self._recent_record(path)
        if recent and recent['updated']>=self._timestamp(base.get('updated')):base.update(recent)
        if isinstance(record,dict):base.update(record)
        value=self._record(path,base)
        value['starred_at']=self._timestamp(previous.get('starred_at')) or time.time()
        updated=dict(self.starred);updated[key]=value
        self._write(self.starred_path,updated);self.starred=updated
        return True

    def starred_items(self):
        items=[]
        for key,record in self.starred.items():
            value=dict(record)
            recent=self._recent_record(record['path'])
            if recent and recent['updated']>=value['updated']:value.update(recent)
            value['starred_at']=record['starred_at']
            items.append(value)
        return sorted(reversed(items),key=lambda item:item['starred_at'],reverse=True)

    def remove_recent(self,path):
        key=self._path_key(path)
        if not key:return
        recent=self._recent_record(path)
        if key in self.starred and recent and recent['updated']>=self.starred[key]['updated']:
            starred_at=self.starred[key]['starred_at']
            self.starred[key]=dict(recent,starred_at=starred_at)
            self._write(self.starred_path,self.starred)
        self.books={identity:record for identity,record in self.books.items()
                    if not isinstance(record,dict) or self._path_key(record.get('path'))!=key}
        self._write(self.path,self.books)

    def remember(self, path, page, zoom, view='单页', offset=0):
        path = Path(path)
        key = self.file_digest(path)
        identity=self._path_key(path)
        # The 5-second autosave usually has nothing new to write.
        for old,record in self.books.items():
            if old.split(':',1)[0]==key and self._path_key(record.get('path'))==identity and time.time()-record.get('updated',0)<20 and (record.get('page'),record.get('zoom'),record.get('view'),record.get('offset'))==(page,zoom,view,offset):return old
        updated={old:record for old,record in self.books.items() if self._path_key(record.get('path'))!=identity}
        if key in updated:key+=':'+digest(identity.encode('utf-8'))
        updated[key] = {'name': path.name, 'path': str(path.resolve()), 'page': page, 'zoom': zoom, 'view':view, 'offset':offset, 'updated':time.time()}
        self._write(self.path,updated);self.books=updated
        favorite=self._path_key(path)
        if favorite in self.starred:
            starred_at=self.starred[favorite]['starred_at']
            self.starred[favorite]=dict(self._record(path,self.books[key]),starred_at=starred_at)
            self._write(self.starred_path,self.starred)
        return key

    def state(self, path):
        favorite=self.starred.get(self._path_key(path))
        try:record=self.books.get(self.file_digest(path))
        except OSError:record=None
        if isinstance(record,dict) and self._path_key(record.get('path'))==self._path_key(path):return self._record(path,record)
        recent=self._recent_record(path)
        if recent:return recent
        if favorite:return self._record(path,favorite)
        return {}


def make_bundle(path, page, zoom, view='单页', offset=0, page_count=None):
    from io import BytesIO
    path = Path(path)
    data = path.read_bytes()
    key = digest(data)
    manifest = {'version':1, 'name':path.name, 'sha256':key, 'page':page, 'zoom':zoom, 'view':view, 'offset':offset}
    if page_count is not None:manifest['page_count']=int(page_count)
    output = BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('book.pdf', data)
        archive.writestr('progress.json', json.dumps(manifest, ensure_ascii=False))
    return key, output.getvalue()


def restore_bundle(data, directory):
    from io import BytesIO
    with zipfile.ZipFile(BytesIO(data)) as archive:
        if set(archive.namelist()) != {'book.pdf','progress.json'}:
            raise ValueError('云端文件不是有效的阅读备份')
        if archive.getinfo('book.pdf').file_size > 512*1024*1024:
            raise ValueError('PDF 超过 512 MB 限制')
        if archive.getinfo('progress.json').file_size > 16384:
            raise ValueError('进度信息异常')
        manifest = json.loads(archive.read('progress.json'))
        pdf = archive.read('book.pdf')
    if manifest.get('version') != 1 or digest(pdf) != manifest.get('sha256'):
        raise ValueError('备份校验失败')
    name = Path(str(manifest['name']).replace('\\','/')).name
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',name).strip(' .')
    if name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:
        name = '_'+name
    if not name.lower().endswith('.pdf'): raise ValueError('无效的 PDF 文件名')
    page = int(manifest['page'])
    zoom = float(manifest['zoom'])
    if page < 0 or not .1 <= zoom <= 5: raise ValueError('进度数据无效')
    view = manifest.get('view','单页')
    offset = float(manifest.get('offset',0))
    if view not in {'单页','双页','连续滚动','双页连续'} or not 0<=offset<=1:
        raise ValueError('阅读布局数据无效')
    directory = Path(directory)/manifest['sha256']
    directory.mkdir(parents=True,exist_ok=True)
    target = directory/name
    target.write_bytes(pdf)
    return target, {'page':page,'zoom':zoom,'view':view,'offset':offset}
