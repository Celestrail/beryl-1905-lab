$ErrorActionPreference = 'Stop'
$code = @'
using System;
using System.Runtime.InteropServices;
public class Win32 {
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    public static extern IntPtr FindWindowW(string lpClassName, string lpWindowName);
    [DllImport("user32.dll")]
    public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")]
    public static extern uint GetWindowLong(IntPtr hWnd, int nIndex);
}
'@
Add-Type -TypeDefinition $code

$hwnd = [Win32]::FindWindowW([string]::Empty, "DeX-UHID-Relay")
if ($hwnd -ne [IntPtr]::Zero) {
    $vis = [Win32]::IsWindowVisible($hwnd)
    Write-Host "OFFSCREEN SCRCPY WINDOW FOUND  hwnd=$hwnd  visible=$vis"
    Write-Host "The F1 watchdog will FindWindowW for this title and steer focus to it while RELAY is ON."
} else {
    Write-Host "Window 'DeX-UHID-Relay' NOT found. scrcpy may not have created it yet (still starting)."
}
