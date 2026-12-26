"""Tests for the Windows-only parts. Skipped everywhere else."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if sys.platform == "win32":
    import winreg

    import windows


@unittest.skipUnless(sys.platform == "win32", "only on Windows")
class WindowsTest(unittest.TestCase):
    def setUp(self):
        name = mock.patch.object(windows, "NAME", "Tux Weather test")       # leaves the real setting alone
        name.start()
        self.addCleanup(name.stop)
        self.addCleanup(windows._delete, windows.APPROVED)
        self.addCleanup(windows._delete, windows.RUN)

    def test_login_on_and_off(self):
        self.assertFalse(windows.login_on())
        windows.set_login(True)
        self.assertTrue(windows.login_on())
        self.assertEqual(windows._read(windows.RUN), windows.command())
        windows.set_login(False)
        self.assertFalse(windows.login_on())
        windows.set_login(False)

    def test_turned_off_in_task_manager(self):
        windows.set_login(True)
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, windows.APPROVED) as key:
            winreg.SetValueEx(key, windows.NAME, 0, winreg.REG_BINARY, b"\x03" + bytes(11))
        self.assertFalse(windows.login_on())
        windows.set_login(True)
        self.assertTrue(windows.login_on())

    def test_installed_path_with_spaces(self):
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", r"C:\My Apps\Tux Weather.exe"):
            self.assertEqual(windows.command(), r'"C:\My Apps\Tux Weather.exe"')

    def test_certificates(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("SSL_CERT_FILE", None)
            windows.trust_certificates()
            self.assertTrue(Path(os.environ["SSL_CERT_FILE"]).is_file())


if __name__ == "__main__":
    unittest.main()
