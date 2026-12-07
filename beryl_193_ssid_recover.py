"""Recover 193's LAN WiFi SSID+key + how 28.1 was reached, from the workspace.
No network: pure grep of my scripts/notes."""
import os, re, glob
root = os.getcwd()
needles = ("NOKIA-8261", "8261", "configuring_ssid", "ConfigWhwPswd", "wlan_ssid",
           "wl_ssid", "ssid=", "SSID=", "wpaKey", "wpa_key", "set_ssid", "preSharedKey",
           "wifiName", "lan_ssid", "lanKey", "28.1")
seen = set()
print("== SSID / key material in workspace scripts ==")
for f in glob.glob("*.py") + glob.glob("*.sh") + glob.glob("*.md") + glob.glob("*.txt"):
    if not os.path.isfile(f) or os.path.getsize(f) > 2_000_000:
        continue
    try:
        t = open(f, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    for m in re.finditer(r'.{0,40}(ssid=|SSID=|wpaKey=|ConfigWhwPswd&|configuring_ssid_network.{0,90}|wl_ssid=|set_ssid|NOKIA-8261|preSharedKey=)[^\n]{0,120}', t):
        frag = re.sub(r"\s+", " ", m.group(0)).strip()
        key = frag[:60]
        if key in seen:
            continue
        seen.add(key)
        print("  %s: ...%s..." % (f, frag[:170]))

print("\n== explicit 'SSID'/'key' constant assignments ==")
for f in glob.glob("*.py"):
    try:
        t = open(f, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    for m in re.finditer(r'(SSID|ssid|WPA_KEY|wpaKey|WIFI_KEY|wifiKey|LAN_KEY|lan_key|PRE_SHARED|preshared)["\']?\s*[:=]\s*["\x27]([^"\x27]{3,40})["\x27]', t):
        print("  %s: %s = %s" % (f, m.group(1), m.group(2)))

print("\n== how did I attach to 193's LAN before? (netsh wlan / wpa / 28.1 add) ==")
for f in glob.glob("*.py") + glob.glob("*.sh"):
    try:
        t = open(f, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    for m in re.finditer(r'.{0,30}(netsh\s+wlan|add network|connect\s+.*ssid|802\.11|netsh\s+wifi|iwconfig|wpa_supplicant|SSID.{0,20}NOKIA)[^\n]{0,90}', t, re.I):
        print("  %s: ...%s..." % (f, re.sub(r"\s+", " ", m.group(0)).strip()[:160]))
