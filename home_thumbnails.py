"""Bounded first-page previews; file work and PDF rendering never touch Tk."""
from collections import OrderedDict
from concurrent.futures import Future,ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import threading
import uuid

from PIL import Image,ImageOps
import pypdfium2 as pdfium


# PDFium is not thread-safe, even for independent documents. All other app
# PDFium contexts use this same lock, including regular page rendering.
PDFIUM_LOCK=threading.RLock()
_CACHE_LIMIT=128


def _identity(path,size):
    path=Path(path)
    stat=path.stat()
    if not path.is_file() or stat.st_size==0:return None
    normalized=os.path.normcase(os.path.abspath(os.fspath(path)))
    value=f'{normalized}\0{stat.st_mtime_ns}\0{stat.st_size}\0{size[0]}x{size[1]}'
    return hashlib.sha256(value.encode('utf-8',errors='surrogatepass')).hexdigest()


def _trim_cache(cache_dir):
    """Only this module's hashed PNG files are candidates for removal."""
    try:
        entries=[p for p in cache_dir.glob('*.png') if len(p.stem)==64 and all(c in '0123456789abcdef' for c in p.stem)]
        entries.sort(key=lambda p:p.stat().st_mtime_ns,reverse=True)
        for path in entries[_CACHE_LIMIT:]:path.unlink(missing_ok=True)
    except OSError:pass


def load_thumbnail(path,cache_dir,size=(88,108)):
    """Return a fitted RGB first page or None for unavailable/locked PDFs.

    The result keeps the page's aspect ratio; no surrounding white canvas is
    added. Cache identities change with the source timestamp and file size.
    This function performs I/O and is intended for the worker below.
    """
    try:
        size=tuple(int(v) for v in size)
        if len(size)!=2 or not all(1<=v<=512 for v in size):return None
        key=_identity(path,size)
        if key is None:return None
        cache_dir=Path(cache_dir);cached=cache_dir/(key+'.png')
        if cached.is_file():
            try:
                with Image.open(cached) as image:
                    if image.format=='PNG' and 0<image.width<=size[0] and 0<image.height<=size[1]:return image.convert('RGB').copy()
            except (OSError,ValueError):pass
        with PDFIUM_LOCK,pdfium.PdfDocument(os.fspath(path)) as pdf:
            if len(pdf)==0:return None
            page=pdf[0]
            try:
                width,height=page.get_size()
                if width<=0 or height<=0:return None
                # Render at twice the small final dimensions for crisp text.
                scale=min(size[0]/width,size[1]/height)*2
                bitmap=page.render(scale=scale,draw_annots=True)
                try:image=bitmap.to_pil().convert('RGB').copy()
                finally:bitmap.close()
            finally:page.close()
        image=ImageOps.contain(image,size,Image.Resampling.LANCZOS)
        # A save occurring during rendering must not populate the old key.
        if _identity(path,size)!=key:return None
        temporary=None
        try:
            cache_dir.mkdir(parents=True,exist_ok=True)
            temporary=cache_dir/f'.{key}.{uuid.uuid4().hex}.tmp'
            image.save(temporary,format='PNG');os.replace(temporary,cached)
            _trim_cache(cache_dir)
        except OSError:pass
        finally:
            if temporary is not None:
                try:temporary.unlink(missing_ok=True)
                except OSError:pass
        return image
    except Exception:
        # Password requests, malformed files, missing sources and inaccessible
        # storage leave the existing document placeholder on Home.
        return None


class HomeThumbnails:
    """One worker, a bounded queue and deduplicated outstanding requests."""
    def __init__(self,directory,size=(88,108),max_pending=12):
        self.cache_dir=Path(directory)/'thumbnails';self.size=size
        self.max_pending=max(1,min(64,int(max_pending)))
        self._executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='pdf-home-thumbnail')
        self._pending=OrderedDict();self._lock=threading.Lock();self._closed=False

    def submit(self,path):
        """Return a Future of PIL.Image/None without filesystem I/O on Tk.

        Outstanding calls for the same path share a Future. If the queue is
        full or closed, an already-completed None Future keeps callers simple.
        """
        key=os.path.normcase(os.path.abspath(os.fspath(path)))
        with self._lock:
            if self._closed:
                future=Future();future.set_result(None);return future
            existing=self._pending.get(key)
            if existing is not None:return existing
            if len(self._pending)>=self.max_pending:
                future=Future();future.set_result(None);return future
            future=self._executor.submit(load_thumbnail,path,self.cache_dir,self.size)
            self._pending[key]=future
        # Registration happens outside the mutex: completed futures may invoke
        # callbacks immediately in the submitting thread.
        def finished(completed):
            with self._lock:
                if self._pending.get(key) is completed:self._pending.pop(key,None)
        future.add_done_callback(finished)
        return future

    def close(self):
        """Stop accepting jobs; cancel queued requests without blocking Tk."""
        with self._lock:self._closed=True
        self._executor.shutdown(wait=False,cancel_futures=True)

    shutdown=close

