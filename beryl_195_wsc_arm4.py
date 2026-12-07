"""195 fix step 0: gl-mesh health check + auto-recover + re-arm WSC registrar.
[1] ps: gl-mesh / i1905d / beerocks processes
[2] ubus object presence (gl-mesh, i1905d, X_PRPLWARE-COM_Controller)
[3] if gl-mesh down: restart service, re-assert flags, wait for ubus object
[4] arm: trigger_onbd_scan + enable_wps pbc dst=all + confirm wps field
[5] print button instruction"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    last = "(err)"
    for k in range(3):
        try:
            rc, out, err = b.run(cmd, timeout=t)
            last = (out or "").strip()
            break
        except Exception as e:
            last = "(ssh-err: %s)" % str(e)[:50]
            time.sleep(2)
    return last

print("== [1] processes ==")
print(bsh("ps -A | grep -aE 'gl-mesh|i1905d|beerocks' | grep -av grep | awk '{print $1, $2, $NF}' | head -12"))

print("\n== [2] ubus objects ==")
print(bsh("ubus list 2>/dev/null | grep -aE '^gl-mesh$|^i1905d$|X_PRPLWARE-COM_Controller$'"))

gl_alive = bsh("ps -A | grep -ac 'eco /usr/sbin/gl-mesh'").strip()
if gl_alive in ("0", "", "1"):
    # note: grep -ac counts lines incl own match; be lenient
    pass
alive_out = bsh("ps -A | grep -a 'eco /usr/sbin/gl-mesh' | grep -av grep | wc -l")
if alive_out.strip() in ("0",):
    print("\n== [3] gl-mesh DOWN -> restarting service ==")
    print(bsh("/etc/init.d/gl-mesh restart 2>&1 | head -3", t=90))
    time.sleep(20)
    print("-- wait for ubus object --")
    for i in range(6):
        has = bsh("ubus list 2>/dev/null | grep -ac '^gl-mesh$'")
        if has.strip() == "1":
            print("gl-mesh ubus object back (after %ds)" % (20 + i * 10))
            break
        time.sleep(10)
    # re-assert flags (they live in /etc/config/gl-mesh but belt+braces)
    print(bsh("grep -aE \"onboard|new_join\" /etc/config/gl-mesh"))
    print("i1905d up?", bsh("ps -A | grep -ac 'eco /usr/sbin/i1905d'"))

print("\n== [4] arm WSC registrar ==")
print("trigger_onbd_scan ->", bsh("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -4"))
for i in range(3):
    r = bsh("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -4", t=20)
    print("  enable_wps pbc@all #1...: %s" % (r.replace("\n", " ")[:150] or "(empty=ok)"))
    time.sleep(2)
print("-- wps field now --")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aA12 '\"wps\"' | head -14"))
print("-- onbd_scan_status --")
print(bsh("ubus call gl-mesh onbd_scan_status 2>/dev/null | head -8"))

print("\n== [5] BINARY STATE ==")
print("gl-mesh proc:", bsh("ps -A | grep -a 'eco /usr/sbin/gl-mesh' | grep -acv grep"))
print("i1905d proc: ", bsh("ps -A | grep -a 'eco /usr/sbin/i1905d' | grep -acv grep"))
print("\n>>> NOW: press 195's PBC button (physical) - its OOB search + WSC M1 will start.")
print(">>>     optional: Beryl's WPS button too (re-arms registrar).")
print(">>>     then tell me; watcher beryl_195_wsc_watch.py will catch the handshake.")
b.close()
print("DONE")
