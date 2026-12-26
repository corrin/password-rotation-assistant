# Password Rotation Assistant

## Install for a user

1. Use the official [releases](https://github.com/corrin/password-rotation-assistant/releases). Check that the source is corrin/password-rotation-assistant and verify the Windows ZIP against its published SHA-256 digest before extraction. Keep the installation in a permanent, user-owned folder. For an update, retain the same folder and extension ID. Close the panel and finish any pending change first.
2. Check Chrome, 1Password for Windows, its official browser extension and Python 3.12 with the Windows launcher. Install missing prerequisites from their official publishers with the user's agreement. Never ask for passwords, secret keys or MFA codes. The user unlocks 1Password and enables desktop SDK integration.
3. In the extracted folder run the following in PowerShell. Preparation creates a local virtual environment and installs the pinned helper dependencies. It does not register a host or open a vault.

```powershell
.\rotation-setup.ps1 -Prepare
```

4. Use the Chrome profile the user chooses. In chrome://extensions enable Developer mode and load the unpacked rotation folder. For updates reload the existing extension. Let the user perform browser steps unavailable to the agent. Read the extension ID from its card. Use the account name the person chooses in 1Password.

```powershell
$id = Read-Host 'Chrome extension ID'
$account = Read-Host '1Password account name'
.\rotation-setup.ps1 -ExtensionId $id -Account $account
.\rotation-setup.ps1 -Check -ExtensionId $id
```

5. Check returns JSON and exit code 0 on success. It checks local configuration only. If dependencies fail, rerun preparation. For a registration, launcher, origin or account error, rerun setup with the correct installation path, ID and account. Registration is per Windows user and replaces the existing helper binding. Never change another installation without the user's agreement.
6. Open the panel and let the person approve the 1Password request. Confirm that the queue finishes loading without copying inventory or recording screens. Leave the account choice and Change password click to the user. Never run a batch or read credentials yourself. Explain the actual assistance level in ROTATION.md before a change. Stop on uncertainty and keep the session open for recovery.
7. On a problem, show the local preview. The user chooses whether to expose the domain, open GitHub and submit. Never include logs, screenshots, recordings, credentials or account details. Report separately whether setup, the site change, saving and fresh sign-in succeeded. An observed sign-in alone cannot establish which credential worked.

## Remove

Close the panel. Run `.\rotation-setup.ps1 -Remove` from the registered installation and remove the extension in chrome://extensions. The uninstaller preserves logs, recordings and the installation folder.

## Development

Use the public main branch and read CONTRIBUTING.md. Keep site observations local. Test the shared operations before adding a site-specific rule. Never treat a sequence replay as live verification. Release only after the acceptance checks in ROTATION-PLAN.md.
