"""Run a single Chrome export as an isolated, stateful control simulation."""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from offline_controls import Model, OfflineBrowser, Unrecorded, disposable, exercise
from rotation_patterns import chrome_actions
from rotation_recording import compile_chrome, sequence


def control(step):
    selectors = [s[0] for s in step.get("selectors", []) if s]
    ident = next((s[1:] for s in selectors if re.fullmatch(r"#[A-Za-z][\w-]{0,80}", s)), "")
    label = next((s[5:] for s in selectors if s.startswith(("aria/", "text/"))), "")
    return ident, label


def destinations(step):
    return [urlsplit(e["url"]).hostname for e in step.get("assertedEvents", [])
            if e.get("type") == "navigation" and e.get("url")]


def project(path):
    steps = json.loads(path.read_text(encoding="utf-8-sig"))["steps"]
    data = compile_chrome(steps)
    trace = sequence(data)
    entry = next(s for s in steps if s["type"] == "navigate" and urlsplit(s["url"]).hostname)
    pages, state = {}, "login"
    visits = destinations(entry)
    for index, _, _, edits in chrome_actions(steps, entry["url"]):
        button = steps[index-1]
        # Only control descriptions cross the boundary. No source values, URLs or offsets.
        pages[state] = visits, [control(edit) for edit in edits], control(button)
        visits = destinations(button)
        state = f"s{index}"
    pages[state] = visits, [], ("", "")
    return trace, pages


class Sandbox(OfflineBrowser):
    click_events = True

    def __init__(self, browser, path):
        trace, self.pages = project(path)
        super().__init__(browser, Model(trace, "case@example.invalid", disposable()))
        self.navigations = []
        self.extension_steps = []
        self.session_events = []
        self.expected_url = None
        script = Path(__file__).with_name("rotation").joinpath("model.js").read_text(encoding="utf8")
        function = script[script.index("export async function adobeStep"):].removeprefix("export ")
        self.adobe = "([phase,value])=>(" + function + ")(phase,value)"

    def route(self, route):
        req = route.request
        if self.expected_url and req.url == self.expected_url and req.is_navigation_request():
            self.expected_url = None
            route.fulfill(content_type="text/html", body="<body></body>",
                          headers={"Content-Security-Policy": "default-src 'none'; form-action 'none'"})
        else:
            self.requests.append(req.resource_type)
            route.abort()

    def show(self, state):
        visits, inputs, (_, label) = self.pages[state]
        for host in visits:
            if not host or not re.fullmatch(r"[a-z0-9.-]+", host):
                raise Unrecorded("invalid navigation")
            # Distinguish document changes even when the recorded origin stays the same.
            self.expected_url = f"https://{host}/__offline__/{len(self.navigations)}"
            self.page.goto(self.expected_url)
            if self.expected_url or self.requests:
                raise RuntimeError("Navigation escaped the sandbox")
            self.navigations.append((state, host))
        super().show(state)
        self.page.evaluate("""([inputs,label])=>{
            const nodes = document.querySelectorAll('input');
            inputs.forEach(([id,name],i)=>{
                nodes[i].id=id;
                nodes[i].setAttribute("aria-label",name);
            });
            window.clicked=[];
            for(const b of document.querySelectorAll('button')) {
                b.textContent=label;
                b.addEventListener('click',()=>window.clicked.push(b.dataset.testid));
            }
        }""", [inputs,label])

    def act(self, action, fields):
        super().act(action, fields)
        if action in {"login-submit", "nav-sign-out", "nav-confirm", "change-password-submit"}:
            self.session_events.append((self.model.visited[-1][-1], action))

    def interact(self, action, fields):
        if action in {"verify-submit", "change-password-submit"} and self.adobe_flow:
            if urlsplit(self.page.url).hostname != "auth.services.adobe.com":
                raise Unrecorded("missing Adobe form navigation")
            phase, field = (("current", "current-password") if action == "verify-submit"
                            else ("new", "new-password"))
            if self.page.evaluate(self.adobe, [phase, None]) != phase:
                raise Unrecorded("extension did not recognise the recorded form")
            if self.page.evaluate(self.adobe, [phase, fields[field]]) != "submitted":
                raise Unrecorded("extension did not submit the recorded form")
            self.extension_steps.append(phase)
        else:
            super().interact(action, fields)
        if self.page.evaluate("window.clicked") != [action]:
            raise Unrecorded("expected exactly one click")

    @property
    def adobe_flow(self):
        return ("login", "account.adobe.com") in self.navigations

    def play(self):
        try:
            exercise(self, self.model.account, self.model.password, disposable(), None, sequence_only=True)
            if len(self.model.visited) != len(self.model.recording.steps):
                raise Unrecorded("incomplete sequence")
            if self.requests:
                raise RuntimeError("Unexpected request")
        finally:
            self.close()
