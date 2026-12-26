"""Offline browser checks for sign-in identity and trusted submission detection."""
import json
from pathlib import Path
import unittest

from playwright.sync_api import sync_playwright

SIGNALS = json.loads(Path(__file__).with_name("rotation").joinpath("signals.json").read_text(encoding="utf8"))
MODEL = Path(__file__).with_name("rotation").joinpath("model.js").read_text(encoding="utf8")


def signal_function():
    start = MODEL.index("export function signInSignal")
    end = MODEL.index("// Runs in the isolated world", start)
    return MODEL[start:end].replace("export ", "", 1)


class AdobeSignIn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch(args=["--disable-background-networking",
                                                   "--host-resolver-rules=MAP * ~NOTFOUND"])
        cls.addClassCleanup(cls.browser.close)

    def open(self, url, body, javascript=True):
        page = self.browser.new_page(offline=True, java_script_enabled=javascript, service_workers="block")
        self.addCleanup(page.close)
        page.route(url, lambda route: route.fulfill(content_type="text/html", body=body))
        page.goto(url)
        return page

    def signal(self, page, *args):
        call = "signInSignal(" + ",".join(json.dumps(value) for value in args) + ")"
        return page.evaluate("() => {" + signal_function() + "\nreturn " + call + "}")

    def test_adobe_identity_must_match_the_selected_login(self):
        page = self.open("https://account.adobe.com/security", """
            <header><button account-menu-trigger aria-label="Account menu for Case@Example.invalid">Profile</button></header>
            <button>Sign out</button>
        """)
        self.assertEqual(self.signal(page, "token", "case@example.invalid", SIGNALS), "authenticated")
        self.assertEqual(self.signal(page, "token", "other@example.invalid", SIGNALS), "unknown")
        self.assertEqual(self.signal(page, "token", None, SIGNALS), "authenticated")

        page = self.open("https://account.adobe.com/security", "<button>Sign out</button>")
        self.assertEqual(self.signal(page, "token", "case@example.invalid", SIGNALS), "unknown")

    def test_adobe_verification_code_is_reported_as_a_challenge(self):
        for field in (
            '<input autocomplete="one-time-code" inputmode="numeric">',
            '<label>Email verification code <input id="EmailVerificationCode" inputmode="numeric"></label>',
            '<input type="tel" name="security_code" aria-label="Security code">',
        ):
            with self.subTest(field=field):
                page = self.open("https://auth.services.adobe.com/en_US/deeplink.html", f"""
                    <h1>Check your email</h1>
                    {field}
                """)
                self.assertEqual(self.signal(page, "token", "case@example.invalid", SIGNALS), "challenge")

        page = self.open("https://auth.services.adobe.com/en_US/deeplink.html", """
            <input autocomplete="one-time-code" disabled>
        """)
        self.assertEqual(self.signal(page, "token", "case@example.invalid", SIGNALS), "unknown")

    def test_adobe_password_page_observes_a_trusted_continue_click(self):
        for url in ("https://account.adobe.com/", "https://auth.services.adobe.com/en_US/deeplink.html"):
            with self.subTest(url=url):
                page = self.open(url, """
                    <form method="get">
                      <input type="password" id="PasswordPage-PasswordField" autocomplete="current-password">
                      <button type="button" aria-label="Continue">Continue</button>
                    </form>
                """)
                page.evaluate("""() => {
                    window.sent=[];
                    window.chrome={runtime:{sendMessage: message => {
                        window.sent.push(message);
                        return Promise.resolve();
                    }}};
                }""")
                self.assertEqual(self.signal(page, "token", None, SIGNALS), "password")
                page.locator("button").click()
                self.assertEqual(page.evaluate("() => window.sent"), [{"submitted":"token"}])

    def test_ambiguous_adobe_continue_does_not_arm_submission(self):
        page = self.open("https://auth.services.adobe.com/en_US/deeplink.html", """
            <form method="get">
              <input type="password" id="PasswordPage-PasswordField" autocomplete="current-password">
              <button type="button" aria-label="Continue">Continue</button>
              <button type="button" aria-label="Continue">Continue</button>
            </form>
        """)
        page.evaluate("""() => {
            window.sent=[];
            window.chrome={runtime:{sendMessage: message => {
                window.sent.push(message);
                return Promise.resolve();
            }}};
        }""")
        self.assertEqual(self.signal(page, "token", None, SIGNALS), "password")
        page.locator("button").first.click()
        self.assertEqual(page.evaluate("() => window.sent"), [])


if __name__ == "__main__":
    unittest.main()
