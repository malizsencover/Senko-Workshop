"""One editor per Windows session. No persistent lock or network listener."""
import os

SHOW = r'Local\SenkoWorkshop.4150720.Show.1'
READY = r'Local\SenkoWorkshop.4150720.Ready.1'

class Instance:
    def __init__(self):
        self.owner = True
        if os.name != 'nt':
            return
        import ctypes as c
        from ctypes import wintypes as w
        api = self.api = c.WinDLL('kernel32', use_last_error=True)
        api.CreateEventW.argtypes = [w.LPVOID, w.BOOL, w.BOOL, w.LPCWSTR]
        api.CreateEventW.restype = w.HANDLE
        api.SetEvent.argtypes = api.CloseHandle.argtypes = [w.HANDLE]
        api.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
        api.WaitForSingleObject.restype = w.DWORD
        c.set_last_error(0)
        self.event = api.CreateEventW(None, False, False, SHOW)
        if not self.event:
            raise c.WinError(c.get_last_error())
        self.owner = c.get_last_error() != 183  # ERROR_ALREADY_EXISTS
        if not self.owner:
            api.SetEvent(self.event)
            api.CloseHandle(self.event)

    def attach(self, window):
        if os.name != 'nt':
            return
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        self.ready = self.api.CreateEventW(None, True, True, READY)
        def activate():
            if self.api.WaitForSingleObject(self.event, 0) == 0:
                if window.isMinimized(): window.showNormal()
                w = QApplication.activeModalWidget() or window
                w.raise_()
                w.activateWindow()
        self.timer = QTimer(window)
        self.timer.timeout.connect(activate)
        self.timer.start(160)
