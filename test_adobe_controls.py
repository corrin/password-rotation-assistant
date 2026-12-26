"""Integration checks against the local Chrome export with disposable inputs."""
import os
from pathlib import Path
from unittest import TestCase, SkipTest

from playwright.sync_api import sync_playwright
from offline_controls import disposable, Unrecorded
from rotation_sandbox import Sandbox


class AdobeControls(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = Path(os.environ.get("LOCALAPPDATA", ".")) / "PasswordRotationAssistant/captures/adobe.com/001/flow.json"
        if not cls.path.exists():
            raise SkipTest("Private recording unavailable")
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(args=["--disable-background-networking", "--host-resolver-rules=MAP * ~NOTFOUND"])
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.ui = Sandbox(self.browser, self.path)
        self.addCleanup(self.ui.close)

    def test_full_recorded_path(self):
        ui = self.ui
        initial = ui.model.password
        ui.play()
        self.assertEqual(ui.extension_steps, ["current", "new"])
        self.assertEqual(ui.session_events, [(7,"login-submit"), (15,"change-password-submit"),
                                             (17,"nav-sign-out"), (21,"login-submit"), (23,"nav-sign-out")])
        self.assertEqual([state for state, _ in ui.navigations], ["login","s7","s10","s15","s17","s21","s23"])
        self.assertEqual(ui.model.old, initial)
        self.assertNotEqual(ui.model.password, initial)
        self.assertFalse(ui.requests)

    def test_unknown_branch_does_not_commit(self):
        ui = self.ui
        ui.fresh()
        initial = ui.model.password
        ui.show("s10")
        self.assertEqual(ui.page.evaluate(ui.adobe, ["new", None]), "waiting")
        with self.assertRaisesRegex(Unrecorded, "change rejection"):
            ui.act("verify-submit", {"current-password":disposable()})
        self.assertEqual(ui.state, "s10")
        self.assertEqual(ui.model.password, initial)
        self.assertFalse(ui.model.visited)
        self.assertFalse(ui.requests)

    def test_missing_navigation(self):
        self.ui.pages["s10"][0].clear()
        with self.assertRaisesRegex(Unrecorded, "missing Adobe form navigation"):
            self.ui.play()
        self.assertIsNone(self.ui.model.old)

    def test_extension_stops_on_invalid_field(self):
        ui = self.ui
        ui.fresh()
        ui.show("s10")
        ui.page.locator("input").evaluate("el=>el.setAttribute('aria-invalid','true')")
        with self.assertRaises(Unrecorded):
            ui.act("verify-submit", {"current-password":ui.model.password})
        self.assertEqual(ui.page.evaluate("window.clicked"), [])

    def test_unrecorded_network_request_blocked(self):
        ui = self.ui
        ui.fresh()
        from playwright.sync_api import Error
        with self.assertRaises(Error):
            ui.page.goto("https://unrecorded.invalid/")
        self.assertEqual(ui.requests, ["document"])
