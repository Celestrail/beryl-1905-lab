$ErrorActionPreference = 'Continue'
Write-Host "=== Is pythonnet (win32com) available for reliable global LowLevelHooks? ==="
python -c "import clr; print('clr OK')" 2>&1
python -c "import pythonnet; print('pythonnet OK')" 2>&1
python -c "import win32com.client; print('win32com OK')" 2>&1
python -c "import comtypes; print('comtypes OK')" 2>&1
Write-Host "`n=== pip list (input/hook libs) ==="
python -m pip list 2>$null | Select-String -Pattern 'keyboard|pynput|mouse|win32|comtypes|clr|pythonnet|uinput'
Write-Host "`n=== pynput global mouse availability ==="
python -c "import pynput.mouse as m; print('Listener OK'); import pynput.keyboard as k; print('keyboard Listener OK')" 2>&1
Write-Host "`n=== Confirm relay OFF should NOT block; check current scrcpy flags in the launcher ==="
Select-String -Path '__NOVEL_DIR__\tools\start_scrcpy_dex_input.ps1' -Pattern 'keyboard=|mouse=' | ForEach-Object { Write-Host ("  " + $_.Line.Trim()) }

