"""LIGHT cleanup + health (no large transfers): remove harvest leftovers, check RAM/tmp/internet/WAN."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=45, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(6)

print("== before ==")
print("uptime:", q("uptime | cut -d' ' -f3- | head -c 40"))
print("mem:", q("free | head -2 | cut -c1-70"))
print("mtk mounts:", q("mount | grep -ac mtk") or "0")

print("\n== cleanup (removes 83MB tar + fs + transplant from /tmp) ==")
print(q("umount /mnt/mtk 2>/dev/null; rm -f /dev/loop0; rm -rf /tmp/mtkfs /tmp/mtk4113.tar /tmp/transplant /tmp/_harvest.sh; "
        "echo CLEAN; df -h /tmp | tail -1", t=60)[:250])

print("\n== health after ==")
print("tmp now:", q("df -h /tmp | tail -1"))
print("mem now:", q("free | head -2 | cut -c1-70"))
print("wan/sta uplink:", q("ubus call network status 2>/dev/null | grep -aE '\"uptime\"|up' | head -3") or "(ubus busy)")
print("internet via Beryl uplink:", q("timeout 10 nslookup google.com 127.0.0.1 2>&1 | tail -2")[:120])
print("apk alive:", q("command -v apk") or "missing")
print("\nDONE-CLEAN")
