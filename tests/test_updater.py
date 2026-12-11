import hashlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import updater
from version import VERSION


class Response:
    def __init__(self, status=200, data=None, body=b''):
        self.status_code, self.data, self.body = status, data, body
        self.headers = {'Content-Length': str(len(body))} if body else {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return self.data

    def iter_content(self, size):
        for start in range(0, len(self.body), 4):
            yield self.body[start:start + 4]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def release_json(tag, body=b'installer', digest=True):
    asset = {'name': 'Simple-PDF-reader-Setup.exe', 'browser_download_url': 'https://example.invalid/setup.exe', 'size': len(body)}
    if digest:
        asset['digest'] = 'sha256:' + hashlib.sha256(body).hexdigest()
    other = {'name': 'Simple-PDF-reader-Setup.msi', 'browser_download_url': 'https://example.invalid/setup.msi', 'size': 1}
    return {'tag_name': tag, 'body': 'Notes', 'html_url': 'https://github.com/thundom/Simple-PDF-reader/releases/tag/' + tag, 'assets': [other, asset]}


class UpdaterTests(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(updater.parse_version('v1.2'), (1, 2, 0, 0))
        self.assertEqual(updater.display((1, 2, 3, 0)), '1.2.3')
        self.assertEqual(updater.display((1, 2, 3, 4)), '1.2.3.4')
        self.assertEqual(updater.display(updater.CURRENT), VERSION)
        with self.assertRaises(ValueError):
            updater.parse_version('latest')

    def test_latest_release(self):
        major = updater.CURRENT[0] + 1
        release = updater.latest(get=lambda url, **kw: Response(data=release_json(f'v{major}.0.0')))
        self.assertTrue(updater.is_newer(release))
        self.assertTrue(release.asset_url.endswith('setup.exe'))
        self.assertEqual(release.sha256, hashlib.sha256(b'installer').hexdigest())
        same = updater.latest(get=lambda url, **kw: Response(data=release_json('v' + VERSION)))
        self.assertFalse(updater.is_newer(same))
        self.assertIsNone(updater.latest(get=lambda url, **kw: Response(status=404)))

    def test_download_is_verified(self):
        body = b'pretend installer bytes'
        release = updater.latest(get=lambda url, **kw: Response(data=release_json('v99.0.0', body)))
        with tempfile.TemporaryDirectory() as folder:
            seen = []
            path = updater.download(release, lambda d, t: seen.append((d, t)), folder=folder, get=lambda url, **kw: Response(body=body))
            self.assertEqual(path.read_bytes(), body)
            self.assertEqual(seen[-1], (len(body), len(body)))
            with self.assertRaises(ValueError):
                updater.download(release, folder=folder, get=lambda url, **kw: Response(body=b'tampered installer bytes'))
            with self.assertRaises(updater.Cancelled):
                updater.download(release, cancelled=lambda: True, folder=folder, get=lambda url, **kw: Response(body=body))
            self.assertEqual(sorted(p.name for p in Path(folder, 'Simple-PDF-reader-update').iterdir()), ['Simple-PDF-reader-Setup-99.0.0.exe'])

    def test_install_kind(self):
        self.assertEqual(updater.install_kind(frozen=False), 'source')
        self.assertFalse(updater.packaged())
        self.assertEqual(updater.install_kind(frozen=True, store=True), 'store')
        # Carrying the cloud modules does not make a build a separate edition: it still updates.
        self.assertTrue(__import__('importlib').util.find_spec('private_sync'))
        with tempfile.TemporaryDirectory() as folder:
            executable = Path(folder)/'Simple PDF reader.exe'
            self.assertEqual(updater.install_kind(frozen=True, executable=executable), 'msi')
            (Path(folder)/'unins000.exe').write_bytes(b'')
            self.assertEqual(updater.install_kind(frozen=True, executable=executable), 'installer')

    def test_every_build_schedules_the_update_check(self):
        import update_ui
        calls = []

        class Window(update_ui.Updates):
            preferences = {}
            def after(self, delay, action): calls.append((delay, action.__name__))
            def check_updates(self, manual=True): calls.append(('check', manual))
        window = Window()
        with patch.object(updater, 'packaged', return_value=True):
            window.start_update_checks()
        self.assertEqual(calls, [])  # the Store updates its own package
        window.start_update_checks()
        self.assertEqual(calls, [(update_ui.CHECK_DELAY, 'scheduled_update_check')])
        window.scheduled_update_check()
        self.assertEqual(calls[1:], [(update_ui.CHECK_EVERY, 'scheduled_update_check'), ('check', False)])
        window.preferences['check_updates'] = False
        window.scheduled_update_check()
        self.assertEqual(calls[3:], [(update_ui.CHECK_EVERY, 'scheduled_update_check')])

    def test_menus_and_theme_names_are_translated(self):
        import ast, re, i18n, themes
        for key in themes.THEME_CHOICES:
            self.assertIn(themes.THEMES[key]['name'], i18n.CATALOG)
        self.assertGreaterEqual(len(themes.THEME_CHOICES), 10)
        chinese = re.compile('[\u4e00-\u9fff]')
        root = Path(__file__).resolve().parent.parent
        missing = []
        for name in ('dock_ui.py', 'desktop_features.py', 'cloud.py', 'update_ui.py'):
            for node in ast.walk(ast.parse((root/name).read_text('utf-8'))):
                if isinstance(node, ast.Call) and getattr(node.func, 'id', '') == 'tr' and node.args and isinstance(node.args[0], ast.Constant):
                    text = node.args[0].value
                    if chinese.search(text) and text not in i18n.CATALOG:
                        missing.append(text)
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
