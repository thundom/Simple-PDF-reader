"""Online update through GitHub Releases (tag "vX.Y.Z", asset "Simple-PDF-reader-Setup.exe")."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from library import PORTABLE
from version import VERSION

REPO = 'thundom/Simple-PDF-reader'
RELEASES_PAGE = f'https://github.com/{REPO}/releases'
ASSET = 'Simple-PDF-reader-Setup'
HEADERS = {'User-Agent': f'Simple-PDF-reader/{VERSION}', 'Accept': 'application/vnd.github+json'}


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Release:
    version: tuple
    tag: str
    notes: str
    page: str
    asset_url: str = None
    size: int = 0
    sha256: str = None


class Response:
    """The few parts of an HTTP response the updater needs, on top of urllib."""

    def __init__(self, status_code, headers=None, stream=None):
        self.status_code, self.headers, self.stream = status_code, headers or {}, stream

    def raise_for_status(self):
        if self.status_code >= 400:
            raise OSError(f'HTTP {self.status_code}')

    def json(self):
        return json.loads(self.stream.read().decode('utf-8'))

    def iter_content(self, size):
        while True:
            chunk = self.stream.read(size)
            if not chunk:
                return
            yield chunk

    def __enter__(self):
        return self

    def __exit__(self, *args):
        if self.stream:
            self.stream.close()
        return False


def http_get(url, headers=None, timeout=30, stream=False):
    request = urllib.request.Request(url, headers=headers or {})
    try:
        answer = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        return Response(error.code, dict(error.headers or {}), error)
    return Response(answer.status, dict(answer.headers), answer)


def parse_version(text):
    parts = text.strip().lstrip('vV').split('.')
    if not 1 <= len(parts) <= 4 or not all(part.isdigit() for part in parts):
        raise ValueError('无法识别的新版本号')
    return tuple(int(part) for part in parts) + (0,) * (4 - len(parts))


def display(version):
    return '.'.join(map(str, version if version[3] else version[:3]))


CURRENT = parse_version(VERSION)


def is_newer(release):
    return bool(release) and release.version > CURRENT


def packaged():
    """True inside a Microsoft Store (MSIX) package, which Windows itself keeps up to date."""
    try:
        import ctypes
        length = ctypes.c_uint32(0)
        # 15700 = APPMODEL_ERROR_NO_PACKAGE; a packaged process gets ERROR_INSUFFICIENT_BUFFER instead.
        return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None) != 15700
    except (AttributeError, OSError):
        return False


def install_kind(frozen=None, executable=None, store=None):
    """'installer' (EXE setup, upgradable in place), 'store', 'msi', 'portable' or 'source'."""
    if packaged() if store is None else store:
        return 'store'
    if not (getattr(sys, 'frozen', False) if frozen is None else frozen):
        return 'source'
    if PORTABLE:
        return 'portable'
    folder = Path(executable or sys.executable).parent
    return 'installer' if any(folder.glob('unins*.exe')) else 'msi'


def latest(get=http_get):
    """Latest published release, or None when the repository has none (or is unavailable)."""
    with get(f'https://api.github.com/repos/{REPO}/releases/latest', headers=HEADERS, timeout=30) as response:
        if response.status_code == 404:
            return None
        response.raise_for_status()
        data = response.json()
    asset = next((a for a in data.get('assets', []) if a.get('name', '').lower().startswith(ASSET.lower()) and a['name'].lower().endswith('.exe')), None)
    release = Release(parse_version(data['tag_name']), data['tag_name'], data.get('body') or '', data.get('html_url') or RELEASES_PAGE)
    if not asset:
        return release
    digest = asset.get('digest') or ''
    return Release(release.version, release.tag, release.notes, release.page, asset['browser_download_url'], int(asset.get('size') or 0),
                   digest[7:] if digest.lower().startswith('sha256:') else None)


def download(release, progress=None, cancelled=lambda: False, folder=None, get=http_get):
    """Download the installer to %TEMP% and check its size and SHA-256 against GitHub's digest."""
    folder = Path(folder or tempfile.gettempdir())/'Simple-PDF-reader-update'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder/f'{ASSET}-{display(release.version)}.exe'
    part = target.with_name(target.name + '.part')
    digest, done = hashlib.sha256(), 0
    try:
        with get(release.asset_url, headers={'User-Agent': HEADERS['User-Agent']}, stream=True, timeout=60) as response:
            response.raise_for_status()
            total = int(response.headers.get('Content-Length') or release.size or 0)
            with open(part, 'wb') as out:
                for chunk in response.iter_content(1 << 20):
                    if cancelled():
                        raise Cancelled()
                    out.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        if release.size and done != release.size:
            raise ValueError('下载不完整，请重试')
        if release.sha256 and digest.hexdigest().lower() != release.sha256.lower():
            raise ValueError('安装包校验失败（SHA-256 不一致），已删除')
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    os.replace(part, target)
    return target


def launch_installer(path):
    """Upgrade in place; the caller exits right after so files can be replaced.

    /SILENT shows only progress and reuses the previous folder, language and tasks;
    /RELAUNCH=1 makes the installer start the reader again when it is done (installer.iss).
    """
    subprocess.Popen([str(path), '/SILENT', '/SP-', '/RELAUNCH=1'], close_fds=True)
