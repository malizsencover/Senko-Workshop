"""Offline tests. These tiny made-up records are not game content."""
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import json
import struct
import unittest
import zipfile

import character as ch
import library as lib
import studio
from media import GAME


def table():
    # One export with one editable row and a row that must not be touched.
    langs = sorted(ch.LANGUAGES)
    count = lambda n: struct.pack('<i', n)
    field = ch.string_field
    header = bytearray(112)
    struct.pack_into('<I', header, 4, len(header))
    struct.pack_into('<I', header, 32, 56)
    cells = b'\x01\x05' + count(len(langs)) + b''.join(map(field, langs)) + count(2)
    for key, text in ((ch.BOARD, 'FEMME'), ('DESC', 'In the library.')):
        cells += b'\x00\x05' + field(key) + count(len(langs))
        cells += b''.join(field(text, lang == 'ja') for lang in langs)
    struct.pack_into('<Q', header, 64, len(cells) + 4)
    return bytes(header) + cells + b'\0'*8


class CharacterNames(unittest.TestCase):
    def test_international_names(self):
        for value in ('Luna','Луна','ミク','夜空','팜','Mikão',"D'Arcy",'Rin-01','A B','L'*16):
            with self.subTest(name=value):
                self.assertEqual(ch.clean(value),value)
        self.assertEqual(ch.clean('  E\u0301ve '),'Éve')

    def test_invalid_name(self):
        for value in (None,12,True,[],{},'', '  ', 'A'*17,'A  B','<img>', 'A{0}','%1','$x',
                      'A\x00','A\n','\rA','A\u202e','A\u200d','A\u2066','a\ufeff','a\ufe0f',
                      'A\u3164','\u0301A','😺','\ud800','../x','..','X\\Y'):
            with self.subTest(name=repr(value)), self.assertRaises(ValueError):
                ch.clean(value)

    def test_fstrings_and_bounds(self):
        for value in ('A','Соня','初音ミク','L'*16):
            src=table()
            result,labels=ch.localize(src,value)
            self.assertEqual(labels,ch.LANGUAGES)
            self.assertEqual(len(list(ch.fields(result))),30)
            self.assertEqual(result[:64],src[:64])
            self.assertEqual(result[72:112],src[72:112])
            self.assertEqual(result[-8:],src[-8:])
            for k,l,lo,hi,wide,s in ch.fields(result):
                self.assertEqual(s,value if k==ch.BOARD else 'In the library.')
                if k==ch.BOARD:
                    self.assertEqual(wide,l=='ja' or not value.isascii())

    def test_bad_cells_fail_closed(self):
        src=table()
        for off in (4,32,64,114,118):
            b=bytearray(src)
            struct.pack_into('<I',b,off,2**31)
            with self.assertRaises(ValueError):list(ch.fields(bytes(b)))
        with self.assertRaises(ValueError):list(ch.fields(src[:-1]))

    def test_english_name_is_not_recursively_replaced(self):
        self.assertEqual(ch.substitute('X','en','Femme Soule, Femme','Femme 2'),'Femme 2, Femme 2')
        self.assertEqual(ch.substitute('X','en','La femme','Luna'),'La femme')
        self.assertEqual(ch.substitute('X','ru','Фамм Суль','Соня'),'Соня')
        self.assertEqual(ch.substitute('X','ko','팜은','미쿠'),'미쿠는')
        self.assertEqual(ch.substitute('X','ko','팜은','린'),'린은')

    def test_unknown_tables_fail_closed(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,'unavailable'):
                list(ch.generate(Path(tmp),{},'X'))
            with self.assertRaises(ValueError):
                list(ch.generate(Path(tmp),{},'../X'))


