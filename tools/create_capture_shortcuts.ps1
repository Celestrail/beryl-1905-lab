$ErrorActionPreference = 'Stop'
$codex = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Codex Tools"
$py    = '__NOVEL_DIR__\tools\dex_capture.py'
$sh    = New-Object -ComObject WScript.Shell

function New-CaptureShortcut([string]$Name, [string]$Args) {
    $path = Join-Path $codex "$Name.lnk"
    $sc = $sh.CreateShortcut($path)
    $sc.TargetPath         = 'python.exe'
    $sc.Arguments          = "`"$py`"" + $Args
    $sc.WorkingDirectory   = '__NOVEL_DIR__\tools'
    $sc.Description        = $Name
    $sc.Save()
    Write-Host "Created: $path"
}

# Two shortcuts:
#  - "DeX Capture"       : start the interposer (default mode)
#  - "DeX Capture Stop"  : kill any running interposer by window title match
New-CaptureShortcut 'DeX Capture'      ' '
New-CaptureShortcut 'DeX Capture Stop' ' -stop'

# Patch the python so -stop flag kills it (read / exit-early)
$src = Get-Content $py -Raw
if ($src -notmatch '-stop') {
    $insert = @'
# Support `-stop` flag: kill any running dex_capture.py and exit.
if '-stop' in sys.argv:
    import psutil
    for p in psutil.process_iter(['name','cmdline']):
        try:
            cl = ' '.join(p.info['cmdline'] or [])
            if 'dex_capture.py' in cl and p.pid != os.getpid():
                p.terminate()
                print(f'Stopped interposer PID {p.pid}')
        except Exception:
            pass
    import time; time.sleep(0.3)
    sys.exit(0)
'@
    # Ensure `import os` is present
    if ($src -notmatch 'import os') {
        $src = $src -replace "import subprocess", "import subprocess`nimport os"
    }
    # Insert the -stop block right before `if __name__ == '__main__':`
    $src = $src -replace "if __name__ == '__main__':", ("`n$insert`nif __name__ == '__main__':")
    Set-Content -LiteralPath $py -Value $src
    Write-Host "Patched dex_capture.py with -stop support."
}

# Install psutil (needed by -stop)
python -m pip install --quiet psutil 2>&1 | Out-Null
Write-Host "psutil installed."

Write-Host "`n=== Codex Tools now ===" -ForegroundColor Cyan
Get-ChildItem $codex -Filter '*.lnk' | Select-Object Name | Format-Table -AutoSize

