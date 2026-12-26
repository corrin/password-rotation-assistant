"""Inert projection of recorded controls. No website response is simulated."""
import json
import os
from pathlib import Path
from unittest import TestCase
from playwright.sync_api import sync_playwright


class AdobeControls(TestCase):
    def test_recorded_controls(self):
        path = Path(os.environ.get("LOCALAPPDATA", ".")) / "RotationAssistant/captures/adobe.com/001/flow.json"
        if not path.exists():
            self.skipTest("Private recording unavailable")
        steps = json.loads(path.read_text(encoding="utf-8-sig"))["steps"]
        script = (Path(__file__).parent/"rotation/model.js").read_text(encoding="utf8")
        fn = script[script.index("export async function adobeStep"):].replace("export async", "async", 1)
        call = "([phase,value])=>("+fn+")(phase,value)"
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(offline=True, service_workers="block")
            page.route("**/*", lambda route: route.fulfill(content_type="text/html", body="<body></body>"))
            page.goto("https://auth.services.adobe.com/")
            for phase, fields, submit in [("current", [11], 12), ("new", [13,14], 15)]:
                ids = [next(x[0][1:] for x in steps[i-1]["selectors"] if x[0].startswith("#")) for i in fields]
                label = next(x[0][5:] for x in steps[submit-1]["selectors"] if x[0].startswith("aria/"))
                page.evaluate("""([ids,label])=>{
                    document.body.replaceChildren();
                    window.clicks = 0;
                    for (const id of ids) document.body.append(Object.assign(document.createElement("input"),{id,type:"password"}));
                    document.body.append(Object.assign(document.createElement("button"),{textContent:label,onclick:()=>clicks++}));
                }""", [ids,label])
                other = "current" if phase=="new" else "new"
                self.assertEqual(page.evaluate(call,[other,"marker"]), "waiting")
                self.assertEqual(page.evaluate(call,[phase,None]),phase)
                self.assertEqual(page.evaluate("clicks"),0)
                self.assertEqual(page.evaluate(call,[phase,"marker"]),"submitted")
                self.assertEqual(page.evaluate("clicks"),1)
                self.assertTrue(page.evaluate("[...document.querySelectorAll('input')].every(e=>e.value==='marker')"))
                page.evaluate("document.querySelector('input').setAttribute('aria-invalid','true')")
                self.assertEqual(page.evaluate(call,[phase,"marker"]),"error")
                self.assertEqual(page.evaluate("clicks"),1)
            page.goto("https://auth.services.adobe.com.invalid/")
            self.assertEqual(page.evaluate(call,["current","marker"]), "away")
            browser.close()
