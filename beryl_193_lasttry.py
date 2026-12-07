"""193: last clean attempt to reach 'proper ethernet mesh agent under Beryl'.
 1. L1 read: OnBoardStatusMapp, is_rgwSerialNo, root_info, workMode
 2. Try to nudge rootless: whw_onboarding_status_app.cgi?act=Set&OnBoardStatusMapp=<val>
    (probe a few values) -- watch if is_rgwSerialNo clears
 3. Fire headless cold reboot: reboot_app.cgi act=Reboot
 4. Poll for ~120s while 193 boots: is_rgwSerialNo, and any 0x0007 on Beryl
Beryl watcher (beryl_193_watch.py) should be running in parallel for the 1905 side.
"""
import os, sys, json, time
import requests, urllib3
urllib3.disable_warnings()
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def r1(c, t=20):
    rc, o, e = b.run(c, t); return (o or "").strip()

H = "192.168.8.193"; BASE = "https://" + H
PW = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
UA = "Dalvik/2.1.0 (Android 16)"
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": UA, "Accept-Charset": "UTF-8",
                  "Content-Type": "application/x-www-form-urlencoded"})

def l1():
    s.get(BASE + "/login_app.cgi?chk", timeout=10)
    r = s.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
    sc = r.headers.get("Set-Cookie", "")
    pairs = [p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
    s.headers["Cookie"] = "; ".join(x for x in pairs if not x.startswith("err="))

def mesh():
    try:
        j = json.loads(s.get(BASE + "/mesh_status_web_app.cgi", timeout=8).text)
        return j.get("is_rgwSerialNo"), j.get("root_info"), j.get("workMode")
    except Exception as e:
        return ("ERR " + str(e)[:50], None, None)

def obd():
    try:
        j = json.loads(s.get(BASE + "/whw_onboarding_status_app.cgi?status", timeout=8).text)
        return j.get("OnBoardStatusMapp", j)
    except Exception as e:
        return "ERR " + str(e)[:50]

print("== 193 L1 baseline ==")
l1()
print("cookie:", s.headers.get("Cookie", "")[:50])
irg, ri, wm = mesh()
print("is_rgw:", json.dumps(irg), "| workMode:", wm)
print("root_info:", json.dumps(ri)[:200])
print("OnBoardStatusMapp:", obd())

print("\n== 2) nudge onboarding status (watch is_rgw clear?) ==")
for val in ("None", "InProgress", "0", "NotOnboarded"):
    try:
        rr = s.post(BASE + "/whw_onboarding_status_app.cgi",
                    data="act=Set&OnBoardStatusMapp=" + val, timeout=8)
        irg2, _, _ = mesh()
        print("Set OnBoardStatusMapp=%s -> %s | is_rgw now: %s" %
              (val, rr.text[:80], json.dumps(irg2)[:120]))
        time.sleep(2)
    except Exception as e:
        print("Set %s ERR %s" % (val, str(e)[:50]))

# no 'restore' - the cold reboot below resets 193's onboarding state anyway
irg, ri, wm = mesh()
print("post-nudge is_rgw:", json.dumps(irg), "| workMode:", wm)

print("\n== 3) headless cold reboot (reboot_app.cgi act=Reboot) ==")
try:
    rr = s.post(BASE + "/reboot_app.cgi", data="act=Reboot", timeout=8)
    print("reboot ->", rr.status_code, rr.text[:120])
except Exception as e:
    print("reboot ERR", str(e)[:80])

print("\n== 4) poll 193 return + Beryl 1905 for ~110s ==")
time.sleep(20)  # let 193 drop
for i in range(11):
    time.sleep(10)
    up = ping_ok = None
    irg = None
    try:
        s2 = requests.Session(); s2.verify = False
        s2.headers["User-Agent"] = UA
        s2.get(BASE + "/login_app.cgi?chk", timeout=5)
        r2 = s2.post(BASE + "/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=6)
        sc2 = r2.headers.get("Set-Cookie", "")
        s2.headers["Cookie"] = "; ".join(p.split(";")[0].strip() for p in sc2.split(",")
                                         if "=" in p.split(";")[0] and not p.split(";")[0].startswith("err="))
        j2 = json.loads(s2.get(BASE + "/mesh_status_web_app.cgi", timeout=6).text)
        irg = j2.get("is_rgwSerialNo")
        print("[%2d] 193 UP | is_rgw=%s | OnBoard=%s" % (i * 10, json.dumps(irg)[:100], obd()))
    except Exception:
        print("[%2d] 193 down (booting)" % (i * 10))
    # Beryl 1905 check each loop
    ev = r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -2")
    if ev:
        print("     BERYL i1905d 193 evidence:", ev.replace("\n", " | ")[:200])

print("\n== FINAL Beryl agent count ==")
print(r1("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -o 'Agents connected[^}]*'"))
print(r1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -E 'Device\\[|name:' | head -12"))
print("DONE")

