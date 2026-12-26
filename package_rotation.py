"""Build the Windows preview from a fixed list of public files."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json

ROOT = Path(__file__).resolve().parent
FILES = ("LICENSE", "AGENTS.md", "CONTRIBUTING.md", "ROTATION.md", "ROTATION-BRIEF.md", "ROTATION-PLAN.md", "ROTATION-SITES.md",
         "rotation-setup.ps1", "rotation-host.cmd", "rotation_host.py",
         "rotation/manifest.json", "rotation/model.js", "rotation/panel.css",
         "rotation/panel.html", "rotation/panel.js", "rotation/sites.json", "rotation/signals.json", "rotation/worker.js")

if __name__ == "__main__":
    version = json.loads((ROOT / "rotation/manifest.json").read_text(encoding="utf8"))["version"]
    path = ROOT / f"PasswordRotationAssistant-{version}-windows.zip"
    prompt = (ROOT / "README.md").read_text(encoding="utf8").split("```text\n",1)[1].split("\n```",1)[0]
    notes = ROOT / f"PasswordRotationAssistant-{version}-release.md"
    notes.write_text(f"""Developer preview for Windows and Chrome. Start with a disposable login.
Live end-to-end rotation remains unverified. [Coverage](https://github.com/corrin/password-rotation-assistant/blob/v{version}/ROTATION-SITES.md)

## Try it with your AI assistant

```text
{prompt}
```

Keep credentials and recordings private. [Installation guide](https://github.com/corrin/password-rotation-assistant/blob/v{version}/AGENTS.md)
""", encoding="utf8")
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT / name, name)
    with ZipFile(path) as archive:
        assert archive.namelist() == list(FILES) and archive.testzip() is None
        print(path, *archive.namelist(), sep="\n")
