"""FIRE THE CORRECT FACTORY RESET on 195: POST /restore_web_app.cgi?restore_glb
(the standard do_factory_default, POST_CSRF) - previous attempt used a wrong URL
(act=do_factory_default without query) so 195 is still AP_Bridge root.
After the reboot, watch Beryl's two onboarding surfaces for a REAL adoption:
 - open prplmesh controller (Agents connected 1 -> 2)
 - GL i1905d/gl-mesh (RX e0:1f:2b, adding agent)
195 will reboot ~90s then boot into out-of-box onboarding (agent searching for a root)."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

H195 = "192.168.8.195"
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
CTR_MAC = "MAC_24"

print("== [1] fire the CORRECT factory reset ==")
w = Beacon2(H195, "admin", PW)
if not w.login():
    print("195 login FAIL"); sys.exit(0)
print("195 login OK")
try:
    r = w.s.post(w.base + "/restore_web_app.cgi?restore_glb",
                 data="csrf_token=%s" % w.token, timeout=12, allow_redirects=False)
    print("reset -> %d %s" % (r.status_code, r.text.strip()[:120]))
    accepted = r.status_code in (200, 302, 303) and r.status_code != 403
except Exception as e:
    accepted = "RemoteDisconnected" in str(e) or "aborted" in str(e).lower()
    print("reset -> socket dropped on POST: %s (reboot signature = ACCEPTED)" % str(e)[:80])
if not accepted:
    print("!! reset rejected - 195 untouched. STOP.")
    sys.exit(0)
print("195 accepted reset; rebooting ~90s...")

print("\n== [2] Beryl marks + poll 195 return + adoption (5 min) ==")
b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
mk_l = int(bsh("wc -l < /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null") or 0)
adopted = False
for i in range(30):
    time.sleep(10)
    # Beryl open controller
    st = bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=15)
    try:
        ag = json.loads(st).get("Controller", {}).get("Agents connected")
    except Exception:
        ag = "?"
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: %s' | tail -1" % (mk_i, CTR_MAC), t=12)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|PRECONFIG-CANDIDATE|e0:1f:2b' | tail -2" % mk_g, t=12)
    br = bsh("awk 'NR>+%d' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | grep -aiE 'e0:1f:2b|onboard|agent connected|associate' | tail -2" % mk_l, t=12)
    line = "[%3ds] open-agents=%s" % (10*(i+1), ag)
    if rx: line += " | i1905dRX(195): " + rx.replace("\n"," ")[:100]
    if gl: line += " | gl-mesh: " + gl.replace("\n"," ")[:110]
    if br: line += " | beerocks: " + br.replace("\n"," ")[:110]
    print(line)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    mk_l = int(bsh("wc -l < /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null") or mk_l)
    if str(ag) not in ("1", "?", "1 ") and not adopted:
        adopted = True
        print("\n>>> OPEN CONTROLLER ADOPTED: Agents connected = %s" % ag)
    # is 195 back?
    if i >= 8:
        try:
            c = Beacon2(H195, "admin", PW)
            if c.login():
                j = c.get("login_app.cgi?chk") or {}
                print("   195 back: onboard=%s workMode=%s gwstatus=%s"
                      % (j.get("onboard"), j.get("workMode"), j.get("gwstatus")))
                try:
                    ms = c.get("mesh_status_web_app.cgi")
                    root = json.dumps(ms.get("root_info"))
                    print("   195 root_info: %s | is_rgw: %s" % (root[:200], json.dumps(ms.get("is_rgwSerialNo"))[:120]))
                except Exception:
                    pass
                c.close() if hasattr(c, "close") else None
        except Exception:
            pass

print("\n== [3] FINAL ==")
print("-- Beryl prplmesh --")
print(bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=15)[:500])
print("-- i1905d total RX(195) lines now --")
print(bsh("grep -ac 'RX src: %s' /var/log/i1905d.log 2>/dev/null" % CTR_MAC))
print("-- gl-mesh last adopt lines --")
print(bsh("grep -aiE 'adding agent|add nodes|PRECONFIG' /var/log/gl-mesh 2>/dev/null | tail -5"))
print("ADOPTED via open controller:", adopted)
b.close()
print("\nDONE")


