"""Regression tests for .senkomod interchange. No game installation required."""
import tempfile, json, unittest, zipfile, threading, hashlib, wave, struct
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import library as lib
import media
import studio

class SharingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.db=lib.Library(self.root/'game',self.root/'workspace'/'Cache')
        self.k='1'*24
        self.db.assets[self.k]=dict(kind='Image',name='Preview',path=media.GAME+'/Content/Art/Preview.uasset',w=11,h=9,depth=1,key=self.k)
        self.folder=self.db.edits/('a'*64)
        self.folder.mkdir(parents=True)
        self.img=self.folder/'view.png'
        Image.new('RGBA',(11,9),(87,5,2,255)).save(self.img)
        lib.write(self.folder/'checks.json',{'view.png':lib.digest(self.img)})
        self.db.active_map={self.k:dict(id='a'*64,name='Example.png')}
        self.path=self.root/'Night.senkomod'
        self.saved=studio.save_mod(self.db,[self.k],'Лисья ночь','S',self.path,self.progress)
    def progress(self,*args):pass
    def fixture(self,mutator):
        with zipfile.ZipFile(self.path) as z:files={f:z.read(f) for f in z.namelist()}
        info=json.loads(files.pop('manifest.json'))
        mutator(info,files)
        with zipfile.ZipFile(self.path,'w') as z:
            for name,data in files.items():z.writestr(name,data)
            z.writestr('manifest.json',json.dumps(info))
    def reject(self,mutator):
        self.fixture(mutator)
        with self.assertRaises(ValueError):studio.inspect_mod(self.db,self.path)
    def test_media_only(self):
        data=studio.inspect_mod(self.db,self.saved)
        self.assertEqual(data['title'],'Лисья ночь')
        self.assertNotIn(str(self.root),json.dumps(data))
        with zipfile.ZipFile(self.path) as z:
            self.assertEqual(set(z.namelist()),{'manifest.json','media/'+self.k+'.png'})
            target=studio.extract_checked(z,data['items'][0],self.root)
            studio.check_media(self.db.assets[self.k],target)
        self.assertEqual(lib.digest(self.path),lib.digest(studio.copy_mod(self.db,self.path)))
    def test_extraneous_file(self):self.reject(lambda m,f:f.update({'../unexpected.txt':b'unexpected'}))
    def test_build_mismatch(self):self.reject(lambda m,f:m.update(build='other'))
    def test_valid_preset_from_another_build(self):
        self.fixture(lambda m,f:m.update(build='30001234'))
        info=studio.inspect_mod(self.db,self.path)
        self.assertEqual(info['build'],'30001234')
        with zipfile.ZipFile(self.path) as z:
            local=studio.extract_checked(z,info['items'][0],self.root)
            studio.check_media(self.db.assets[self.k],local)
            with self.assertRaises(ValueError):
                studio.check_media(dict(self.db.assets[self.k],w=12),local)
    def test_mismatched_build_does_not_bypass_asset_checks(self):
        def mutate(m,f):
            m['build']='30001234'
            m['items'][0]['kind']='Audio'
        self.reject(mutate)
    def test_preset_export_records_current_build(self):
        self.db.build_id='30000200'
        path=studio.save_mod(self.db,[self.k],'New','S',self.root/'New.senkomod',self.progress)
        self.assertEqual(studio.inspect_mod(self.db,path)['build'],self.db.build_id)
    def test_incorrect_size(self):self.reject(lambda m,f:m['items'][0].update(size=3))
    def test_unrecognized_key(self):self.reject(lambda m,f:m['items'][0].update(key='0'*24))
    def test_unrecognized_format(self):self.reject(lambda m,f:m.update(version=2))
    def test_json_boolean_is_not_a_revision(self):self.reject(lambda m,f:m.update(version=True))
    def test_decimal_is_not_a_revision(self):self.reject(lambda m,f:m.update(version=1.0))
    def test_duplicate_manifest_keys(self):
        with zipfile.ZipFile(self.path) as z:files={f:z.read(f) for f in z.namelist()}
        files['manifest.json']=b'{"version":0,'+files['manifest.json'].lstrip()[1:]
        with zipfile.ZipFile(self.path,'w') as z:
            for name,data in files.items():z.writestr(name,data)
        with self.assertRaises(ValueError):studio.inspect_mod(self.db,self.path)
    def transaction(self):
        db=self.db
        db.active.mkdir(parents=True)
        (db.active/'proof').write_text('a')
        lib.write(studio.checkpoint(db),dict(game=str(db.root),before={},after=db.active_map))
        self.assertTrue(studio.can_undo(db))
        self.enterContext(patch.object(lib,'idle'))
        self.enterContext(patch.object(db,'check'))
        self.enterContext(patch.object(db,'installed',side_effect=lambda:(db.active_map.copy(),db.character_name)))
        self.enterContext(patch.object(db,'convert',return_value=dict(id='b'*64)))
        def build(items,work,progress,*,character_name=None):
            stage=work/'new'
            stage.mkdir()
            (stage/'proof').write_text(items[self.k]['id'][0])
            return stage
        self.enterContext(patch.object(db,'build',side_effect=build))
        info=studio.inspect_mod(db,self.saved)
        return lambda:studio.apply_mod(db,self.saved,info,[self.k],self.progress)
    def test_failed_build_keeps_last_undo(self):
        apply=self.transaction()
        old=studio.checkpoint(self.db).read_bytes()
        with patch.object(self.db,'build',side_effect=ValueError('build error')):
            with self.assertRaisesRegex(ValueError,'build error'):apply()
        self.assertEqual(studio.checkpoint(self.db).read_bytes(),old)
        self.assertTrue(studio.can_undo(self.db))
        self.assertEqual((self.db.active/'proof').read_text(),'a')
    def test_checkpoint_failure_rolls_back_published_layer(self):
        apply=self.transaction()
        def full(*args):
            self.assertEqual((self.db.active/'proof').read_text(),'b')
            raise OSError('disk full')
        with patch.object(lib,'write',side_effect=full):
            with self.assertRaisesRegex(OSError,'disk full'):apply()
        self.assertTrue(studio.can_undo(self.db))
        self.assertEqual((self.db.active/'proof').read_text(),'a')
        self.assertFalse(self.db.lock.exists())
    def test_apply_then_undo_restores_previous_set(self):
        apply=self.transaction()
        original=self.db.active_map.copy()
        apply()
        self.assertTrue(studio.can_undo(self.db))
        self.assertEqual((self.db.active/'proof').read_text(),'b')
        studio.undo_mod(self.db,self.progress)
        self.assertEqual(self.db.active_map,original)
        self.assertEqual((self.db.active/'proof').read_text(),'a')
        self.assertFalse(studio.can_undo(self.db))
    def test_bad_filename(self):self.reject(lambda m,f:m['items'][0].update(name='../file.png'))
    def test_changed_hash(self):
        self.fixture(lambda m,f:m['items'][0].update(sha256='b'*64))
        with self.assertRaises(ValueError):studio.copy_mod(self.db,self.path)
    def test_copy_to_game_blocked(self):
        with self.assertRaises(ValueError):studio.copy_mod(self.db,self.path,self.db.root/'mod.senkomod')
    def test_no_overwrite(self):
        a=studio.export_many(self.db,[self.k],self.root,self.progress,custom=True)
        b=studio.export_many(self.db,[self.k],self.root,self.progress,custom=True)
        self.assertNotEqual(a,b)
        self.assertEqual((a/'Art/Preview.png').read_bytes(),self.img.read_bytes())
    def test_export_cancel(self):
        flag=threading.Event();flag.set()
        with self.assertRaises(studio.Cancelled):studio.export_many(self.db,[self.k],self.root,self.progress,custom=True,cancel=flag)
        self.assertFalse(list(self.root.glob('Senko Image*')))
    def test_bad_duplicate_sound(self):
        payload=bytearray(180)
        for at,index in [(12,1),(112,3)]:
            payload[at:at+4]=b'ABEU'
            struct.pack_into('<4I',payload,at+40,index,20,20,0)
        info=dict(at=112,blocks=1)
        self.assertEqual(len(media.audio_copies(info,payload,b'a'*40)),2)
        with self.assertRaises(ValueError):media.audio_copies(info,payload,b'a'*39+b'b')

if __name__=='__main__':unittest.main()
