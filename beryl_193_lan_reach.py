"""Find how 193's LAN (28.1) was reached: grep my 193 scripts + Beryl wireless config
for 193's LAN SSID/PSK so the PC can join it directly (no route through 8.200)."""
import re, glob, os, sys
sys.path.insert(0, os.getcwd())

print("== 193 archive: LAN access creds / 28.1 references ==")
pats = ("ALCLB2B28282", "192.168.28.1", "28.1", "8.200", "ac:8f:a9")
for f in glob.glob("beryl_193*.py") + glob.glob("*193*.py") + glob.glob("nokia_193*.py") + glob.glob("pc_*.py"):
    if not os.path.isfile(f):
        continue
    try:
        t = open(f, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    hits = [p for p in pats if p in t]
    if not hits:
        continue
    print("\n### %s -> %s" % (f, ", ".join(hits)))
    for m in re.finditer(r'(ssid|SSID|psk|PSK|wifi_key|wifi_key_2g|wifi_key_5g|wifi_key_wpa|lan_pass|LAN_PASS)', t):
        seg = t[max(0, m.start()-60):m.start()+120].replace("\n", " ").replace("\r", "")
        print("   ...%s..." % seg[:200])
        if sum(1 for _ in re.finditer(r'(ssid|psk)', t)) > 8:
            break

from beryl_ssh import BerylSSH
print("\n== Beryl side: 193's LAN radio + how 28.1 LAN actually works ==")
b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]
# What radio is 193's LAN? 193's LAN = its own WiFi (not Beryl's). Its WAN = cable to Beryl.
# So 193's 28.1 LAN is served by 193's OWN WiFi radio. To reach it, PC must join 193's WiFi.
print("-- 193 (8.200) wireless interfaces on Beryl (its backhaul radio) --")
print(bsh("ip -br link | grep -a 'ac:8f:a9' | head; echo --; iw dev 2>/dev/null | grep -aB1 'ac:8f:a9' | head"))
print("-- does 193's 28.1 LAN even need to be reached? check 193's wan/lan config via Beryl --")
print(bsh("timeout 12 curl -sk 'https://192.168.8.200/login_app.cgi?chk' 2>/dev/null | head -c 200; echo '(8.200 web)"))
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -ai 'ac:8f:a9' | head"))
print("-- 193's SSID: scan Beryl radios for 193's LAN bss (Nokia default) --")
print(bsh("iw dev rax3 scan 2>/dev/null | grep -aiE 'SSID|BSS' | head -20"))
b.close()
print("\nDONE")
