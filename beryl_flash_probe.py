"""Probe Beryl state after the mid-wget SSH drop; make the download drop-resistant.
[0] PC http :8000 alive? restart if dead
[1] Beryl reachable? (fresh short SSH, catch drop)
[2] /tmp/mt3000-op.bin: size + sha256 (is it complete? full 80026354 bytes + sha e234e37d...)
[3] is sysupgrade running / has anything flashed? (openwrt_release + pgrep)
[4] gl-mesh up / 195 block / crash count
Then: if file incomplete -> FIRE DETACHED wget (setsid, survives SSH) + report; do NOT auto-flash yet."""
import os, sys, time, socket, subprocess, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
BIN = "mt3000-op-4.11.2-op25_beta1-1207-1124-1795510802.bin"
FULL = 80026354
SHA  = "e234e37d6c27c16627cb5eecc2962f8bfc959fd24045487b28e7f26dd2510925"

def svr_alive():
    try:
        s = socket.create_connection(("127.0.0.1", 8000), 2); s.close(); return True
    except Exception: return False
if not svr_alive():
    subprocess.Popen([sys.executable, "-m", "http.server", "8000"], cwd=os.getcwd(),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
print("PC http :8000 alive:", svr_alive())

def q(c, t=40, retry=1):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close()
            return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNECT-FAIL: %s" % str(ex)[:60]
            time.sleep(4)

print("\n== [1] Beryl reachable ==")
print("ssh echo:", q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh) UPTIME=$(uptime | sed 's/.*, up //')"))
print("\n== [2] /tmp/mt3000-op.bin state ==")
sz = q("wc -c < /tmp/mt3000-op.bin 2>/dev/null")
print("size:", sz or "(none)", "| full=%d" % FULL)
if sz and sz.strip() != "" :
    bsha = q("sha256sum /tmp/mt3000-op.bin 2>/dev/null | awk '{print $1}'")
    print("sha256: %s" % bsha, "| MATCH" if bsha == SHA else "| INCOMPLETE/MISMATCH")
print("\n== [3] flashing? ==")
print("pgrep sysupgrade:", q("pgrep -af sysupgrade 2>/dev/null | head -3") or "(none - not flashing)")
print("flash.log:", q("tail -4 /tmp/flash.log 2>/dev/null") or "(no flash.log)")
print("openwrt_release:", q("cat /etc/openwrt_release 2>/dev/null | grep -a RELEASE | head -1"))
print("\n== [4] gl-mesh / block ==")
print("gl-mesh up:", q("ubus list 2>/dev/null|grep -ac gl-mesh"), "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"),
      "| 195block:", q("nft list tables inet gl_195block 2>/dev/null | head -1") or "absent")
print("DONE-PROBE (next: detached wget if incomplete; then verify+flash)")
