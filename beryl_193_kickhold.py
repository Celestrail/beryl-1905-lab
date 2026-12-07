"""HOLD-OPEN KILLER: poll 193's self-root; the instant is_rgwSerialNo empties
(WINDOW-OPEN), cut the phone (Redmi .153) off Beryl's WiFi via hostapd deauth +
iptables MAC DROP - so the app's onboarding commit can't write self-root back.
Hold 3 min; sample Beryl i1905d 193-activity / conn_map / wpslist for adoption.
Auto-restore the phone block at end of hold so it can rejoin WiFi."""
import sys, os, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
ssh = BerylSSH()
def run1(cmd, t=25):
    try:
        rc, o, e = ssh.run(cmd, timeout=t)
        return (o or "").strip()
    except Exception as ex:
        return "(err %s)" % str(ex)[:60]

# phone MAC = lease for .153 (Redmi)
lease = run1("awk '/192.168.8.153/ {print $3}' /tmp/dhcp.leases")
phone = lease.split()[-1] if lease else "MAC_06"
print("phone to cut:", phone)

n = Beacon2("192.168.8.193", "admin", P)
def state():
    try:
        st = n.get("mesh_status_web_app.cgi")
        sers = [s.get("SerialNumber") for s in (st.get("is_rgwSerialNo") or [])] if st else []
        return ("WINDOW" if not sers else "SELF"), sers
    except Exception:
        return "DOWN", []

def beryl_read():
    i19 = run1("grep -ac '8f:a9' /var/log/i1905d.log")
    aut = run1("grep -a '8f:a9' /var/log/i1905d.log | grep -cE '0x0007|0x0008|AP_AUTOCONFIG'")
    cm  = run1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'")
    import gl_router as G
    try:
        sid = G.login("root", os.environ.get("GLPW", "__GLPW__"))
        res = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result") or {}
        wl = len(res.get("wpslist") or [])
    except Exception:
        wl = "?"
    return i19, aut, cm, wl

def kick_on():
    print(">>> KICKING phone %s off Beryl WiFi (deauth + iptables DROP)" % phone)
    print("  ", run1("/usr/sbin/hostapd_cli -i wlan0 deauth %s DISASSOC 2>/dev/null; /usr/sbin/hostapd_cli -i wlan1 deauth %s DISASSOC 2>/dev/null" % (phone, phone)))
    print("  ", run1("iptables -I INPUT -m mac --mac-source %s -j DROP && iptables -I OUTPUT -m mac --mac-destination %s -j DROP && iptables -I FORWARD -m mac --mac-source %s -j DROP && echo iptables-armed" % (phone, phone, phone)))

def kick_off():
    print(">>> restoring phone access")
    run1("iptables -D INPUT -m mac --mac-source %s -j DROP; iptables -D OUTPUT -m mac --mac-destination %s -j DROP; iptables -D FORWARD -m mac --mac-source %s -j DROP" % (phone, phone, phone))

t0 = time.time()
kicked_at = None
print("HOLD-OPEN armed. Phone=%s. Poll 2s / hold 3min." % phone)
while time.time() - t0 < 420:
    st, sers = state()
    if st == "WINDOW" and kicked_at is None:
        kicked_at = time.time()
        kick_on()
        i, a, c, w = beryl_read()
        print("  at kick: i1905d_193=%s auto=%s conn=%s wpslist=%s" % (i, a, c, w))
    if kicked_at and time.time() - kicked_at >= 180:
        i, a, c, w = beryl_read()
        print("=== HOLD ENDED: i1905d_193=%s auto_lines=%s conn_map_193=%s wpslist=%s ===" % (i, a, c, w))
        st2, sers2 = state()
        print("193 now: %s is_rgw=%s" % (st2, sers2))
        kick_off()
        print("phone restored. (adopted = wpslist>2 or conn_map_193>0)")
        break
    else:
        if st != "SELF":
            i, a, c, w = beryl_read()
        else:
            i = a = c = w = "-"
        print("[%3ds] %-6s is_rgw=%s | beryl(i1905d=%s auto=%s conn=%s wps=%s)%s"
              % (int(time.time()-t0), st, sers, i, a, c, w, "  <HOLDING>" if kicked_at else ""))
        time.sleep(2)
print("DONE")