class NameTemplates(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.db=lib.Library(self.root/'game',self.root/'here/Cache')
        self.db.build_id='27430232'
        self.db.character_name='Соня'
        self.path=self.root/'Test.senkomod'
        self.progress=lambda *_:None
        studio.save_mod(self.db,[],'Demo','',self.path,self.progress)
        self.info=studio.inspect_mod(self.db,self.path)

    def test_name_only(self):
        self.assertEqual(self.info['version'],2)
        self.assertEqual(self.info['character_name'],'Соня')
        self.assertEqual(self.info['items'],[])
        with zipfile.ZipFile(self.path) as z:self.assertEqual(z.namelist(),['manifest.json'])
        self.assertLess(self.path.stat().st_size,1024)
        copy=studio.copy_mod(self.db,self.path)
        self.assertEqual(self.path.read_bytes(),copy.read_bytes())

    def test_no_empty_template(self):
        with self.assertRaises(ValueError):
            studio.save_mod(self.db,[],'Empty','',self.path,self.progress,include_name=False)
        self.assertEqual(studio.inspect_mod(self.db,self.path),self.info)

    def test_legacy_cannot_hide_a_name(self):
        for version, name in ((1,'Luna'), (2,''), (True,'A'),(2.0,'A'), (3,'A'),(2,'A\n'),
                              (2,None), (2,' A'),(2,'{name}'),(2,'A'*17)):
            data=dict(self.info,version=version, character_name=name)
            with zipfile.ZipFile(self.path,'w') as z:
                z.writestr('manifest.json',json.dumps(data))
            with self.subTest(data=data),self.assertRaises(ValueError):
                studio.inspect_mod(self.db,self.path)

    def test_no_hidden_container(self):
        with zipfile.ZipFile(self.path,'a') as z:
            z.writestr('Scripts/extra.uasset',b'not accepted')
        with self.assertRaises(ValueError):studio.inspect_mod(self.db,self.path)

    def test_do_not_replace_by_default(self):
        self.db.character_name='Existing'
        with patch.object(self.db,'change') as change, self.assertRaises(ValueError):
            studio.apply_mod(self.db,self.path,self.info,[],self.progress)
        change.assert_not_called()

    def test_commit_rechecks_name(self):
        self.db.paks.mkdir(parents=True)
        self.db.cache.mkdir(parents=True)
        def write_layer(items,lock,progress,*,character_name):
            out=lock/'mock';out.mkdir()
            if character_name is not None:(out/'text').write_text(character_name,'utf-8')
            return out
        self.db.character_name=None
        self.enterContext(patch.object(lib,'idle'))
        self.enterContext(patch.object(self.db,'check'))
        self.enterContext(patch.object(self.db,'build',side_effect=write_layer))
        self.enterContext(patch.object(self.db,'installed',side_effect=lambda:({},self.db.character_name)))
        self.db.change(character_name='Luna')
        self.assertEqual(self.db.character_name,'Luna')
        def apply():
            studio.apply_mod(self.db,self.path,self.info,[],self.progress,include_name=True)
        with patch.object(lib,'write',side_effect=OSError('disk full')),self.assertRaises(OSError):
            apply()
        self.assertEqual(self.db.character_name,'Luna')
        self.assertEqual((self.db.active/'text').read_text('utf-8'),'Luna')
        apply()
        self.assertTrue(studio.can_undo(self.db))
        self.assertEqual(self.db.character_name,'Соня')
        studio.undo_mod(self.db,self.progress)
        self.assertEqual(self.db.character_name,'Luna')
        self.assertFalse(studio.can_undo(self.db))
        self.db.change(character_name=None)
        self.assertFalse(self.db.active.exists())

    def test_incoming_name_cannot_change_between_review_and_commit(self):
        with zipfile.ZipFile(self.path,'w') as z:
            z.writestr('manifest.json',json.dumps(dict(self.info,character_name='Other')))
        self.db.cache.mkdir(parents=True)
        with patch.object(self.db,'change',side_effect=lambda **k:k['batch']({})),self.assertRaisesRegex(ValueError,'changed'):
            studio.apply_mod(self.db,self.path,self.info,[],self.progress,include_name=True)


if __name__=='__main__':
    unittest.main()

