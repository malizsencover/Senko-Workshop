"""Offline tests use only scratch folders. No Steam installation or game data required."""
import tempfile,struct,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import library as lib
import media

class WorkshopTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.db=lib.Library(self.folder/'test',self.folder/'cache')
        self.db.paks.mkdir(parents=True)
        idle=patch.object(lib,'idle')
        idle.start()
        self.addCleanup(idle.stop)
    def install_fixture(self):
        path=self.db.active
        path.mkdir()
        files={}
        for ext in ('.pak','.utoc','.ucas'):
            p=path/(lib.NAME+ext)
            p.write_bytes(b'fixture')
            files[p.name]=lib.digest(p)
        lib.write(path/'workshop.json',dict(build=lib.BUILD,items={},files=files))
    def check_video_pixels(self,width,padding):
        import numpy as np
        from main import preview_image
        from unittest.mock import Mock
        height=600 if width==1320 else 4
        raw=np.full((height,width*3+padding),199,dtype='uint8')
        pixels=raw[:,:width*3].reshape(height,width,3)
        pixels[:,:,0]=np.arange(width,dtype='uint8')
        pixels[:,:,1]=np.arange(height,dtype='uint8')[:,None]
        pixels[:,:,2]=88
        self.assertEqual(pixels.strides[0],width*3+padding)
        self.assertEqual(pixels.flags.c_contiguous,padding==0)
        frame=Mock()
        frame.to_ndarray.return_value=pixels
        image=preview_image(frame)
        frame.to_ndarray.assert_called_once_with(format='rgb24')
        self.assertEqual((image.width(),image.height()),(width,height))
        expected=pixels.tobytes()
        raw.fill(0)
        rows=np.frombuffer(image.constBits(),dtype='uint8').reshape(height,image.bytesPerLine())
        self.assertEqual(rows[:,:width*3].tobytes(),expected)
    def test_event_010_090_preview(self):
        self.check_video_pixels(1320,24)
    def test_aligned_preview(self):
        self.check_video_pixels(2560,0)
    def test_odd_width_preview(self):
        self.check_video_pixels(29,9)
    def test_clean_remove(self):
        self.install_fixture()
        with patch.object(self.db,'check'):
            self.db.change()
        self.assertFalse(self.db.active.exists())
        self.assertFalse(self.db.lock.exists())
    def test_rollback(self):
        self.install_fixture()
        with patch.object(self.db,'check'),patch.object(self.db,'build',side_effect=ValueError('bad media')):
            with self.assertRaises(ValueError):self.db.change()
        self.assertTrue((self.db.active/'workshop.json').exists())
        self.assertFalse(self.db.lock.exists())
    def test_unknown_file(self):
        self.install_fixture()
        p=self.db.active/'save.me'
        p.write_text('retain')
        with self.assertRaises(ValueError):self.db.park()
        self.assertEqual('retain',p.read_text())
    def test_tamper(self):
        self.install_fixture()
        (self.db.active/(lib.NAME+'.pak')).write_bytes(b'changed')
        with self.assertRaises(ValueError):self.db.current()
    def test_stale_build_recovery(self):
        self.install_fixture()
        dest=self.db.park()
        self.assertTrue((dest/'workshop.json').exists())
        self.assertFalse(self.db.active.exists())
    def test_lock(self):
        self.db.lock.mkdir()
        with patch.object(self.db,'check'), self.assertRaises(RuntimeError):self.db.change()
        self.assertTrue(self.db.lock.is_dir())
    def test_cache_inside_game_paks(self):
        with self.assertRaises(ValueError):lib.Library(self.db.root,self.db.paks)
    def test_block_sizes(self):
        for fmt in ('BC7','BC5','DXT1','DXT5','FloatRGBA','G8','B8G8R8A8'):
            for w,h in [(1,1),(8,9),(13,16)]:
                im=Image.new('RGBA',(w,h),(14,189,110,70))
                self.assertEqual(len(media.compress(im,fmt)),media.storage(fmt,w,h))
    def test_header(self):
        self.assertEqual(lib.container_header(lib.SEED,[]),lib.SEED)
        self.assertEqual(lib.SEED[8:16].hex(),lib.CID)
    def test_malformed(self):
        self.assertIsNone(media.inspect_media('x','x',b'not a texture',0))
if __name__=='__main__':unittest.main()
