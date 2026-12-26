"""Offline panel check that a verification-code step pauses sign-in verification."""
from pathlib import Path
from unittest import TestCase
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


class VerificationPause(TestCase):
    def test_verification_code_pauses_timer_and_resumes_to_observed(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(offline=True, service_workers="block")
            page.set_default_timeout(5000)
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
                window.chrome = {};
                const idle = {addListener(){}};
                window.store = {"hidden:v:i": {status:"Awaiting verification", observed:true,
                    selectedOrigin:"https://account.adobe.com", selectedUrl:null, reason:"", started:true}};
                window.tabUrl = "https://account.adobe.com/";
                let onMessage;
                const port = {
                    onDisconnect: idle,
                    onMessage: {addListener(fn){ window.receive = fn; }},
                    postMessage(message) {
                        if (message.action !== "list") return;
                        queueMicrotask(() => receive({
                            rows:[{vault:"v", id:"i", title:"Adobe", modified:"2025-01-01",
                                sites:[{url:"https://account.adobe.com/", domain:"adobe.com"}]}]
                        }));
                        queueMicrotask(() => receive({done:true, count:1, scope:"hidden"}));
                    }
                };
                window.results = ["password", "challenge"];
                window.chrome.runtime = {id:"test", getManifest:()=>({version:"1.8.11"}),
                    onMessage:{addListener(fn){ onMessage = fn; }}, connectNative:()=>port};
                window.chrome.tabs = {
                    query:async()=>[{id:5, url:tabUrl, active:true}],
                    create:async options=>{ tabUrl = options.url; return {id:5}; },
                    get:async()=>({id:5, active:true, status:"complete", url:tabUrl}),
                    onActivated:idle, onUpdated:idle
                };
                window.chrome.storage = {local:{
                    get:async()=>JSON.parse(JSON.stringify(store)),
                    set:async change=>{ Object.assign(store, change); },
                    remove:async keys=>{ for (const key of keys) delete store[key]; }
                }};
                window.chrome.permissions = {request:async()=>true};
                window.chrome.scripting = {executeScript:async ({args})=>{
                    const result = results.length > 1 ? results.shift() : results[0];
                    if (result === "password")
                        onMessage({submitted:args[0]}, {tab:{id:5}, frameId:0, url:"https://account.adobe.com/"});
                    return [{result}];
                }};
            """)
            page.goto("https://panel.invalid/panel.html")
            page.get_by_role("button", name="Test sign-in ↗").wait_for()
            page.clock.install()
            page.get_by_role("button", name="Test sign-in ↗").click()
            page.clock.run_for(1000)
            page.get_by_text("Complete the verification step in the site tab.").first.wait_for()
            page.clock.run_for(200000)
            self.assertIn("Complete the verification step", page.locator("#notice").inner_text())
            page.evaluate("results=['authenticated']")
            page.clock.run_for(1000)
            self.assertEqual(page.evaluate("store['hidden:v:i'].status"), "Sign-in observed")
            self.assertEqual(errors, [])
            browser.close()
