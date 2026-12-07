"""195 - arm Beryl WSC registrar CONFIRMABLY, then background-watcher for the
PBC-triggered WSC handshake. Robust to SSH 10054 (retry+reconnect).
[1] confirm /etc/config/gl-mesh still has onboard + new_join_confirmed (the gate)
[2] arm: enable_wps pbc on all ifaces; CONFIRM via gl-mesh status 'wps' field
[3] start background watcher (3 min): i1905d 0x0009/0x000c frames, gl-mesh
    'add nodes success'/'on_pairing', prplmesh agent stability, 195 OOB chk
[4] print 'PRESS 195 PBC NOW' + how to tail the watcher
"""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

LOG = os.path.join(os.getcwd(), "beryl_195_wsc_watch.log")
open(LOG, "w").close()
def wlog(m):
    line = time.strftime("%H:%M:%S ") + m
    print(line)
    with open(LOG, "a") as f:
        f.write(line + "\n")

def bsh(cmd, t=40, retries=3):
    last = ""
    for k in range(retries):
        try:
            b = BerylSSH()
            try:
                rc, out, err = b.run(cmd, timeout=t)
                last = (out or "").strip()
                b.close()
                return last
            finally:
                pass
        except Exception as e:
            last = "(err: %s)" % str(e)[:40]
            try:
                b.close()
            except Exception:
                pass
            time.sleep(2)
    return last

print("== [1] onboarding gate flags on Beryl ==")
cfg = bsh("grep -aE \"onboard|new_join_confirmed\" /etc/config/gl-mesh 2>/dev/null")
print(cfg if cfg else "(flags missing - re-setting...)")
if "new_join_confirmed" not in cfg:
    bsh("uci set gl-mesh.base.onboard=1; uci set gl-mesh.base.new_join_confirmed=1; "
        "uci commit gl-mesh; echo re-committed")
    print("re-asserted onboard=1 new_join_confirmed=1")
print("-- gl-mesh status wps + node_add now --")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aA4 '\"wps\"' | head -8"))

print("\n== [2] ARM WSC registrar + CONFIRM ==")
for dst in ("all", "eth1", "ra0", "rax0"):
    r = bsh("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"%s\"}' 2>&1 | head -4" % dst, t=15)
    print("  enable_wps pbc@%s -> %s" % (dst, r.replace("\n", " ")[:140] or "(empty=ok)"))
    time.sleep(1)
# CONFIRM armed: wps field must be non-empty
wps = bsh("ubus call gl-mesh status 2>/dev/null | grep -aA6 '\"wps\"' | head -8")
print("-- wps field after arm --")
print(wps if wps else "(wps still empty)")
armed = ('"wps"' in wps and wps.strip().count('"') > 4) and ("[]" not in wps)
print("ARMED:", armed)

print("\n== [3] watcher for PBC->WSC handshake (~3 min) - run in background ==")
# write a small self-contained watcher the user can also tail
watcher = '''
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
LOG = os.path.join(os.getcwd(), "beryl_195_wsc_watch.log")
def wlog(m):
    line = time.strftime("%H:%M:%S ") + m
    print(line)
    open(LOG, "a").write(line + "\\n")
b = BerylSSH()
def bsh(cmd, t=30):
    for k in range(3):
        try:
            rc, out, err = b.run(cmd, timeout=t); return (out or "").strip()
        except Exception as e:
            time.sleep(2)
    return ""
mk_i = int(bsh("wc -l < /var/log/i1905d.log") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh") or 0)
for i in range(18):
    time.sleep(10)
    wsc = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|0x000c|WSC' | tail -4" % mk_i, t=14)
    gl  = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|on_pairing|PRECONFIG|candidate|SUCCESS' | tail -4" % mk_g, t=14)
    line = "[%2ds]" % (10*(i+1))
    if wsc: line += " WSC: " + wsc.replace(chr(10), " | ")[:240]; wlog("WSC ACTIVE")
    if gl:  line += " GL: "  + gl.replace(chr(10), " | ")[:200]
    if wsc or gl: wlog(line)
    else: print(line)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh") or mk_g)
    if "add nodes success" in gl:
        wlog(">>> GL LAYER COMPLETED - 195 should be ONLINE in the web view"); break
print("WATCHER DONE")
'''
wpath = os.path.join(os.getcwd(), "beryl_195_wsc_watch.py")
open(wpath, "w").write(watcher)

print("\n== ACTION ==")
print("  Beryl WSC registrar armed=%s" % armed)
print("  >>> PRESS 195's PBC/WPS BUTTON NOW (the small button on the beacon).")
print("      If Beryl's WPS button is easier, press that instead (arms registrar).")
print("  Watcher script staged: beryl_195_wsc_watch.py  (logs to beryl_195_wsc_watch.log)")
print("  I'll run the watcher next; tell me when you've pressed the button.")
b.close()
print("\nDONE")
