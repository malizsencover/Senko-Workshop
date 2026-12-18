"""Check Workshop geometry during real Qt layout passes without a Steam install."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication

import library
import main


class WorkshopLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')

    def check_layout(self, russian, width, height):
        with tempfile.TemporaryDirectory() as tmp, patch.object(main, 'RU', russian):
            db = library.Library(Path(tmp) / 'test', Path(tmp) / 'cache')
            # Supply the scan events directly so no worker touches the filesystem.
            with patch.object(main.Window, 'task'):
                win = main.Window(db)
            try:
                win.resize(width, height)
                win.stack.setCurrentWidget(win.waitpage)
                win.show()
                self.app.processEvents()
                before = win.size()
                for i in range(520):
                    stage = 'Checking Steam files' if i < 320 else 'Unpacking game assets'
                    win.progress(2 + i // 10, stage)
                    if i % 40 == 0:
                        self.app.processEvents()
                        self.assertEqual(win.size(), before)
                        self.assertLess(win.bar.geometry().bottom(), win.height())
                win.loading = False
                win.elapsed.stop()
                win.stack.setCurrentWidget(win.page)
                win.transport.show()
                self.app.processEvents()
                win.resize(width, height)
                self.app.processEvents()
                self.assertEqual(win.size(), before)
                for widget in (win.stage, win.toggle, win.save, win.replace, win.reset):
                    self.assertTrue(widget.isVisible())
                    rect = widget.rect().translated(widget.mapTo(win, widget.rect().topLeft()))
                    self.assertTrue(win.rect().contains(rect), (widget.objectName(), rect))
            finally:
                win.close()
                win.deleteLater()
                self.app.processEvents()

    def test_search_during_preview_is_not_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = library.Library(Path(tmp) / 'game', Path(tmp) / 'cache')
            with patch.object(main.Window, 'task'):
                win = main.Window(db)
            win.loading = False
            win.elapsed.stop()
            try:
                db.assets = {
                    key: dict(name=key, kind='Audio', path='Content/' + key + '.uasset')
                    for key in ('BELL', 'CHEERS')
                }
                win.mode = 'Audio'
                with patch.object(win, 'preview'):
                    win.search.setText('bell')
                    win.busy = True
                    # A single-shot timer is inactive when its callback starts.
                    win.search_timer.stop()
                    win.search_timer.timeout.emit()
                    self.assertTrue(win.search_timer.isActive())
                    # A newer query supersedes the deferred one.
                    win.search.setText('cheers')
                    win.busy = False
                    win.search_timer.timeout.emit()
                    self.assertEqual(win.visibleKeys(), ['CHEERS'])
                    self.assertEqual(win.k, 'CHEERS')
                    self.assertFalse(win.search_timer.isActive())
            finally:
                win.busy = False
                win.close()
                win.deleteLater()
                self.app.processEvents()

    def test_compact_russian(self):
        self.check_layout(True, 1024, 600)

    def test_default_english(self):
        self.check_layout(False, 1400, 855)

    def test_name_dialog_and_optional_template_field(self):
        for ru in (True,False):
            with tempfile.TemporaryDirectory() as tmp, self.subTest(ru=ru):
                main.RU=ru
                db=library.Library(Path(tmp)/'game',Path(tmp)/'workspace/Cache')
                db.character_name='Luna'
                with patch.object(main.Window,'task'):
                    win=main.Window(db)
                win.elapsed.stop()
                win.loading=False
                try:
                    panel=main.NamePanel(win)
                    panel.show()
                    self.app.processEvents()
                    self.assertFalse(panel.ok.isEnabled())
                    panel.edit.setText('Мику')
                    self.assertTrue(panel.ok.isEnabled())
                    self.assertEqual(panel.preview.text,'Мику')
                    panel.edit.setText('<bad>')
                    self.assertFalse(panel.ok.isEnabled())
                    panel.restore.click()
                    self.assertIsNone(panel.value)
                    self.assertTrue(panel.ok.isEnabled())
                    panel.reject()
                    share=main.TemplatePanel(win,create=True)
                    share.title.setText('Test')
                    self.assertTrue(share.ok.isEnabled() and share.include_name)
                    share.nameCheck.setChecked(False)
                    self.assertFalse(share.ok.isEnabled())
                    share.reject()
                    preset=main.studio.save_mod(db,[],'Test','',Path(tmp)/'Test.senkomod',lambda *_:None)
                    db.character_name='Existing'
                    incoming=main.TemplatePanel(win,preset)
                    self.assertFalse(incoming.include_name or incoming.ok.isEnabled())
                    incoming.nameCheck.setChecked(True)
                    self.assertTrue(incoming.ok.isEnabled() and incoming.include_name)
                    self.assertEqual(incoming.keys,[])
                    self.assertEqual(incoming.nameBoard.text,'Luna')
                    incoming.reject()
                finally:
                    win.close()
                    win.deleteLater()
                    self.app.processEvents()
