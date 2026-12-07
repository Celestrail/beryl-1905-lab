"""ADOPT 193 (RGW root @ 28.1, WAN on Beryl br-lan = 8.200).
[R1] Beryl: temp host-route 192.168.28.1 via 192.168.8.200; verify reachability
[R2] PC: temp route 192.168.28.0/24 via 8.1 (ICS gw) so nokia_beacon2 can reach 28.1
[M1] login 193 @ 28.1 (__NOKIA_UI_PASS__), confirm serial ALCLB2B28282 + workMode=RGW, fire
     factory reset (restore_web_app.cgi?restore_glb)
[W]  watch: open controller 2->3, i1905d RX MAC_17, new br-lan lease
[R3] cleanup: remove Beryl + PC routes
"""
import os, sys, json, time, subprocess
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

IP193_LAN = "192.168.28.1"
PW = os.environ.get("N193_P", "__NOKIA_UI_PASS__")
MAC193 = "MAC_17"

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

def pc(cmd):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                       capture_output=True, text=True, timeout=40)
    return (r.stdout + r.stderr).strip()

cleanup_beryl = False
cleanup_pc = False
try:
    print("== [R1] Beryl temp route: 28.1 via 8.200 ==")
    exists = "192.168.28.1" in bsh("ip route | grep -a 'via 192.168.8.200'")
    if not exists:
        print(bsh("ip route add 192.168.28.1/32 via 192.168.8.200 2>&1; echo rc=$?"))
        cleanup_beryl = True
    print("-- Beryl ping 28.1 --")
    print(bsh("ping -c2 -W1 192.168.28.1 2>/dev/null | grep -a 'bytes from' | head -2") or "no reply yet")
    print(bsh("timeout 10 curl -sk 'https://192.168.28.1/login_app.cgi?chk' 2>/dev/null | head -c 300"))

    print("\n== [R2] PC temp route: 28.0/24 via 8.1 ==")
    r = pc("route print | Select-String '192.168.28.0'")
    if "192.168.28.0" in r:
        print("PC route to 28.0.0.0 already present")
    else:
        print(pc("route add 192.168.28.0 mask 255.255.255.0 192.168.8.1"))
        cleanup_pc = True
    print("PC ping 28.1:", pc("ping -n 2 -w 1500 192.168.28.1 | Select-String 'bytes from|TTL'"))

    print("\n== [M1] login 193 @ 28.1 + factory reset ==")
    n = None
    for _ in range(4):
        try:
            n = Beacon2(IP193_LAN, "admin", PW)
            if n.login():
                break
        except Exception:
            pass
        time.sleep(2)
    if not (n and getattr(n, "sid", None)):
        print("193 @ 28.1 login FAIL - stopping before any reset")
        # show raw check
        import requests, urllib3, ssl
        urllib3.disable_warnings()
        s = requests.Session(); s.verify = False
        r = s.get("https://%s/login_app.cgi?chk" % IP193_LAN, timeout=10)
        print("raw ?chk ->", r.status_code, r.text[:200])
        sys.exit(0)
    chk = n.get("login_app.cgi?chk") or {}
    wm = (n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode") or {}).get("workMode")
    print("193 confirmed: serial=%s workMode=%s onboard=%s gwready=%s"
          % (chk.get("gwsnum"), wm, chk.get("onboard"), chk.get("gwready")))
    if chk.get("gwsnum") != "ALCLB2B28282":
        print("!! NOT 193's serial - aborting reset")
        sys.exit(0)
    try:
        r = n.s.post(n.base + "/restore_web_app.cgi?restore_glb",
                     data="csrf_token=%s" % n.token, timeout=12, allow_redirects=False)
        print("reset -> %d %s" % (r.status_code, r.text.strip()[:120]))
        ok = r.status_code in (200, 302, 303)
    except Exception as e:
        ok = ("RemoteDisconnected" in str(e) or "aborted" in str(e).lower())
        print("reset -> socket drop (%s) = reboot signature" % str(e)[:60])
    if not ok:
        print("!! reset rejected - 193 untouched")
        sys.exit(0)
    print("193 rebooting into out-of-box joiner...")

    print("\n== [W] watch Beryl adoption (~5 min) ==")
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
    for i in range(30):
        time.sleep(10)
        st = bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=16)
        try:
            ag = json.loads(st).get("Controller", {}).get("Agents connected")
        except Exception:
            ag = "?"
        rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: %s' | tail -1" % (mk_i, MAC193), t=12)
        ls = bsh("grep -ai '%s' /tmp/dhcp.leases 2>/dev/null | tail -1" % MAC193, t=12)
        line = "[%3ds] agents=%s" % (10*(i+1), ag)
        if rx: line += " | RX(193): " + rx.replace("\n"," ")[:100]
        if ls and i > 10: line += " | lease: " + ls.replace("\n"," ")[:80]
        print(line)
        mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null", t=12) or mk_i)
        if str(ag) in ("3","4") and rx:
            print("\n>>> 193 ADOPTED via open controller (agents=%s, genuine RX from %s)" % (ag, MAC193))
            break
finally:
    print("\n== [R3] cleanup routes ==")
    if cleanup_beryl:
        print("Beryl:", bsh("ip route del 192.168.28.1/32 via 192.168.8.200 2>&1 || echo '(route already gone)'"))
    if cleanup_pc:
        print("PC:", pc("route delete 192.168.28.0 2>&1; route print | Select-String '192.168.28'"))
b.close()
print("\nDONE")


