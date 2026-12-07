"""195: demote to AP_Bridge beacon mode via its OOB web, arm Beryl registrar, set up PBC finish.
[1] Beryl: confirm gl-mesh up, arm registrar (enable_wps pbc@all -> wps field active/prepare),
    record crash baseline (auto re-block guard if it moves)
[2] 195 @18.1: demote OOB-root -> AP_Bridge beacon mode via its OOB web admin
    (self-correcting: try setBridgemodeinfo/brEnable=1 variants; verify workMode flips; 195 reboots)
[3] after reboot: re-login on 18.1, read chk/workMode; try zerotouch gmode=start (if open)
[4] 2 min watch: i1905d SEARCH/WSC from 195, gl-mesh adopt lines, crash guard
[5] print the PBC instruction (user presses 195's button) + watcher handoff"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
P195 = "192.168.18.1"

def batch(cmds, t=40):
    out = {}
    try:
        b = BerylSSH()
        for name in cmds:
            rc, o, e = b.run(cmds[name], timeout=t)
            out[name] = (o or "").strip()
        b.close()
    except Exception as ex:
        out.setdefault("_ssh", "(conn failed: %s)" % str(ex)[:60])
    return out

def badarg():
    return int(batch({"b": "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"}).get("b") or 0)

print("== [1] Beryl: gl-mesh up + arm registrar ==")
up = batch({"up": "ubus call gl-mesh status 2>&1 | head -c 40"}).get("up", "")
print("gl-mesh object:", up[:40])
ba0 = badarg()
print("crash baseline (bad-arg lines):", ba0)
arm = batch({"e": "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3"}, t=25)
print("enable_wps pbc@all ->", arm.get("e", arm.get("_ssh", ""))[:120] or "(ok)")
time.sleep(4)
wps = batch({"w": "ubus call gl-mesh status 2>/dev/null | grep -aA8 '\"wps\"' | head -10"}).get("w", "")
print("wps field:", wps[:200].replace("\n", " ") or "(empty)")

print("\n== [2] 195 @18.1: demote OOB-root -> AP_Bridge beacon mode ==")
import requests, urllib3
urllib3.disable_warnings()
w = Beacon2(P195, "admin", PW)
if not w.login():
    print("18.1 login FAIL - abort"); sys.exit(0)
print("login OK, token:", str(w.token)[:12])
try:
    print("workMode before:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
except Exception as e:
    print("getWorkMode err", str(e)[:60])

demoted = False
variants = [
    ("json brEnable=1", "whw_beacon_mode_app_web_app.cgi", json.dumps({"brEnable": 1}), {"Content-Type": "application/json"}),
    ("form brEnable=1+csrf", "whw_beacon_mode_app_web_app.cgi", "brEnable=1&csrf_token=%s" % w.token, None),
    ("form setWorkMode", "whw_beacon_mode_app.cgi", "workMode=AP_Bridge&brEnable=1&csrf_token=%s" % w.token, None),
]
for label, cgi, body, hdr in variants:
    try:
        h = dict(hdr) if hdr else {}
        r = w.s.post(w.base + "/" + cgi, data=body.encode() if isinstance(body, str) else body, headers=h, timeout=15)
        txt = r.text.split("\r\n\r\n", 1)[-1][:150]
        print("TRY %-22s -> %d %s" % (label, r.status_code, txt))
        ok = '"result":0' in txt or '"result": 0' in txt
        time.sleep(45)  # 195 reboots in ~30-40s on mode change
        wm = None
        for _ in range(4):
            n2 = Beacon2(P195, "admin", PW)
            try:
                if n2.login():
                    wm = n2.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
                    break
            except Exception:
                time.sleep(10)
        print("   -> workMode now:", wm)
        if wm in ("AP_Bridge", "Bridge", "AP", "Beacon", "AGENT"):
            demoted = True
            break
    except Exception as e:
        print("TRY %s ERR %s" % (label, str(e)[:60]))
print("DEMOTED:", demoted)

print("\n== [3] 195 state after demotion ==")
s3 = None
for _ in range(5):
    n3 = Beacon2(P195, "admin", PW)
    try:
        if n3.login():
            s3 = n3
            break
    except Exception:
        time.sleep(10)
if s3:
    chk = s3.get("login_app.cgi?chk")
    wm = s3.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
    print("chk: onboard=%s gwstatus=%s | workMode=%s" % (chk.get("onboard"), chk.get("gwstatus"), wm))
    r = s3.s.get(s3.base + "/whw_zerotouchonb_status_app.cgi", timeout=12)
    print("zerotouch status:", r.status_code, r.text.split("\r\n\r\n", 1)[-1][:150])
    if r.status_code != 403:
        print("zerotouch OPEN - firing start+poll (no PBC needed)")
        print(s3.s.post(s3.base + "/whw_zerotouchonb_app.cgi",
                        data="act=AddBeacon&BeaconSrn=a2831544f5fdb6ed&csrf_token=%s" % s3.token,
                        timeout=15).text[:150])
        r2 = s3.s.get(s3.base + "/whw_zerotouchonb_status_app.cgi?gmode=start", timeout=15)
        print("gmode=start:", r2.status_code, r2.text.split("\r\n\r\n", 1)[-1][:150])
        for i in range(4):
            time.sleep(6)
            r3 = s3.s.get(s3.base + "/whw_zerotouchonb_status_app.cgi?gmode=poll", timeout=12)
            print("  poll%d: %s" % (i, r3.text.split("\r\n\r\n", 1)[-1][:140]))

print("\n== [4] watch Beryl 2 min (SEARCH from 195 + WSC + adopt, crash-guarded) ==")
mk_i = int(batch({"m": "wc -l < /var/log/i1905d.log 2>/dev/null"}).get("m") or 0)
mk_g = int(batch({"m": "wc -l < /var/log/gl-mesh 2>/dev/null"}).get("m") or 0)
ba_now = badarg()
for i in range(12):
    time.sleep(10)
    d = batch({"rx": "awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]{4} [A-Z_]+.*ifname: [a-z0-9]+' | tail -5" % mk_i,
               "gl": "awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|on_pairing|PRECONFIG-CANDIDATE' | tail -3" % mk_g,
               "ba": "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"}, t=20)
    rx, gl, ba = d.get("rx", ""), d.get("gl", ""), int(d.get("ba") or 0)
    line = "[%2ds]" % (10 * (i + 1))
    if rx:  line += " RX195: " + rx.replace("\n", " | ")[:300]
    if gl:  line += " GL: " + gl.replace("\n", " | ")[:160]
    if ba > ba_now:
        line += "  !! gl-mesh crash +%d - RE-BLOCKING 195" % (ba - ba_now)
        print(line)
        print(batch({"rb": "nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; echo re-blocked"}).get("rb", ""))
        break
    print(line)
    ba_now = ba
    mk_i = int(batch({"m": "wc -l < /var/log/i1905d.log 2>/dev/null"}).get("m") or mk_i)
    mk_g = int(batch({"m": "wc -l < /var/log/gl-mesh 2>/dev/null"}).get("m") or mk_g)

print("\n== [5] STATE + PBC instruction ==")
print("if 195 is now AP_Bridge + zerotouch was 403: the finish is the PBC button:")
print("  PRESS 195's PBC/PUSH-BUTTON NOW (hold 3-5s).")
print("  (Optional: also press Beryl's WPS button - registrar is armed.)")
print("  Then tell me 'pressed' and I'll run a 3-min WSC 0x0009 watcher + GL topology check.")
print("DONE")


