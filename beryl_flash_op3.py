"""FLASH Beryl -> 4.11.2-op, robust WITHOUT setsid/nohup (both MISSING on busybox).
Use foreground curl (exists) + reconnect/retry loop for the download, then foreground sysupgrade.
PC source IP re-detected live each attempt (DHCP reassign-safe).
[1] test Beryl->PC:8000 TCP (curl tiny range)
[2] download full .bin via curl, retry on ssh-drop/incomplete, verify sha256
[3] foreground sysupgrade (config-preserving) - Beryl reboots; the exec will die, that's expected
[4] poll Beryl back <=30min, post-flash verify. Recovery floor: 4.11.3 MTK tar + reset-btn recovery + backup."""
import os, sys, time, socket, subprocess
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
BASE = os.getcwd()
BIN = "mt3000-op-4.11.2-op25_beta1-1207-1124-1795510802.bin"
FULL = 80026354
SHA  = "e234e37d6c27c16627cb5eecc2962f8bfc959fd24045487b28e7f26dd2510925"

def q(c, t=60, retry=1):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL"
            time.sleep(6)

def pc_ip():
    try:
        o = subprocess.check_output(["powershell","-NoProfile","-Command",
            "Get-NetIPAddress -InterfaceAlias 'Ethernet 4' -AddressFamily IPv4 | "
            "Where-Object {$_.IPAddress -like '192.168.8.*'} | Select-Object -First 1 -ExpandProperty IPAddress"],
            text=True, timeout=15).strip()
        return o
    except Exception:
        return None

# ensure PC http server
try:
    s = socket.create_connection(("127.0.0.1",8000),2); s.close()
except Exception:
    subprocess.Popen([sys.executable,"-m","http.server","8000"], cwd=BASE,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)

print("== [1] Beryl->PC:8000 TCP test ==")
P = pc_ip(); print("PC 8.x IP:", P or "(none)")
if not P: print("ABORT: no PC 8.x IP (Ethernet 4 not bridged to Beryl?)"); sys.exit(1)
t = q("timeout 12 curl -s -r 0-95 http://%s:8000/%s -o /dev/null -w '%%{http_code}' 2>&1" % (P, BIN), t=30)
print("http status:", t or "(no reply)")
if t.strip() not in ("200","206"):
    print("Beryl cannot reach PC server. ABORT (check 195 bridge / PC firewall to 8.227:8000)."); sys.exit(1)

print("\n== [2] download (curl, retry loop) ==")
q("rm -f /tmp/mt3000-op.bin /tmp/mt3000-op.bin.done")
got = False
for i in range(6):
    P = pc_ip() or P
    r = q("curl -s -o /tmp/mt3000-op.bin http://%s:8000/%s; echo curl_rc=$?; wc -c < /tmp/mt3000-op.bin 2>/dev/null" % (P, BIN), t=180)
    print(" attempt %d: %s" % (i+1, r.replace("\n"," | ")[:160]))
    sz = q("wc -c < /tmp/mt3000-op.bin 2>/dev/null").strip()
    if sz == str(FULL):
        bsha = q("sha256sum /tmp/mt3000-op.bin | awk '{print $1}'").strip()
        print("size OK; sha256=%s %s" % (bsha, "MATCH" if bsha==SHA else "MISMATCH"))
        if bsha == SHA: got=True; q("echo DONE >/tmp/mt3000-op.bin.done"); break
        else: print("SHA MISMATCH - abort"); sys.exit(1)
    time.sleep(5)
if not got:
    print("download incomplete after 6 tries - aborting (re-check PC server + bridge)"); sys.exit(2)

print("\n== [3] FIRE sysupgrade (foreground; Beryl will reboot, exec may die - expected) ==")
try:
    r = q("echo flashing $(date); sysupgrade /tmp/mt3000-op.bin 2>&1 | head -20", t=90)
    print("sysupgrade out:", r[:200] or "(channel died on reboot - normal)")
except Exception as e:
    print("sysupgrade call raised (expected on reboot):", str(e)[:80])
print("Beryl rebooting... monitoring up to 30 min")

print("\n== [4] wait for Beryl back ==")
back = False
for i in range(90):
    time.sleep(20)
    try:
        s = socket.create_connection(("192.168.8.1",22),6); s.close(); back=True
        print(" Beryl back at +%ds" % (20*(i+1))); break
    except Exception:
        if (i+1)%9==0: print("  ... +%ds down" % (20*(i+1)))
if not back:
    print(">>> 30min no Beryl. RECOVERY: hold Beryl reset 10s -> 192.168.1.1 (GL recovery); "
          "flash .bin there OR restore 4.11.3 MTK. Settings in backup tarball."); sys.exit(3)

print("\n== [5] post-flash verify ==")
print("openwrt_release:", q("grep -a RELEASE /etc/openwrt_release 2>/dev/null | head -1"))
print("gl-sdk5-mesh:", q("grep -aiE '^Package|^Version' /usr/lib/opkg/info/gl-sdk5-mesh.control 2>/dev/null | head -2"))
print("gl-mesh up:", q("ubus list 2>/dev/null|grep -ac gl-mesh"), "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("config survived? ts_guest_vid/fan/adguard:", q("uci -q get gl-mesh.@base[0].ts_guest_vid; ls /etc/config/glfan /etc/config/adguardhome 2>/dev/null | tr '\\n' ' '"))
print("WiFi SSIDs:", q("for r in ra0 rax0 rax3; do iw dev $r scan 2>/dev/null | grep -aiE 'SSID: ' | head -2; done | tr '\\n' ' ' | head -c 200"))
print("\nDONE-FLASH-OP")
