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

    def test_compact_russian(self):
        self.check_layout(True, 1024, 600)

    def test_default_english(self):
        self.check_layout(False, 1400, 855)
