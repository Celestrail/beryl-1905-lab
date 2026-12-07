"""Boot-in-rootless test:
1) Read 193 now (did the app re-write self-root after phone restore?)
2) If still WINDOW (rootless), reboot 193 via its own reboot CGI +
   watch Beryl i1905d for a boot-time 0x0007 (the 195 path) + PC segment
   capture of 89-3A frames on Beryl's br-lan.
3) If it re-locked to SELF, report and stop (window closed)."""
import sys, os, time, json, subprocess
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

P = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
ssh = BerylSSH()
def run1(c, t=25):
    try:
        rc, o, e = ssh.run(c, timeout=t)
        return (o or "").strip()
    except Exception as ex:
        return "(err %s)" % str(ex)[:60]

n = Beacon2("192.168.8.193", "admin", P)
print("login 193:", "OK" if n.login() else "FAIL")
st = n.get("mesh_status_web_app.cgi")
isrgw = st.get("is_rgwSerialNo") if st else None
sers = [s.get("SerialNumber") for s in (isrgw or [])] if isinstance(isrgw, list) else []
root = (st or {}).get("root_info")
wm = n.get("whw_beacon_mode_app.cgi?getWorkMode")
print("workMode:", wm.get("workMode") if isinstance(wm, dict) else wm)
print("is_rgw:", sers, "| root_info:", json.dumps(root))

def beryl_state():
    i19 = run1("grep -ac '8f:a9' /var/log/i1905d.log")
    a7  = run1("grep -a '8f:a9' /var/log/i1905d.log | grep -c '0x0007'")
    a8  = run1("grep -a '8f:a9' /var/log/i1905d.log | grep -c '0x0008'")
    cm  = run1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'")
    import gl_router as G
    try:
        sid = G.login("root", os.environ.get("GLPW", "__GLPW__"))
        res = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result") or {}
        wpl = len((res.get("wpslist")) or [])
    except Exception:
        wpl = "?"
    return i19, a7, a8, cm, wpl

b = beryl_state()
print("beryl BEFORE: i1905d_193=%s 07=%s 08=%s conn_map=%s wpslist=%s" % b)

if sers:
    print("\n>>> 193 re-locked to SELF after phone restore - WINDOW CLOSED by the app.")
    print("    (write-back succeeded this time; the kick window was missed on restore timing)")
    print("    Next attempt: re-trigger app clear + re-arm kick-hold, longer hold / re-kick loop.")
    print("DONE")
    sys.exit(0)

print("\n>>> 193 STILL ROOTLESS - firing reboot + boot watch (195-style 0x0007 test)")
# PC segment capture in background (Beryl br-lan = Wi-Fi 2 on PC)
cap = subprocess.Popen([sys.executable, "pc_cap193.py"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
r = n.get("reboot_web_app.cgi")
print("193 reboot ->", json.dumps(r)[:120] if isinstance(r, dict) else str(r)[:120])
time.sleep(5)
t0 = time.time()
last = None
while time.time() - t0 < 180:
    b = beryl_state()
    i19, a7, a8, cm, wpl = b
    cur = (i19, a7, a8, cm, wpl)
    tag = ""
    if str(wpl) not in ("?", "0") and int(str(wpl)) >= 3:
        tag = "<<< 3RD WPSLIST NODE"
    if a8 and str(a8) not in ("0", ""):
        tag = "<<< BERYL ANSWERED 193 (0x0008)"
    if cur != last:
        print("[%3ds] i1905d_193=%s 07=%s 08=%s conn_map=%s wpslist=%s %s"
              % (int(time.time() - t0), i19, a7, a8, cm, wpl, tag))
        last = cur
    time.sleep(10)

print("\n=== 193 after boot ===")
time.sleep(20)
for host in ("192.168.8.193", "192.168.18.1"):
    try:
        n2 = Beacon2(host, "admin", P)
        if not n2.login():
            print(host, ": UI up, login failed"); continue
        st2 = n2.get("mesh_status_web_app.cgi")
        i2 = st2.get("is_rgwSerialNo")
        s2 = [s.get("SerialNumber") for s in (i2 or [])]
        print(host, ": is_rgw=", s2, "root=", json.dumps(st2.get("root_info")))
        break
    except Exception as ex:
        print(host, ":", str(ex)[:70])
cap.wait(timeout=30) if cap else None
print("\nPC capture results: see pc_cap193.py output (last run) - recheck below")
run1("echo done")
print("DONE")

