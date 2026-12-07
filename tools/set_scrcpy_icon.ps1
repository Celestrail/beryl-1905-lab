param(
    [string]$LnkPath = 'C:\Users\__USER__\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Agnes Coded Tools\DeX Scrcpy (Dex).lnk',
    [string]$ExePath = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v5.0.1\scrcpy.exe'
)

# Extract icon from exe and save as .ico
Add-Type -AssemblyName System.Drawing
$icon = [System.Drawing.Icon]::ExtractAssociatedIcon($ExePath)
if (-not $icon) {
    Write-Host 'No icon found in scrcpy.exe'
    exit 1
}

# Save icon to persistent location in tools folder
$iconPath = Join-Path (Split-Path $MyInvocation.MyCommand.Path) 'scrcpy.ico'
$bmp = $icon.ToBitmap()
$bmp.Save($iconPath, [System.Drawing.Imaging.ImageFormat]::Icon)
$icon.Dispose()
$bmp.Dispose()

Write-Host "Saved icon to: $iconPath"

# Update shortcut with the icon
$sh = New-Object -ComObject WScript.Shell
$lnk = $sh.CreateShortcut($LnkPath)
$lnk.IconLocation = "$iconPath,0"
$lnk.Save()

Write-Host "Updated shortcut icon: $LnkPath"

