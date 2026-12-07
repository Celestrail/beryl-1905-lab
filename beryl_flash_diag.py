"""Diagnose why Beryl's detached wget stayed size=0.
[1] which of setsid/nohup/wget/sh exist on Beryl (busybox)
[2] is there ANY wget proc now? (the fired chain)
[3] can Beryl reach PC 8.227:8000? (ping + nc/timeout curl of the http head)
[4] is the PC actually serving? (from PC: request the first 100 bytes of the .bin on 127.0.0.1:8000 AND on 8.227:8000)
[5] /tmp current image size + flash.log
No state change except reading."""
import os, sys, time, subprocess
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=30):
    for a in range(2):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(4)

print("== [1] tools on Beryl ==")
print(q("for t in setsid nohup wget sh curl; do printf '%s: ' $t; command -v $t 2>/dev/null || echo MISSING; done"))
print("busybox applets w wget/setsid:", q("busybox 2>/dev/null | grep -aoE 'wget|setsid|nohup' | sort -u | tr '\\n' ' '") or "(busybox help n/a)")

print("\n== [2] any wget proc now? ==")
print(q("pgrep -af wget 2>/dev/null") or "(none)")
print("/tmp image size:", q("wc -c < /tmp/mt3000-op.bin 2>/dev/null") or "(none)", "| done:", q("cat /tmp/mt3000-op.bin.done 2>/dev/null") or "-")

print("\n== [3] Beryl -> PC 8.227:8000 reachability ==")
print("ping:", q("ping -c2 -W2 192.168.8.227 2>&1 | tail -2") or "(no ping)")
print("http head via timeout+wget:", q("timeout 12 wget -q -O - http://192.168.8.227:8000/mt3000-op-4.11.2-op25_beta1-1207-1124-1795510802.bin 2>&1 | head -c 60 | od -An -tx1 | head -3")[:200])

print("\n== [4] PC-side: is the server actually serving the file? ==")
def http_get(ip, path, n=64):
    import urllib.request, urllib.error
    try:
        r = urllib.request.urlopen("http://%s:8000/%s" % (ip, path), timeout=8)
        d = r.read(n); return "OK %d bytes, sha-start ok" % len(d)
    except Exception as e:
        return "ERR %s" % str(e)[:70]
BIN = "mt3000-op-4.11.2-op25_beta1-1207-1124-1795510802.bin"
print("127.0.0.1:8000 ->", http_get("127.0.0.1", BIN))
print("8.227:8000    ->", http_get("192.168.8.227", BIN))

print("\n== [5] flash.log / gl-mesh ==")
print(q("tail -3 /tmp/flash.log 2>/dev/null") or "(no flash.log)")
print("gl-mesh up:", q("ubus list 2>/dev/null|grep -ac gl-mesh"), "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("DONE-DIAG")
