"""Path-stable local favorites and reading state without opening PDFs."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from library import Library


class LibraryStarTests(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory()
        self.directory=Path(self.temporary.name)
        self.file=self.directory/'Reader.pdf'
        self.file.write_bytes(b'%PDF-1.7 library fixture')
        self.data=self.directory/'Data'
        self.library=Library(self.data)

    def tearDown(self):self.temporary.cleanup()

    def test_restart_preserves_star_without_reading_pdf(self):
        snapshot={'page':8,'zoom':1.2,'view':'连续滚动','offset':.4}
        with patch.object(Path,'read_bytes',side_effect=AssertionError('PDF must not be read')),patch('library.digest',side_effect=AssertionError('PDF must not be hashed')):
            self.assertTrue(self.library.set_starred(self.file,True,snapshot))
            self.assertTrue(self.library.is_starred(str(self.file).upper()))
            record=self.library.starred_items()[0]
        restored=Library(self.data)
        self.assertTrue(restored.is_starred(self.file))
        self.assertEqual(record,restored.starred_items()[0])
        self.assertEqual(record['page'],8)
        self.assertEqual(record['offset'],.4)
        self.assertEqual(set(json.loads(restored.starred_path.read_text('utf-8'))),{str(self.file.resolve()).casefold()})

    def test_save_changes_hash_but_keeps_star_and_updates_progress(self):
        self.library.remember(self.file,3,1.1,offset=.2)
        self.library.set_starred(self.file,True)
        starred_at=self.library.starred_items()[0]['starred_at']
        self.file.write_bytes(b'%PDF-1.7 edited library fixture')
        self.library.remember(self.file,12,1.4,'双页连续',.7)
        restored=Library(self.data)
        self.assertTrue(restored.is_starred(self.file))
        self.assertEqual(restored.starred_items()[0]['starred_at'],starred_at)
        self.assertEqual(restored.starred_items()[0]['page'],12)
        self.assertEqual(restored.starred_items()[0]['offset'],.7)
        self.assertEqual(restored.state(self.file)['view'],'双页连续')

    def test_remove_recent_keeps_favorite_progress_and_pdf(self):
        original=self.file.read_bytes()
        self.library.remember(self.file,6,1.3,'双页',.65)
        self.library.set_starred(self.file,True)
        self.library.remove_recent(self.file)
        restored=Library(self.data)
        self.assertEqual(restored.books,{})
        self.assertTrue(restored.is_starred(self.file))
        self.assertEqual(restored.state(self.file)['page'],6)
        self.assertEqual(restored.state(self.file)['offset'],.65)
        self.assertEqual(restored.starred_items()[0]['zoom'],1.3)
        self.assertEqual(self.file.read_bytes(),original)

    def test_unstar_keeps_pdf_and_recent_record(self):
        self.library.remember(self.file,2,1)
        self.library.set_starred(self.file,True)
        self.assertFalse(self.library.set_starred(self.file,False))
        restored=Library(self.data)
        self.assertFalse(restored.is_starred(self.file))
        self.assertEqual(restored.starred_items(),[])
        self.assertEqual(restored.state(self.file)['page'],2)
        self.assertTrue(self.file.is_file())

    def test_identical_pdf_at_different_paths_has_independent_favorites(self):
        other=self.directory/'Copied reader.pdf';other.write_bytes(self.file.read_bytes())
        self.library.remember(self.file,4,1)
        self.library.set_starred(self.file,True)
        self.library.remember(other,9,1.5)
        self.library.set_starred(other,True)
        restored=Library(self.data)
        self.assertEqual(len(restored.starred_items()),2)
        self.assertEqual(restored.state(self.file)['page'],4)
        self.assertEqual(restored.state(other)['page'],9)
        restored.set_starred(other,False)
        self.assertTrue(restored.is_starred(self.file))
        self.assertFalse(restored.is_starred(other))

    def test_missing_pdf_and_malformed_metadata_are_safe(self):
        missing=self.directory/'Missing.pdf'
        self.data.joinpath('library.json').write_text('[]','utf-8')
        self.data.joinpath('starred.json').write_text(json.dumps({'bad':None,'missing':{'path':str(missing),'page':'bad','zoom':'nan','offset':99,'view':[],'updated':{},'starred_at':'nan'}}),'utf-8')
        restored=Library(self.data)
        self.assertTrue(restored.is_starred(missing))
        self.assertEqual(restored.books,{})
        record=restored.starred_items()[0]
        self.assertEqual((record['page'],record['zoom'],record['offset'],record['view']),(0,1,0,'单页'))
        self.assertEqual(restored.state(missing)['page'],0)
        restored.remove_recent(missing)
        restored.set_starred(missing,False)
        self.assertFalse(missing.exists())
        restored.starred_path.write_text('{not json','utf-8')
        self.assertEqual(Library(self.data).starred_items(),[])

    def test_starred_order_is_not_changed_by_reading_progress(self):
        other=self.directory/'Other.pdf';other.write_bytes(b'%PDF other fixture')
        with patch('library.time.time',return_value=100):self.library.set_starred(self.file,True)
        with patch('library.time.time',return_value=200):self.library.set_starred(other,True)
        with patch('library.time.time',return_value=300):self.library.remember(self.file,5,1)
        items=Library(self.data).starred_items()
        self.assertEqual([item['path'] for item in items],[str(other.resolve()),str(self.file.resolve())])
        self.assertEqual(items[1]['page'],5)

    def test_failed_atomic_write_keeps_saved_favorite_file(self):
        self.library.set_starred(self.file,True,{'page':3})
        original=self.library.starred_path.read_bytes()
        with patch('library.os.replace',side_effect=OSError('simulated write failure')):
            with self.assertRaises(OSError):self.library.set_starred(self.directory/'Other.pdf',True)
        self.assertEqual(self.library.starred_path.read_bytes(),original)
        self.assertFalse(self.library.is_starred(self.directory/'Other.pdf'))
        self.assertEqual(len(Library(self.data).starred_items()),1)
        self.assertEqual(list(self.data.glob('tmp*.json')),[])


if __name__=='__main__':unittest.main()
