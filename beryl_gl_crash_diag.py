"""gl-mesh crash investigation + full re-arm (why online->offline?):
[1] stability: gl-mesh/i1905d procs x3 reads (10s apart) - crashing in a loop?
[2] gl-mesh ubus method list NOW (does enable_wps exist on THIS instance?)
[3] crash forensics: last 40 lines of /var/log/gl-mesh + rotated - look for
    segfault/assert/crash/restart loops; procd crash count if available
[4] i1905d state + its log tail (it's what relays 195 frames to gl-mesh)
[5] if healthy: trigger_onbd_scan + enable_wps pbc dst=all + wps field readback"""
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
        except Exception:
            last = "(ssh drop, retry)"
            time.sleep(2)
    return last

def procs():
    out = bsh("ps -A 2>/dev/null | grep -aE 'gl-mesh|i1905d|beerocks_cont' | grep -av grep | awk '{print $1\" \"$2\" \"$NF}'")
    return out

print("== [1] stability (3 reads, 10s apart) ==")
r1, r2, r3 = procs(), None, None
time.sleep(10); r2 = procs()
time.sleep(10); r3 = procs()
print("read1:\n" + (r1 or "(empty)"))
print("read2:\n" + (r2 or "(empty)"))
print("read3:\n" + (r3 or "(empty)"))
pid_g1 = [l for l in (r1 or "").splitlines() if "gl-mesh" in l]
pid_g3 = [l for l in (r3 or "").splitlines() if "gl-mesh" in l]
same_pid = bool(pid_g1) and pid_g1 == pid_g3
print("gl-mesh same-PID across 20s:", same_pid, "|", pid_g1, "->", pid_g3)

print("\n== [2] gl-mesh methods on this instance ==")
print(bsh("ubus call gl-mesh status 2>&1 | head -5"))
print(bsh("ubus call gl-mesh __bad_method__ 2>&1 | head -18"))

print("\n== [3] crash forensics ==")
print("-- /var/log/gl-mesh last 30 (non-amx-noise) --")
print(bsh("tail -n 30 /var/log/gl-mesh 2>/dev/null | grep -aviE 'query firmware|CALL|RETURN|dm:object' | tail -18"))
print("-- crash markers across rotated logs --")
print(bsh("grep -ahiE 'segfault|signal|crash|aborted|assert|fatal|core dump' /var/log/gl-mesh /tmp/log/gl-mesh.00* 2>/dev/null | tail -10") or "(no crash markers)")
print("-- procd restart history --")
print(bsh("logread -e 0 2>/dev/null | grep -aiE 'gl-mesh' | tail -10" ) or "(logread empty)")

print("\n== [4] i1905d state ==")
print("i1905d proc:", bsh("ps -A 2>/dev/null | grep -a 'i1905d' | grep -acv grep"))
print("-- i1905d log tail 6 --")
print(bsh("tail -6 /var/log/i1905d.log 2>/dev/null"))
if not bsh("ps -A 2>/dev/null | grep -a 'i1905d' | grep -acv grep") or "0" in bsh("ps -A 2>/dev/null | grep -a 'i1905d' | grep -acv grep"):
    print("i1905d down -> restarting")
    print(bsh("/etc/init.d/gl-mesh restart 2>&1 | head -3", t=90))
    time.sleep(15)
    print("procs now:", procs())

print("\n== [5] re-arm (if tree is up) ==")
print("trigger_onbd_scan ->", bsh("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -4"))
r = bsh("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -4")
print("enable_wps pbc@all ->", r or "(empty=ok)")
time.sleep(2)
print("-- wps field --")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aA12 '\"wps\"' | head -14") or "(wps empty)")
print("-- onbd_scan_status --")
print(bsh("ubus call gl-mesh onbd_scan_status 2>/dev/null | head -8"))
b.close()
print("\nDONE")
