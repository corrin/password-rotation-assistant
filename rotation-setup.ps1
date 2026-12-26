param([string]$ExtensionId, [string]$Account, [switch]$Remove, [switch]$Check, [switch]$Prepare)
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:LOCALAPPDATA 'PasswordRotationAssistant'
$key = 'HKCU:\Software\Google\Chrome\NativeMessagingHosts\com.passwordrotationassistant.rotation'
$manifest = Join-Path $dir 'host.json'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$accountFile = Join-Path $dir 'account.txt'
function Test-RotationSetup {
    $config = $null
    try { $config = Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json } catch {}
    $registered = (Test-Path -LiteralPath $key) -and ((Get-Item -LiteralPath $key).GetValue('') -eq $manifest)
    $dependencies = $false
    if (Test-Path -LiteralPath $python) {
        Push-Location -LiteralPath $PSScriptRoot
        try { & $python -E -s -c "import rotation_host,importlib.metadata as m; assert m.version('onepassword-sdk')=='0.5.0' and m.version('publicsuffix2')=='2.20191221'" 2>$null
            $dependencies = $LASTEXITCODE -eq 0
        } catch { $dependencies = $false } finally { Pop-Location }
    }
    $checks = [ordered]@{
        dependencies = $dependencies
        extension = (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'rotation\manifest.json'))
        registered = $registered
        launcher = ($config.path -eq (Join-Path $PSScriptRoot 'rotation-host.cmd')) -and (Test-Path -LiteralPath $config.path)
        origin = $null -ne $config.allowed_origins -and @($config.allowed_origins).Count -eq 1 -and $config.allowed_origins[0] -cmatch '^chrome-extension://[a-p]{32}/$' -and (!$ExtensionId -or $config.allowed_origins[0] -ceq "chrome-extension://$ExtensionId/")
        accountConfigured = (Test-Path -LiteralPath $accountFile) -and (Get-Item -LiteralPath $accountFile).Length -gt 0
    }
    $ok = $checks.Values -notcontains $false
    [ordered]@{ok=$ok; checks=$checks} | ConvertTo-Json -Compress
    if (!$ok) { exit 1 }
}
if ($Check) { Test-RotationSetup; exit 0 }
if ($Remove) {
    if (Test-Path -LiteralPath $manifest) {
        $registeredHost = Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json
        if ($registeredHost.path -ne (Join-Path $PSScriptRoot 'rotation-host.cmd')) {
            throw 'Run removal from the registered installation.'
        }
    }
    if (Test-Path -LiteralPath $key) { Remove-Item -LiteralPath $key }
    foreach ($name in 'host.json','account.txt') {
        $file = Join-Path $dir $name
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
    return
}
if (!$Prepare -and ($ExtensionId -cnotmatch '^[a-p]{32}$' -or [string]::IsNullOrWhiteSpace($Account))) { throw 'Supply -ExtensionId and -Account' }
if (!(Test-Path -LiteralPath $python)) {
    py -3.12 -m venv (Join-Path $PSScriptRoot '.venv')
    if ($LASTEXITCODE) { throw 'Install Python 3.12 with the Windows launcher.' }
}
& $python -m pip install onepassword-sdk==0.5.0 publicsuffix2==2.20191221
if ($LASTEXITCODE) { throw 'Dependency installation failed' }
if ($Prepare) { exit 0 }
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$utf8 = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText((Join-Path $dir 'account.txt'), $Account.Trim(), $utf8)
$json = @{
    name='com.passwordrotationassistant.rotation'
    description='Password Rotation Assistant'
    path=(Join-Path $PSScriptRoot 'rotation-host.cmd')
    type='stdio'
    allowed_origins=@("chrome-extension://$ExtensionId/")
} | ConvertTo-Json
[System.IO.File]::WriteAllText($manifest, $json, $utf8)
New-Item -Path $key -Force | Out-Null
Set-Item -LiteralPath $key -Value $manifest
Test-RotationSetup
