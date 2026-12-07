"""Is 193 (cabled to Beryl eth1) back? Check eth1 link, i1905d 193-family, leases, + full 443 sweep
that labels each hit by Beryl's ARP MAC so we don't mistake the PC beacon (MAC_22) for 193."""
import os, sys, time, json, socket, hashlib, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
# eth1 (193's cable port) link + i1905d last lines + leases
rc, out, _ = b.run(
    "echo '== eth1 link =='; cat /sys/class/net/eth1/carrier 2>/dev/null; "
    "cat /sys/class/net/eth1/operstate 2>/dev/null; "
    "echo '== i1905d 193-family (e6:1f:2b cable MAC + ac:8f:a9 fa:82) last 12 =='; "
    "grep -aE 'src: (ac:8f:a9:fa:82|e6:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | tail -12; "
    "echo '== i1905d WSC/adopt/confirm last 6 =='; "
    "grep -aiE 'AP_AUTOCONFIG|WSC|adopt|confirm|onboard' /var/log/i1905d.log 2>/dev/null | tail -6; "
    "echo '== leases =='; awk '{print $2,$3,$1}' /etc/dnsmasq.leases 2>/dev/null | grep -E '^192\\.168\\.(8|18)\\.' | tail -15",
    timeout=30)
print(out)
# build ARP map ip->mac from Beryl
rc2, arp, _ = b.run("ip -o neigh 2>/dev/null | grep -E '192\\.168\\.(8|18)\\.'", timeout=20)
arpm = {}
for ln in arp.splitlines():
    parts = ln.split()
    if len(parts) >= 4:
        arpm[parts[0]] = parts[3]

# PC MAC to exclude
PCM = "MAC_22"
def probe(ip, port):
    try:
        s = socket.socket(); s.settimeout(1.5); s.connect((ip, port)); s.close(); return True
    except Exception:
        return False
import concurrent.futures as cf
ips = ["192.168.8.%d" % i for i in range(150, 255)] + ["192.168.18.%d" % i for i in range(1, 255)]
res = dict(cf.ThreadPoolExecutor(40).map(lambda t: (t, probe(t, 443)), ips))
open443 = [ip for ip, ok in res.items() if ok]
print("443-open hosts + Beryl-ARP MAC (PC beacon = %s excluded):" % PCM)
for ip in open443:
    m = arpm.get(ip, "?")
    tag = "  <-- PC BEACON (skip)" if m.lower() == PCM.lower() else ""
    print("  %s  mac=%s%s" % (ip, m, tag))

# Beryl topology for ANY 193-family + 195 MAC
try:
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt("__GLPW__", ch["salt"])
    sid = G.rpc("login", {"username": "root", "hash": hashlib.sha256(
        ("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    def q(m, p=None):
        r = G.rpc("call", [sid, m, p or {}]); return r.get("result", r.get("error"))
    topo = q("mesh", "get_topology"); cl = topo.get("clients", []) if isinstance(topo, dict) else []
    fam = ("ac:8f:a9:fa:82", "e6:1f:2b:d1")
    e = [c for c in cl if any((c.get("mac") or "").lower().startswith(p) for p in fam)]
    print("\nBeryl topology 193/195-family:", json.dumps(e) or "NONE")
except Exception as ex:
    print("rpc err:", str(ex)[:90])
b.close()
print("\nDONE")


