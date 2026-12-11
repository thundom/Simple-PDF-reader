"""Build the Microsoft Store (MSIX) package from the PyInstaller folder.

    python build_msix.py --name <Package/Identity/Name> --publisher "CN=..." --publisher-display "..."

The three identity values are shown in Partner Center under Product identity. The package is
left unsigned: the Store signs it on submission, so it cannot be installed by double-clicking.
"""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import quoteattr, escape

from PIL import Image
from version import VERSION

ROOT = Path(__file__).resolve().parent
LOGOS = {'StoreLogo.png': 50, 'Square44x44Logo.png': 44, 'Square150x150Logo.png': 150}


def makeappx():
    kits = Path(r'C:\Program Files (x86)\Windows Kits\10\bin')
    found = sorted(kits.glob('10.*/x64/makeappx.exe'))
    if not found:
        raise SystemExit('makeappx.exe not found: install the Windows SDK')
    return found[-1]


def logo(size):
    """The brand mark on a transparent square, with the margin Windows expects around tile art."""
    art = Image.open(ROOT/'assets'/'brand.png').convert('RGBA')
    inner = size if size <= 50 else round(size * .66)
    tile = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    art = art.resize((inner, inner), Image.LANCZOS)
    tile.paste(art, ((size - inner) // 2,) * 2, art)
    return tile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--name', required=True)
    parser.add_argument('--publisher', required=True)
    parser.add_argument('--publisher-display', required=True)
    parser.add_argument('--source', default='dist/Simple PDF reader')
    parser.add_argument('--output', default='dist/Simple-PDF-reader-Store.msix')
    args = parser.parse_args()
    source, output = Path(args.source).resolve(), Path(args.output).resolve()
    if not (source/'Simple PDF reader.exe').exists():
        raise SystemExit('Build the executable first')
    parts = VERSION.split('.')
    # The Store reserves the fourth part of the version for itself.
    version = '.'.join((parts + ['0', '0'])[:3] + ['0'])
    manifest = (ROOT/'packaging'/'AppxManifest.xml').read_text('utf-8')
    for key, value in (('name', args.name), ('publisher', args.publisher), ('version', version)):
        manifest = manifest.replace('"{%s}"' % key, quoteattr(value))
    manifest = manifest.replace('{publisher_display}', escape(args.publisher_display))
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)/'package'
        shutil.copytree(source, stage)
        (stage/'AppxManifest.xml').write_text(manifest, 'utf-8')
        (stage/'Assets').mkdir()
        for name, size in LOGOS.items():
            logo(size).save(stage/'Assets'/name)
        output.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([str(makeappx()), 'pack', '/o', '/d', str(stage), '/p', str(output)], check=True, stdout=subprocess.DEVNULL)
    print(f'{output.name}  {output.stat().st_size / 1e6:.1f} MB  version {version}')


if __name__ == '__main__':
    main()
