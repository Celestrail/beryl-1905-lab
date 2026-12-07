$ErrorActionPreference = 'Stop'

function Test-ScriptSyntax([string]$path) {
    $tokens = $null; $errors = $null
    [System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors) | Out-Null
    if ($errors.Count -eq 0) {
        Write-Host "OK  $path" -ForegroundColor Green
    } else {
        Write-Host "ERR $path" -ForegroundColor Red
        $errors | ForEach-Object { Write-Host "   Line $($_.Extent.StartLineNumber): $($_.Message)" }
    }
}

Write-Host "=== Syntax check ===" -ForegroundColor Cyan
Test-ScriptSyntax '__NOVEL_DIR__\tools\start_scrcpy_dex_input.ps1'
Test-ScriptSyntax '__NOVEL_DIR__\manage_samsung_samba_drive.ps1'

Write-Host "`n=== Verify -Stop path in scrcpy launcher (should print 'No DeX input relay running') ===" -ForegroundColor Cyan
& '__NOVEL_DIR__\tools\start_scrcpy_dex_input.ps1' -Stop
exit 0

