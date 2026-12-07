"""Final-mile recon: locate 195's live admin IP + does the known password still work?
[1] full patient sweep 192.168.8.2-254 + 192.168.18.1-5 :443 -> for each live, attempt login,
    record serial (gwsnum) + whether a real session was established
[2] Beryl current state: gl-mesh up/crash, preconfig loaded, onbd_scan_status, 195 i1905 RX, 195 ARP
[3] verdict: 195 reachable-as-admin? password ok? emitting i1905? -> tells us the exact last step
Read-only on Beryl; 195 login attempts are harmless (their own OOB). 195 still blocked from Beryl L2."""
import os, sys, time, socket, threading, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
TARGET_SRN = "ALCLB2A55934"

print("== [1] sweep 195 admin web (8.x + 18.x :443) ==")
cands = ["192.168.8.%d" % i for i in range(2, 255)] + ["192.168.18.%d" % i for i in range(1, 6)]
open_ = {}
def probe(ip):
    try:
        s = socket.socket(); s.settimeout(0.5); s.connect((ip, 443)); s.close()
        open_[ip] = True
    except Exception:
        pass
threads = [threading.Thread(target=probe, args=(ip,)) for ip in cands]
t0 = time.time()
for t in threads: t.start()
for t in threads: t.join(20)
print("live :443 IPs (excl known-ours):", sorted(k for k in open_ if k != "192.168.8.1")[:20], "(sweep %.0fs)" % (time.time()-t0))

# try login on each live IP, record serial
admin195 = None
for ip in sorted(k for k in open_ if k != "192.168.8.1"):
    try:
        w = Beacon2(ip, "admin", PW)
        d = w.login()
        if isinstance(d, dict) and "sid" in d:
            chk = w.get("login_app.cgi?chk")
            sn = chk.get("gwsnum")
            tag = "<<< 195" if sn == TARGET_SRN else ""
            print("  %s : session OK  serial=%s onboard=%s %s" % (ip, sn, chk.get("onboard"), tag))
            if sn == TARGET_SRN:
                admin195 = ip
        else:
            print("  %s : challenge only (no session) -> password likely changed" % ip)
    except Exception as e:
        print("  %s : %s" % (ip, str(e)[:50]))

print("\n== [2] Beryl current state ==")
b = BerylSSH()
def q(c, t=60):
    rc, o, e = b.run(c, timeout=t)
    return (o or "").strip()
print("gl-mesh:", q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
                   "PRECFG=$(grep -ac 'overlay module LOADED' /tmp/preconfig.log 2>/dev/null) "
                   "SKIPS=$(grep -ac SKIPPED /tmp/ffi_guard.log 2>/dev/null)"))
print("onbd_scan_status:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 150").replace("\n"," ")[:140])
print("195 i1905 RX total:", q("grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log 2>/dev/null"))
print("195 last i1905 line:", q("grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | tail -1 | head -c 160") or "(none)")
print("195 ARP on Beryl:", q("ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b' | head -4") or "(none)")
b.close()

print("\n== [3] verdict ==")
if admin195:
    print(">>> 195 admin reachable at %s with known password -> I can arm its joiner side directly. NEXT: next command arms it + watches Beryl finalize." % admin195)
else:
    print(">>> 195 admin NOT reachable with known password (IP moved or user changed it).")
    print("    LAST MILE is a physical/app trigger on 195: press its PBC button (Beryl gate is open) OR")
    print("    tell me 195's current admin IP + whether you changed its password, and I'll arm it.")
print("DONE-LASTMILE")

