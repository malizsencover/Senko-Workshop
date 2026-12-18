"""Minimal Steam and package fixtures for the Workshop update path."""
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import catalogue as cat
import library as lib


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.game = base / 'steamapps' / 'common' / cat.GAME
        self.cache = base / 'cache'
        self.db = lib.Library(self.game, self.cache)
        self.paks = self.db.paks
        self.paks.mkdir(parents=True)
        self.acf = base / 'steamapps' / 'appmanifest_4150720.acf'
        self.install()
        for name in cat.STOCK:
            (self.paks / name).write_bytes(name.encode('ascii'))
        self.toc = self.paks / (cat.STEM + '.utoc')
        header = bytearray(144)
        header[:16] = b'-==--==--==--==-'
        header[16] = 8
        struct.pack_into('<II', header, 20, 144, 163)
        struct.pack_into('<I', header, 52, 1)
        header[56:64] = bytes.fromhex('0102030405060708')
        self.toc.write_bytes(header)

    def install(self, **fields):
        values = dict(appid='4150720', installdir=self.game.name, StateFlags='4',
                      buildid='30202020', TargetBuildID='0')
        values.update(fields)
        contents = '\n'.join(f'"{k}" "{v}"' for k, v in values.items())
        self.acf.write_text('"AppState"\n{\n' + contents + '\n}', 'utf-8-sig')

    def test_steam_installation(self):
        self.assertEqual(cat.steam_build(self.game), '30202020')
        self.assertIsNone(cat.steam_build(self.cache))
        self.install(TargetBuildID='30202020')
        self.assertEqual(cat.steam_build(self.game), '30202020')
        for changes in (dict(appid='23'), dict(installdir='other'), dict(StateFlags='6'),
                        dict(TargetBuildID='30202021'), dict(buildid='3/4'),
                        dict(buildid='0'), dict(BuildID='30202021')):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.install(**changes)
                cat.steam_build(self.game)
        self.acf.unlink()
        with self.assertRaises(ValueError):
            cat.steam_build(self.game)

    def test_only_content_changes_require_a_new_index(self):
        self.db.check()
        self.assertTrue(self.db.updated)
        self.assertEqual(self.db.header, '010203040506070800000006')
        self.assertEqual(self.db.chunk_count, 163)
        self.install(buildid='30202021')
        with self.assertRaisesRegex(ValueError, 'Reopen Workshop'):
            self.db.check()
        second = lib.Library(self.game, self.cache)
        second.check()
        self.assertEqual(second.cache, self.db.cache)
        self.assertNotEqual(second.build_id, self.db.build_id)
        (self.paks / cat.STOCK[0]).write_bytes(b'changed game package')
        with self.assertRaisesRegex(ValueError, 'Reopen Workshop'):
            second.check()
        third = lib.Library(self.game, self.cache)
        third.check()
        self.assertNotEqual(third.cache, second.cache)

    def test_editor_respects_episode_even_if_game_not_running(self):
        manifest, chunk = self.create_layer()
        for slot in (self.paks/'SenkoReel137', self.paks.parent/'.reel137-stage'):
            slot.mkdir()
            with self.assertRaisesRegex(ValueError, 'Story episode'):
                self.db.change()
            with self.assertRaisesRegex(ValueError, 'Story episode'):
                self.db.park()
            self.assertTrue(manifest.is_file() and chunk.is_file())
            self.assertFalse(self.db.lock.exists())
            slot.rmdir()

    @patch.object(lib, 'idle')
    def test_commit_rechecks_story_session(self, idle):
        manifest, _ = self.create_layer()
        def trigger(_items, lock, progress, *, character_name=None):
            (self.paks/'SenkoReel137').mkdir()
            return lock/'unused'
        with patch.object(self.db, 'build', trigger), self.assertRaisesRegex(ValueError, 'Story episode'):
            self.db.change()
        self.assertTrue(manifest.exists())
        self.assertFalse(self.db.lock.exists())

    @unittest.skipUnless(lib.os.name=='nt', 'Win32 named mutex')
    def test_writer_excludes_other_windows_threads(self):
        result=[]
        def attempt():
            try:
                with lib.package_writer():
                    result.append('locked')
            except RuntimeError:
                result.append('busy')
        with lib.package_writer():
            t=threading.Thread(target=attempt)
            t.start();t.join(5)
        attempt()
        self.assertEqual(result,['busy','locked'])

    def test_missing_and_zero_global_package_give_recovery_steps(self):
        p=self.paks/'global.ucas'
        p.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'Empty game package: global.ucas.*verify game files in Steam'):
            cat.stamp(self.paks)
        p.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing game package: global.ucas.*verify game files in Steam'):
            cat.stamp(self.paks)

    @unittest.skipUnless(lib.os.name=='nt', 'Case-insensitive Steam folder')
    def test_windows_spelling_does_not_create_a_second_package(self):
        previous=cat.stamp(self.paks)
        p=self.paks/'global.ucas'
        p.rename(self.paks/'GLOBAL.UCAS')
        if not p.is_file():
            self.skipTest('Folder is case sensitive')
        self.assertEqual(cat.stamp(self.paks), previous)

    def test_change_during_hashing(self):
        def update(*_):
            self.install(StateFlags='6')
        with self.assertRaises(ValueError):
            self.db.check(update)
        self.assertIsNone(self.db.stamp)
        self.assertFalse(self.cache.exists())

    def test_unrecognized_container(self):
        header = bytearray(self.toc.read_bytes())
        for offset, value in ((0, 0), (16, 9), (20, 0), (24, 0), (52, 2)):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                changed = header.copy()
                changed[offset] = value
                self.toc.write_bytes(changed)
                cat.layout(self.paks)
        (self.paks / 'extra.pak').write_bytes(b'unknown')
        with self.assertRaisesRegex(ValueError, 'extra package'):
            cat.stamp(self.paks)

    def test_cache_writer_is_exclusive_and_releases_on_failure(self):
        self.cache.mkdir()
        with self.assertRaisesRegex(RuntimeError, 'already indexing'):
            with cat.index_lock(self.cache), cat.index_lock(self.cache):
                self.fail('two cache writers acquired the same lock')
        with cat.index_lock(self.cache):
            pass

    def test_cancel_extraction_preserves_saved_edits_and_index(self):
        self.db.check()
        self.db.edits.mkdir(parents=True)
        index = self.db.cache / 'catalog-2.json'
        index.write_bytes(b'previous index')
        edit = self.db.edits / 'custom'
        edit.write_bytes(b'my assets')
        stopped = threading.Event()

        def unpack(paks, stage, updated, report):
            (stage / 'partial').write_bytes(b'partial')
            stopped.set()
            report(21, 'Extracting')

        with patch.object(cat, 'unpack', unpack), self.assertRaisesRegex(RuntimeError, 'Cancelled'):
            self.db.load(cancel=stopped)
        self.assertEqual(index.read_bytes(), b'previous index')
        self.assertEqual(edit.read_bytes(), b'my assets')
        self.assertFalse(list(self.db.cache.glob('index-*')))
        self.assertFalse(self.db.active.exists())

    def create_layer(self):
        self.db.check()
        layer = self.db.active
        layer.mkdir()
        files = {}
        for ext in ('.pak', '.utoc', '.ucas'):
            p = layer / (lib.NAME + ext)
            p.write_bytes(ext.encode('ascii'))
            files[p.name] = lib.digest(p)
        manifest = layer / 'workshop.json'
        lib.write(manifest, dict(profile=self.db.profile, build=self.db.build_id, items={}, files=files))
        lines = ['SenkoWorkshop/1'] + [self.db.hashes[n] for n in cat.STOCK]
        lines += list(files.values()) + [lib.digest(manifest)]
        (layer / cat.PROOF).write_bytes(('\n'.join(lines) + '\n').encode('ascii'))
        return manifest, p

    @patch.object(lib, 'idle')
    def test_recover_supported_layer_when_new_catalogue_is_unreadable(self, _idle):
        manifest, chunk = self.create_layer()
        before = lib.digest(chunk)
        self.toc.write_bytes(b'new container format')
        fresh = lib.Library(self.game, self.cache)
        with self.assertRaisesRegex(ValueError, 'Unsupported game container'):
            fresh.load()
        self.assertTrue(fresh.layer_conflict)
        self.assertIsNone(fresh.pending_layer)
        self.assertTrue(manifest.is_file())
        self.install(StateFlags='6')
        with self.assertRaises(ValueError):
            fresh.park()
        self.assertTrue(manifest.is_file())
        self.install()
        backup = fresh.park()
        self.assertFalse(fresh.active.exists())
        self.assertEqual(lib.digest(backup / chunk.name), before)
        self.assertEqual(self.toc.read_bytes(), b'new container format')

    def test_layer_is_bound_to_packages_and_manifest(self):
        manifest, p = self.create_layer()
        self.assertEqual(self.db.current(), {})
        (self.paks / cat.STOCK[0]).write_bytes(b'new bytes')
        fresh = lib.Library(self.game, self.cache)
        fresh.check()
        with self.assertRaisesRegex(ValueError, 'Rebuild'):
            fresh.current()
        self.assertEqual(fresh.pending_layer['profile'], self.db.profile)
        manifest.write_bytes(manifest.read_bytes() + b' ')
        with self.assertRaisesRegex(ValueError, 'compatibility record'):
            self.db.current()
        p.write_bytes(b'unexpected bytes')
        with self.assertRaisesRegex(ValueError, 'changed externally'):
            self.db.current()
