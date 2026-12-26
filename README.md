# Password Rotation Assistant

Work through saved logins in Chrome on Windows. Open a website to bring matching logins to the top of the queue.

**Developer preview.** Start with a disposable account. The Windows helper can edit a login. Real end-to-end rotation through the extension remains unverified on all three sites.

## Try it with your AI assistant

Copy this prompt into an assistant that can use your computer.

```text
Install Password Rotation Assistant from https://github.com/corrin/password-rotation-assistant using its official release. Verify the installation and help me connect 1Password. Let me choose a website and try changing its password. If anything doesn't work, investigate the problem and help me prepare a public GitHub issue. Show me exactly what will be shared before submitting anything. Keep my credentials and account information private.
```

[Windows releases](https://github.com/corrin/password-rotation-assistant/releases) · [Manual installation](ROTATION.md) · [Agent instructions](AGENTS.md)

You choose the Chrome profile, approve access in 1Password and decide when to start. Never give your assistant a password or a verification code.

## What can I try?

| Website | Preview assistance | Offline action replay | Verified live rotation |
|---|---|---|---|
| Reddit | Change dialog and 1Password update for an existing signed-in session | Passed | Pending |
| Adobe | Signed-in account check, two-step change and 1Password update (experimental) | Passed | Pending |
| GitHub | Password settings and guided form | Passed | Pending |
| Other websites | Opens the saved site for a manual change | Untested | Pending |

[Detailed coverage](ROTATION-SITES.md) · [Development plan](ROTATION-PLAN.md)

## Help your favourite site work

1. **Report** the first step that differed. Open **Report a problem** or **Request support for this site** in the panel. Review the draft locally. You can leave out the domain.
2. **Retest** a [fix awaiting confirmation](https://github.com/corrin/password-rotation-assistant/issues?q=is%3Aissue+is%3Aopen+label%3A%22testing+needed%22) and reply on the issue.
3. **Contribute** a [shared improvement](CONTRIBUTING.md) or pick a [good first issue](https://github.com/corrin/password-rotation-assistant/labels/good%20first%20issue).

[Search existing reports](https://github.com/corrin/password-rotation-assistant/issues) · [Create a compatibility report](https://github.com/corrin/password-rotation-assistant/issues/new?template=website.yml)

GitHub issues are public. Keep recordings, credentials, screenshots and logs private. No telemetry. This independent project is unaffiliated with 1Password.

## Licence

This project is licensed under the [GNU General Public License version 3 only](LICENSE) (`GPL-3.0-only`). Third-party dependencies retain their own licences. Donations are optional.

[Original cleanup utilities](CLEANUP.md)
