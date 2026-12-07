"""FLASH Beryl -> 4.11.2-op (drop-resistant). Beryl now reachable over 195 AP_Bridge (PC 8.227).
[0] PC: start http.server :8000 serving the workspace (PC br-lan IP auto-detected, e.g. 8.227)
[1] Beryl: re-block 195 NOT done (195 is the bridge carrying Beryl access - keep it!);
    confirm stock gl-mesh calm + /tmp space
[2] Beryl DETACHED wget http://PCIP:8000/<bin> -> /tmp/mt3000-op.bin + sha256 + .done marker
    (setsid, survives SSH drops)
[3] poll (fresh SSH each time, tolerate drops) until .done + sha MATCH
[4] DETACHED sysupgrade /tmp/mt3000-op.bin (config-preserving) ; monitor Beryl back <=30min
Recovery floor: 4.11.3 MTK .tar on disk + GL reset-button recovery 192.168.1.1 + settings backup tarball."""
import os, sys, time, socket, subprocess, hashlib, glob
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

BASE = os.getcwd()
BIN = "mt3000-op-4.11.2-op25_beta1-1207-1124-1795510802.bin"
FULL = 80026354
SHA  = "e234e37d6c27c16627cb5eecc2962f8bfc959fd24045487b28e7f26dd2510925"

def q(c, t=40, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(5)

# [0] PC http server
try:
    s = socket.create_connection(("127.0.0.1",8000),2); s.close(); svr=None
except Exception:
    svr = subprocess.Popen([sys.executable,"-m","http.server","8000"], cwd=BASE,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
print("PC http :8000 ready")

# PC br-lan IP Beryl can reach (Ethernet 4 = 8.x)
PCIP = None
try:
    out = subprocess.check_output(["powershell","-NoProfile","-Command",
        "Get-NetIPAddress -InterfaceAlias 'Ethernet 4' -AddressFamily IPv4 | Where-Object {$_.IPAddress -like '192.168.8.*'} | Select-Object -First 1 -ExpandProperty IPAddress"],
        text=True, timeout=20).strip()
    PCIP = out
except Exception as e:
    print("pc ip detect err:", str(e)[:60])
print("PC br-lan IP (Beryl->PC source):", PCIP or "(failed)")
if not PCIP:
    print("ABORT: need PC 8.x IP Beryl can reach"); sys.exit(1)

print("\n== [1] Beryl pre-check ==")
print("Beryl ssh:", q("echo ok uptime=$(uptime | sed 's/.*, up //')"))
print("gl-mesh up (stock):", q("ubus list 2>/dev/null|grep -ac gl-mesh"), "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("free /tmp KB:", q("df -k /tmp | tail -1 | awk '{print $4}'"))
print("old /tmp image:", q("wc -c < /tmp/mt3000-op.bin 2>/dev/null") or "(none)")

print("\n== [2] DETACHED wget from %s:8000 ==" % PCIP)
print(q("rm -f /tmp/mt3000-op.bin /tmp/mt3000-op.bin.done /tmp/mt3000-op.bin.sha256"))
fire = q("nohup setsid sh -c 'wget -q -O /tmp/mt3000-op.bin http://%s:8000/%s && sha256sum /tmp/mt3000-op.bin > /tmp/mt3000-op.bin.sha256 && echo DONE > /tmp/mt3000-op.bin.done' >/dev/null 2>&1 </dev/null & sleep 12; pgrep -af wget | head -2; wc -c /tmp/mt3000-op.bin 2>/dev/null" % (PCIP, BIN), t=60)
print("wget fired:", fire)
import re as _re
_m = _re.search(r"\d+", fire or "")
if not _m or int(_m.group(0)) == 0 or "not found" in fire.lower():
    print(">>> wget did NOT start (setsid missing?) - retrying with plain nohup")
    q("nohup sh -c 'wget -O /tmp/mt3000-op.bin http://%s:8000/%s' >/dev/null 2>&1 </dev/null & echo started2" % (PCIP, BIN), t=30)
    time.sleep(15); print("retry size:", q("wc -c /tmp/mt3000-op.bin 2>/dev/null"))

print("\n== [3] poll download (drop-tolerant, up to 20 min) ==")
done = False
for i in range(40):
    time.sleep(30)
    sz = q("wc -c < /tmp/mt3000-op.bin 2>/dev/null").strip()
    dn = q("cat /tmp/mt3000-op.bin.done 2>/dev/null").strip()
    print(" +%2ds size=%s/%s done=%s" % (30*(i+1), sz or "0", FULL, dn or "-"))
    if dn == "DONE" and sz == str(FULL):
        bsha = q("awk '{print $1}' /tmp/mt3000-op.bin.sha256 2>/dev/null").strip()
        print("sha256:", bsha, "| MATCH" if bsha == SHA else "| MISMATCH!!")
        if bsha == SHA: done = True; break
        else: print("SHA MISMATCH - abort, not flashing"); q("rm -f /tmp/mt3000-op.bin*"); sys.exit(1)
    if "CONNFAIL" in (sz or ""):
        print("  (ssh drop, retrying)"); continue
if not done:
    print("download did not finish in 20 min - check PC server + 195 bridge; re-run after confirming. NOT flashing."); sys.exit(2)

print("\n== [4] FIRE sysupgrade (detached, config-preserving) ==")
print(q("setsid sh -c 'echo start $(date) >> /tmp/flash.log; sysupgrade /tmp/mt3000-op.bin >> /tmp/flash.log 2>&1; echo exit=$? >> /tmp/flash.log' >/dev/null 2>&1 & sleep 6; tail -3 /tmp/flash.log 2>/dev/null; pgrep -f sysupgrade | head -2"))
print("flashing; Beryl will reboot. Monitoring up to 30 min ...")

print("\n== [5] monitor Beryl back ==")
back = False
for i in range(90):
    time.sleep(20)
    try:
        s = socket.create_connection(("192.168.8.1",22),6); s.close(); back=True
        print(" Beryl SSH back at +%ds" % (20*(i+1))); break
    except Exception:
        if (i+1)%9==0: print("  ... +%ds down" % (20*(i+1)))
if not back:
    print(">>> 30 min no Beryl. RECOVERY: hold Beryl reset 10s -> 192.168.1.1 (GL recovery), flash .bin there OR restore 4.11.3 MTK. Settings in backup tarball."); sys.exit(3)

print("\n== [6] post-flash verify ==")
print("openwrt_release:", q("cat /etc/openwrt_release 2>/dev/null | grep -a RELEASE | head -1"))
print("gl-sdk5-mesh:", q("grep -aiE '^Package|^Version' /usr/lib/opkg/info/gl-sdk5-mesh.control 2>/dev/null | head -2"))
print("gl-mesh up:", q("ubus list 2>/dev/null|grep -ac gl-mesh"), "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("config survived? ts_VLan/fan/adguard:", q("uci -q get gl-mesh.@base[0].ts_guest_vid 2>/dev/null; ls /etc/config/glfan /etc/config/adguardhome 2>/dev/null | tr '\\n' ' '"))
print("WiFi SSIDs:", q("for r in ra0 rax0 rax3; do iw dev $r scan 2>/dev/null | grep -aiE 'SSID: ' | head -2; done | tr '\\n' ' ' | head -c 200"))
print("\nDONE-FLASH-OP  (if new gl-sdk5-mesh still has the broker bug / no preconfig, re-author the 2 overlay patches; then re-adopt 195: reset -> 0x0007 -> GL adopt)")
try:
    if svr: svr.terminate()
except Exception: pass
