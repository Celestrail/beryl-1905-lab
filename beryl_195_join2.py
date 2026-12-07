"""195 definitive join attempt #2 (gl-mesh now stable, 195 unblocked, fresh OOB window).
Pre-verified: gl-mesh stable since 23:06 (bad-arg count frozen at 4), 195 unblocked & i1905-active.
[1] ARM registrar CONFIRMED: enable_wps pbc@all until gl-mesh 'wps' field shows active/prepare
    (retry up to 3x; if gl-mesh object gone -> /etc/init.d/gl-mesh restart first)
[2] fresh-reset 195 @ 18.1 (its OOB boot auto-searches ~90s post-boot - proven twice)
[3] watch ~5 min:
     - i1905d: 195's 0x0007 SEARCH -> Beryl 0x0008 -> THE 0x0009/0x000c WSC exchange
     - gl-mesh: on_pairing / 'add nodes' lines + bad-arg crash delta (must stay 0)
     - wps field transitions
[4] hold check: GL topology contains e0:1f:2b + 195 .85 station assoc + 195 root_info
[5] if no WSC frames by end: print the physical-button finish (195 PBC + Beryl WPS) and stop.
Reconnect-safe: one fresh SSH conn per batch, short commands."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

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

def wps_state():
    s = batch({"w": "ubus call gl-mesh status 2>/dev/null | grep -aA10 '\"wps\"' | head -12"}).get("w", "")
    return s

print("== [1] ARM registrar (confirmed) ==")
armed = False
for i in range(3):
    r = batch({"e": "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3"}, t=25)
    print("enable_wps attempt%d -> %s" % (i + 1, r.get("e", r.get("_ssh", ""))[:120]))
    time.sleep(4)
    st = wps_state()
    if '"active"' in st or '"prepare"' in st:
        armed = True
        print(">>> registrar CONFIRMED ARMED (wps field: active/prepare)")
        break
if not armed:
    print("registrar not armed - gl-mesh object may be down; restarting service")
    print(batch({"x": "/etc/init.d/gl-mesh restart 2>&1 | head -3"}, t=120).get("x", ""))
    time.sleep(30)
    print(batch({"e": "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3"}, t=25))
    time.sleep(4)
    print(wps_state())
ba0 = badarg()
print("baseline bad-arg crashes:", ba0)

print("\n== [2] fresh-reset 195 @ 18.1 ==")
try:
    import requests, urllib3
    urllib3.disable_warnings()
    from nokia_beacon2 import Beacon2
    w = Beacon2("192.168.18.1", "admin", os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__"))
    if w.login():
        r = w.s.post(w.base + "/restore_web_app.cgi?restore_glb", data="csrf_token=%s" % w.token,
                     timeout=12, allow_redirects=False)
        print("195 reset -> %d %s" % (r.status_code, r.text.strip()[:90]))
    else:
        print("18.1 login FAIL - aborting cleanly")
        sys.exit(0)
except Exception as e:
    print("18.1 reset ERR", str(e)[:90]); sys.exit(0)

print("\n== [3] watch 195's boot window (~4.5 min) ==")
mk_i = batch({"m": "wc -l < /var/log/i1905d.log 2>/dev/null"}).get("m", "0")
mk_g = batch({"m": "wc -l < /var/log/gl-mesh 2>/dev/null"}).get("m", "0")
saw_wsc = False
add_ok = False
crashed = False
for i in range(27):
    time.sleep(10)
    d = batch({"wsc": "awk 'NR>+%s' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|0x000c' | tail -3" % mk_i,
               "rx":  "awk 'NR>+%s' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f:2b' | tail -2" % mk_i,
               "gl":  "awk 'NR>+%s' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|on_pairing|PRECONFIG-CANDIDATE' | tail -3" % mk_g,
               "ba":  "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"}, t=20)
    wsc, rx, gl, ba = d.get("wsc", ""), d.get("rx", ""), d.get("gl", ""), d.get("ba", "0")
    if wsc: saw_wsc = True
    if "add nodes" in gl: add_ok = True
    if int(ba or 0) > ba0:
        crashed = True
        print("   !!! gl-mesh CRASHED (bad-arg +%d) - re-blocking 195" % (int(ba) - ba0))
        break
    line = "[%3ds]" % (10 * (i + 1))
    if rx:  line += " RX195: " + rx.replace("\n", " | ")[:140]
    if wsc: line += " WSC: " + wsc.replace("\n", " | ")[:200]
    if gl:  line += " GL: " + gl.replace("\n", " | ")[:140]
    if line != "[%3ds]" % (10 * (i + 1)):
        print(line)
    mk_i = int(d.get("mi") or mk_i)
    mk_i = int(batch({"m": "wc -l < /var/log/i1905d.log 2>/dev/null"}).get("m") or mk_i)
    mk_g = int(batch({"m": "wc -l < /var/log/gl-mesh 2>/dev/null"}).get("m") or mk_g)
    if saw_wsc and add_ok:
        break
if crashed:
    print(batch({"rb": "nft add table inet gl_195block 2>/dev/null; "
                       "nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; "
                       "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
                       "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; "
                       "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; echo re-blocked"}))

print("\n== [4] hold verification ==")
print("GL topology:", batch({"t": "ubus call gl-mesh get_topology 2>/dev/null | head -c 800"}).get("t", "(empty)"))
print(".85 station on Beryl:",
      batch({"s": "for r in ra0 rax0 rax3; do iw dev $r station dump 2>/dev/null | grep -ac 'MAC_26' | tr '\\n' ' '; done"}).get("s", ""))
print("open controller:", batch({"ag": "timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | grep -ao '\"Agents connected\": [0-9]*'"}).get("ag", ""))
try:
    s = requests.Session(); s.verify = False
    s.headers.update({"User-Agent": "Dalvik/2.1.0"})
    j = requests.get("https://192.168.18.1/login_app.cgi?chk", verify=False, timeout=8).json()
    print("195 chk:", "onboard=%s gwstatus=%s" % (j.get("onboard"), j.get("gwstatus")))
except Exception as e:
    print("18.1:", str(e)[:60])

print("\n== [5] verdict ==")
if add_ok:
    print(">>> GL 'add nodes' HIT - 195 adoption completed at the GL layer. Re-check the web view in ~60s.")
elif saw_wsc:
    print(">>> WSC exchange observed but GL layer pending - keep watching (or re-run watch only).")
elif crashed:
    print(">>> gl-mesh crashed on 195 events again - the broker.lua vendor wall holds. "
          "195 re-blocked. Firmware transplant is the only remaining route (your authorized fallback).")
else:
    print(">>> 195 searched but no WSC frames: its joiner side never armed. PHYSICAL FINISH:")
    print("     (a) re-arm: I'll re-run enable_wps pbc@all")
    print("     (b) press 195's PBC button (~3s hold) -> its WSC joiner emits M1 on the wired side")
    print("     (c) press Beryl's WPS button (optional re-arm, same window)")
    print("     Then tell me and I'll run the 3-min watcher for 0x0009 + 'add nodes success'.")
print("DONE")


