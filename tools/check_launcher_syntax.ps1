$ErrorActionPreference = 'Stop'
$launcher = '__NOVEL_DIR__\tools\start_scrcpy_dex_input.ps1'
$tokens = $null; $errors = $null
[System.Management.Automation.Language.Parser]::ParseFile($launcher, [ref]$tokens, [ref]$errors) | Out-Null
if ($errors) {
    Write-Host "=== Launcher syntax: ERRORS ===" -ForegroundColor Red
    $errors | ForEach-Object { Write-Host ("  L$($_.Extent.StartLineNumber): " + $_.ToString()) }
    exit 1
}
Write-Host "Launcher syntax OK" -ForegroundColor Green

