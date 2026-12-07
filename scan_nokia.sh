#!/system/bin/sh
# Scan + enumerate NOKIA hotspots with BSSID (run as root on S9).
# LF line endings only - Android toybox sh chokes on CRLF.
echo '=== wifi on? ==='
svc wifi status
echo '=== scan now ==='
cmd wifi scan-now 2>/dev/null
sleep 4
echo '=== scan results (NOKIA + BSSID + auth) ==='
dumpsys wifi 2>/dev/null | grep -iE 'NOKIA' | head -20
echo '=== list-networks (saved) ==='
cmd wifi list-networks 2>/dev/null
echo '=== current ==='
cmd wifi status 2>/dev/null | grep -iE 'SSID|state' | head -4
