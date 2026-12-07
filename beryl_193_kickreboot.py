"""KICK + REBOOT-HOLD: poll 193; the instant is_rgw=[] (app cleared self-root):
  1) cut phone off Beryl (deauth + iptables) - proven write-back killer
  2) fire 193's NORMAL reboot CGI (reboot_web_app.cgi) while rootless
  3) cold-boot rootless on Beryl br-lan -> onboarding 0x0007 -> Beryl 0x0008?
Watch Beryl i1905d (all rotated files) + conn_map + wpslist for 4 min.
Restore phone + report at end."""
import sys, os, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
GLPW = os.environ.get("GLPW", "__GLPW__")
ssh = BerylSSH()
def run1(c, t=25):
    try:
        rc, o, e = ssh.run(c, timeout=t)
        return (o or "").strip()
    except Exception as ex:
        return "(err %s)" % str(ex)[:60]

phone = (run1("awk '/192.168.8.153/ {print $3}' /tmp/dhcp.leases").split() or ["MAC_06"])[-1]
print("phone:", phone)

n = Beacon2("192.168.8.193", "admin", P)

def state():
    try:
        st = n.get("mesh_status_web_app.cgi")
        sers = [s.get("SerialNumber") for s in ((st or {}).get("is_rgwSerialNo") or [])]
        return ("WINDOW" if not sers else "SELF"), sers
    except Exception:
        return "DOWN", []

def beryl_read():
    i19 = run1("grep -ahc '8f:a9' /var/log/i1905d.log /tmp/log/i1905d.log.* 2>/dev/null | paste -sd+ - | bc 2>/dev/null || grep -ac '8f:a9' /var/log/i1905d.log")
    a7 = run1("grep -a '8f:a9' /var/log/i1905d.log 2>/dev/null | grep -c '0x0007'")
    a8 = run1("grep -a '8f:a9' /var/log/i1905d.log 2>/dev/null | grep -c '0x0008'")
    cm = run1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'")
    import gl_router as G
    try:
        sid = G.login("root", GLPW)
        res = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result") or {}
        wpl = len(res.get("wpslist") or [])
    except Exception:
        wpl = "?"
    return i19, a7, a8, cm, wpl

def kick_on():
    print(">>> KICK phone off Beryl")
    run1("/usr/sbin/hostapd_cli -i ra0 deauth %s DISASSOC 2>/dev/null; /usr/sbin/hostapd_cli -i rax0 deauth %s DISASSOC 2>/dev/null; hostapd_cli deauth %s DISASSOC 2>/dev/null" % (phone, phone, phone))
    print("   iptables:", run1("iptables -I INPUT -m mac --mac-source %s -j DROP; iptables -I OUTPUT -m mac --mac-destination %s -j DROP; iptables -I FORWARD -m mac --mac-source %s -j DROP; echo armed" % (phone, phone, phone)))

def kick_off():
    print(">>> RESTORE phone")
    run1("iptables -D INPUT -m mac --mac-source %s -j DROP 2>/dev/null; iptables -D OUTPUT -m mac --mac-destination %s -j DROP 2>/dev/null; iptables -D FORWARD -m mac --mac-source %s -j DROP 2>/dev/null; echo restored" % (phone, phone, phone))

t0 = time.time()
kicked = False
print("KICK+REBOOT-HOLD armed. 2s poll / 4min hold after trigger.")
while time.time() - t0 < 540:
    st, sers = state()
    if st == "WINDOW" and not kicked:
        kicked = True
        kick_on()
        # re-login fresh, then fire NORMAL reboot (not deep_factory)
        print(">>> firing 193 NORMAL reboot while rootless")
        r = n.get("reboot_web_app.cgi")
        print("   reboot CGI ->", json.dumps(r)[:140] if isinstance(r, dict) else str(r)[:140])
        b = beryl_read()
        print("   at reboot: i1905d_193=%s 07=%s 08=%s conn=%s wpslist=%s" % b)
    if kicked:
        b = beryl_read()
        i19, a7, a8, cm, wpl = b
        tag = ""
        if str(wpl) not in ("?", "0") and wpl.isdigit() and int(wpl) >= 3:
            tag = "<<< 3RD WPSLIST NODE - ADOPTED"
        if a8 and a8 not in ("0", ""):
            tag += " <<< 0x0008 SEEN"
        if int(time.time() - t0) % 20 < 4:
            print("[%3ds] post-reboot-watch beryl(i1905d=%s 07=%s 08=%s conn=%s wpslist=%s) %s" % (int(time.time()-t0), i19, a7, a8, cm, wpl, tag))
    else:
        if st != "SELF":
            i19, a7, a8, cm, wpl = beryl_read()
        else:
            i19 = a7 = a8 = cm = wpl = "-"
        print("[%3ds] %-6s is_rgw=%s | beryl(i1905d=%s 07=%s 08=%s conn=%s wps=%s)%s"
              % (int(time.time()-t0), st, sers, i19, a7, a8, cm, wpl, "  <TRIGGERED, boot-watching>" if kicked else ""))
    if kicked and time.time() - t0 > 240:
        print("=== FINAL (4 min post-kick) ===")
        i19, a7, a8, cm, wpl = beryl_read()
        print("beryl: i1905d_193=%s 07=%s 08=%s conn_map=%s wpslist=%s" % (i19, a7, a8, cm, wpl))
        st2, sers2 = state()
        print("193 UI:", st2, sers2, "(DOWN = still booting)")
        kick_off()
        break
    time.sleep(2)
print("DONE")


