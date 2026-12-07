"""193 ADOPTION (same recipe that worked on 195):
[A] locate 193 (Beryl-side lease/arp/ping + PC-side login probes)
[B] fire factory reset (restore_web_app.cgi?restore_glb) - guarded, aborts if rejected
[C] watch Beryl: open controller Agents connected (expect 2->3), i1905d RX ac:8f:a9,
    fresh lease, gl-mesh lines
Reversible: 193 loses only its 'RGW root @ 28.1' config."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PW193 = os.environ.get("N193_P", "__NOKIA_UI_PASS__")
MAC193 = "MAC_17"

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [A] locate 193 ==")
print("-- Beryl: leases for ac:8f:a9 --")
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -ai 'ac:8f:a9' | head -4") or "(no lease on Beryl)")
print("-- Beryl: ping candidate subnets --")
for ip in ("192.168.28.1", "192.168.18.1", "192.168.8.193"):
    print("  %-16s -> %s" % (ip, bsh("ping -c1 -W1 %s 2>/dev/null | grep -ac 'bytes from'" % ip) or "unreachable"))
print("-- Beryl open controller agents now --")
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1" , t=18)[:300])

# PC-side login probes (PC rides 8.x via ICS; 193's own subnet may be reachable if Beryl routes)
cand = []
for ip in ("192.168.28.1", "192.168.18.1", "192.168.8.193", "192.168.8.194"):
    cand.append(ip)
found = None
for ip in cand:
    try:
        n = Beacon2(ip, "admin", PW193)
        ok = False
        for _ in range(2):
            try:
                if n.login():
                    ok = True; break
            except Exception:
                time.sleep(1.5)
        if ok:
            j = n.get("login_app.cgi?chk") or {}
            wm = (n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode") or {}).get("workMode")
            print("193 FOUND at %s: serial=%s workMode=%s onboard=%s" % (ip, j.get("gwsnum"), wm, j.get("onboard")))
            found = (ip, n)
            break
        else:
            print("  %s: login FAIL" % ip)
    except Exception as e:
        print("  %s: ERR %s" % (ip, str(e)[:50]))

if not found:
    print("\n193 not reachable from PC - Beryl-side state only; aborting (do NOT blind-reset).")
    b.close(); sys.exit(0)

ip, n = found
print("\n== [B] fire factory reset on 193 (%s) ==" % ip)
try:
    r = n.s.post(n.base + "/restore_web_app.cgi?restore_glb",
                 data="csrf_token=%s" % n.token, timeout=12, allow_redirects=False)
    body = r.text.strip()[:150]
    print("reset -> %d %s" % (r.status_code, body))
    accepted = (r.status_code in (200, 302, 303)) and "403" not in str(r.status_code)
except Exception as e:
    accepted = ("RemoteDisconnected" in str(e) or "aborted" in str(e).lower())
    print("reset -> socket dropped: %s (reboot signature = ACCEPTED)" % str(e)[:80])
if not accepted:
    print("!! reset rejected - 193 untouched. STOP.")
    b.close(); sys.exit(0)
print("193 rebooting...")

print("\n== [C] watch Beryl adoption (~5 min) ==")
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
mk_l = int(bsh("wc -l < /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null") or 0)
mk_lease = int(bsh("wc -l < /tmp/dhcp.leases 2>/dev/null") or 0)
for i in range(30):
    time.sleep(10)
    st = bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=16)
    try:
        ag = json.loads(st).get("Controller", {}).get("Agents connected")
    except Exception:
        ag = "?"
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: %s' | tail -1" % (mk_i, MAC193), t=12)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|ac:8f:a9' | tail -2" % mk_g, t=12)
    newlease = bsh("awk 'NR>+%d' /tmp/dhcp.leases 2>/dev/null | grep -ai 'ac:8f:a9' | tail -1" % mk_lease, t=12)
    line = "[%3ds] agents=%s" % (10*(i+1), ag)
    if newlease: line += " | new-lease: " + newlease.replace("\n"," ")[:90]
    if rx: line += " | i1905dRX(193): " + rx.replace("\n"," ")[:110]
    if gl: line += " | gl-mesh: " + gl.replace("\n"," ")[:110]
    print(line)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null", t=12) or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null", t=12) or mk_g)
    mk_l = int(bsh("wc -l < /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null", t=12) or mk_l)
    if str(ag) in ("3", "4") and rx:
        print("\n>>> 193 ADOPTED: open-controller agents=%s + genuine i1905d RX from ac:8f:a9" % ag)
        break

print("\n== [D] final ==")
print("-- open controller --")
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=18)[:300])
print("-- i1905d eth1 neighbours --")
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aA5 'eth1' | head -10"))
print("-- 193 leases on Beryl --")
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -ai 'ac:8f:a9' | head -4") or "(none yet)")
b.close()
print("\nDONE")


