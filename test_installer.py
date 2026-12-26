"""Exercise the installer in a temporary per-user registry key and config directory."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
import uuid


@unittest.skipUnless(os.name == "nt", "Windows helper")
class Installer(unittest.TestCase):
    def test_lifecycle(self):
        import winreg
        root = Path(__file__).resolve().parent
        if not (root / ".venv/Scripts/python.exe").exists():
            self.skipTest("Run rotation-setup.ps1 -Prepare first")
        key = "Software\\RotationSetupTest" + uuid.uuid4().hex
        with TemporaryDirectory() as tmp:
            script = (root / "rotation-setup.ps1").read_text()
            start = script.index("$key = ")
            end = script.index("$manifest =", start)
            script = script[:start] + "$key = 'HKCU:\\" + key + "'\n" + script[end:]
            script = script.replace("$PSScriptRoot", "'" + str(root).replace("'", "''") + "'")
            self.assertNotIn("Software\\Google", script)
            path = Path(tmp) / "setup.ps1"
            path.write_text(script, encoding="utf-8-sig")

            def run(*args, expected=0):
                r = subprocess.run(["powershell.exe", "-NoProfile", "-File", str(path), *args],
                                   env=dict(os.environ, LOCALAPPDATA=tmp, PIP_NO_INDEX="1"),
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, expected, r.stderr)
                self.assertFalse(r.stderr, r.stderr)
                return r.stdout

            try:
                self.assertFalse(json.loads(run("-Check", expected=1))["ok"])
                for _ in range(2):
                    run("-ExtensionId", "a"*32, "-Account", "test-only")
                result = run("-Check", "-ExtensionId", "a"*32)
                self.assertNotIn("test-only", result)
                self.assertTrue(json.loads(result)["ok"])
                run("-Check", "-ExtensionId", "b"*32, expected=1)
                run("-Remove")
                run("-Remove")
                self.assertFalse(json.loads(run("-Check", expected=1))["ok"])
                self.assertFalse((Path(tmp)/"PasswordRotationAssistant/host.json").exists())
            finally:
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
                except FileNotFoundError:
                    pass
