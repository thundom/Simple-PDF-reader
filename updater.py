"""Online update through GitHub Releases (tag "vX.Y.Z", asset "Simple-PDF-reader-Setup.exe")."""
import hashlib
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import requests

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


def install_kind(frozen=None, executable=None):
    """'installer' (EXE setup, upgradable in place), 'msi', 'portable' or 'source'."""
    if not (getattr(sys, 'frozen', False) if frozen is None else frozen):
        return 'source'
    if PORTABLE:
        return 'portable'
    folder = Path(executable or sys.executable).parent
    return 'installer' if any(folder.glob('unins*.exe')) else 'msi'


def latest(get=requests.get):
    """Latest published release, or None when the repository has none yet."""
    response = get(f'https://api.github.com/repos/{REPO}/releases/latest', headers=HEADERS, timeout=30)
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


def download(release, progress=None, cancelled=lambda: False, folder=None, get=requests.get):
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
