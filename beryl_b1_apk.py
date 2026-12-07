"""Stage B1: install the prebuilt prplmesh-stock apk onto Beryl's open 25.x line.
[1] PC: inspect the apk (gzip tar) - binaries + CONTROL/deps
[2] Beryl: curl-download the apk from PC 8.227:8000 -> /tmp; apk add (repo available for deps)
[3] start i1905d + prplmesh (init scripts from the apk, or /etc/init.d/prplmesh present?);
    prplmesh_cli status; i1905d log
[4] 195 state (AP_Bridge now => i1905d off; note reset step next)
Drop-tolerant (fresh SSH per call)."""
import os, sys, time, socket, subprocess, tarfile, io, gzip
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
APK = "prplmesh-stock-6.0.1-r3-aarch64_cortex-a53.apk"

def q(c, t=60, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

print("== [1] inspect apk locally ==")
p = os.path.join(os.getcwd(), APK)
if not os.path.exists(p):
    print("APK MISSING:", p); sys.exit(1)
print("size:", os.path.getsize(p))
tf = tarfile.open(p, "r:gz")
names = tf.getnames()
ctrl = [n for n in names if n.endswith("CONTROL") or "APK" in n]
meta = [n for n in names if "METAINFO" in n]
binaries = [n for n in names if "bin/" in n or "sbin/" in n or n.endswith(".so") or ".lua" in n]
print("entries: %d | METAINFO: %s" % (len(names), meta[:3]))
try:
    mi = tf.extractfile([n for n in names if n.endswith("METAINFO")][0]).read().decode(errors="replace")
    print("METAINFO deps/arch:", [l for l in mi.splitlines() if l.startswith(("depends:", "arch:"))][:6])
except Exception as e:
    print("METAINFO err:", str(e)[:50])
print("key binaries:", [n for n in binaries if any(k in n for k in ("i1905","beerock","fronthaul","prplmesh","amxrt"))][:12] or binaries[:12])
luafiles = [n for n in names if n.endswith(".lua")][:10]
print("lua files:", luafiles or "(none)")

# ensure PC http server on :8000
try:
    s = socket.create_connection(("127.0.0.1",8000),2); s.close()
except Exception:
    subprocess.Popen([sys.executable,"-m","http.server","8000"], cwd=os.getcwd(),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)

print("\n== [2] transfer + apk add ==")
def pcip():
    try:
        return subprocess.check_output(["powershell","-NoProfile","-Command",
            "Get-NetIPAddress -InterfaceAlias 'Ethernet 4' -AddressFamily IPv4 | "
            "Where-Object {$_.IPAddress -like '192.168.8.*'} | Select-Object -First 1 -ExpandProperty IPAddress"],
            text=True, timeout=15).strip()
    except Exception: return ""
P = pcip()
print("PC 8.x IP:", P or "(none - abort)")
if not P: sys.exit(1)
q("rm -f /tmp/prplmesh-stock.apk")
r = q("curl -s -o /tmp/prplmesh-stock.apk http://%s:8000/%s; echo rc=$?; wc -c < /tmp/prplmesh-stock.apk" % (P, APK), t=180)
print("download:", r[:160])
if "4534155" not in r:
    print("incomplete download - retry once"); time.sleep(5)
    r = q("curl -s -o /tmp/prplmesh-stock.apk http://%s:8000/%s; echo rc=$?; wc -c < /tmp/prplmesh-stock.apk" % (P, APK), t=180)
    print("retry:", r[:160])
print("apk add:", q("apk add --allow-untrusted /tmp/prplmesh-stock.apk 2>&1 | tail -20", t=180)[:1200])

print("\n== [3] bring up i1905d + prplmesh ==")
print("init scripts now:", q("ls /etc/init.d/ | grep -aiE 'prpl|mesh|i1905' | tr '\\n' ' ") or "(none - check apk postinst)")
print("prplmesh_cli:", q("command -v prplmesh_cli || find / -name prplmesh_cli 2>/dev/null | grep -v proc | head -1") or "absent")
print("i1905d:", q("command -v i1905d || find /usr -name 'i1905d' 2>/dev/null | head -1") or "absent")
# start whatever exists
print("start:", q("for s in prplmesh i1905d; do test -x /etc/init.d/$s && { /etc/init.d/$s start 2>&1 | head -3; }; done; "
        "(test -f /etc/amx/prplmesh/prplmesh.conf && echo conf-present || echo no-conf) ; ls /usr/sbin/ | grep -aiE 'i1905|beerock|prpl' | tr '\\n' ' '", t=120)[:500])
time.sleep(12)
print("procs:", q("ps 2>/dev/null | grep -aiE 'i1905|beerock|prplmesh' | grep -av grep | head -6") or "(no mesh procs)")
cli = q("command -v prplmesh_cli >/dev/null && prplmesh_cli -c status 2>&1 | head -12 || "
        "/usr/bin/prplmesh_cli -c status 2>&1 | head -12")
print("prplmesh_cli status:", cli[:400] or "(n/a)")
print("i1905d log:", q("tail -6 /tmp/i1905d*.log /var/log/i1905d*.log 2>/dev/null | cut -c1-130") or "(no log)")

print("\n== [4] 195 state (AP_Bridge = joiner off; next step: OOB reset for adopt test) ==")
print("195 ARP:", q("ip neigh | grep -ai 'e0:1f:2b' | head -3") or "(none)")
print("DONE-B1")
