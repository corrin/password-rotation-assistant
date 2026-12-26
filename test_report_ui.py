"""Panel privacy tests with isolated Chrome API doubles. No site rotation evidence."""
from pathlib import Path
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright


class ReportUI(TestCase):
    def test_preview_before_egress(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(offline=True, service_workers="block")
            page.set_default_timeout(3500)
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            root = Path(__file__).parent / "rotation"

            def local(route):
                target = urlsplit(route.request.url)
                if target.hostname == "panel.invalid" and target.path[1:] in {
                    "panel.html", "panel.css", "panel.js", "model.js", "sites.json", "signals.json"
                }:
                    route.fulfill(path=root / target.path[1:])
                else:
                    errors.append("External request")
                    route.abort()

            page.route("**/*", local)
            page.add_init_script("""
                window.chrome ??= {};
                window.opened = [];
                window.activeUrl = "https://other.example.org/private?token=hidden";
                const idle = {addListener(){}};
                const port = {
                    onDisconnect: idle, onMessage: {addListener(fn){window.receive=fn}},
                    postMessage(){queueMicrotask(()=>{
                        receive({rows:[{vault:"hidden",id:"privateid",title:"Private name",
                            modified:"2025-01-01",sites:[{url:"https://example.com/account",domain:"example.com"}]}]});
                        receive({done:true,count:1,scope:"hidden"});
                    })}
                };
                window.chrome.runtime={id:"test",getManifest:()=>({version:"1.8.7"}),
                    onMessage:idle,connectNative:()=>port};
                window.chrome.tabs={query:async()=>[{url:activeUrl}],create:t=>opened.push(t.url),
                    onUpdated:idle,onActivated:{addListener(fn){window.refreshTab=fn}}};
                window.chrome.storage={local:{get:async()=>({})}};
            """)
            page.goto("https://panel.invalid/panel.html")
            page.get_by_text("Report a problem", exact=True).click()
            preview = page.locator("pre").inner_text()
            self.assertIn("Withheld", preview)
            page.get_by_label("Site", exact=True).select_option(label="other.example.org")
            self.assertEqual(page.evaluate("opened"), [])
            preview = page.locator("pre").inner_text()
            page.get_by_text("Open public draft on GitHub", exact=True).click()
            url, = page.evaluate("opened")
            params = parse_qs(urlsplit(url).query)
            self.assertEqual(preview, params["title"][0]+"\n\n"+params["body"][0])
            self.assertNotRegex(preview, "example.com|private|hidden|token|Private name")
            page.evaluate("activeUrl='https://example.com/'; refreshTab()")
            page.get_by_text("Request support for this site", exact=True).click()
            self.assertIn("Withheld", page.locator("pre").inner_text())
            self.assertEqual(errors, [])
            browser.close()
