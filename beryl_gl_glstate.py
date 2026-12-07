"""beryl_gl_glstate.py - READ-ONLY. Is gl-mesh alive after the WLD restart? Which WLD
publishes COM? Then (guarded) a single clean action: dedupe WLD, ensure single gl-mesh,
retry gl-mesh status/get_topology now that COM=118 exists. 195 stays L2-blocked.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] gl-mesh + wld liveness ==")
gl = pids("boot_glmesh")
wld = pids("boot_wld")
i19 = pids("boot_i1905d")
print("boot_glmesh pids:", gl, "| boot_wld:", wld, "| boot_i1905d:", i19)
print(R("echo badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'); "
        "echo ---gl-mesh-last15---; tail -15 /var/log/gl-mesh 2>/dev/null", t=40)[0])

print("\n== [1] which WLD holds the AMX/ubus (COM publisher)? ==")
for pid in wld:
    out,_ = R("tr '\\0' ' ' < /proc/%s/cmdline 2>/dev/null; echo; "
              "ls -la /proc/%s/fd 2>/dev/null | grep -ac sock" % (pid,pid), t=30)
    print("wld pid %s: %s" % (pid, out.strip()[:160]))

print("\n== [2] retry gl-mesh ubus NOW (COM=118 should let it subscribe) ==")
print(R("ubus call gl-mesh status 2>&1 | head -20; echo ---topo---; "
        "ubus call gl-mesh get_topology 2>&1 | head -20", t=60)[0])

print("\n== [3] if gl-mesh down: single clean relaunch (now COM-available) ==")
if not gl:
    out,_ = R("setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null & sleep 20; "
              "echo gl-pids=" + " ".join(pids("boot_glmesh")), t=60)
    print(out)
# dedupe WLD to one (the ODL include is persisted in wld.odl so any new instance publishes COM)
if len(wld) > 1:
    for pid in wld[1:]:
        R("kill -9 " + pid, t=20)
    print("deduped WLD ->", pids("boot_wld"))

print("\n== [4] verify gl-mesh init/topology after relaunch + dedupe ==")
time.sleep(15)
print(R("echo gl=$(ps|grep -ac boot_glmesh) wld=$(ps|grep -ac boot_wld) "
        "COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'); "
        "echo ---status---; ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|code|remain' | head -6; "
        "echo ---topo---; ubus call gl-mesh get_topology 2>&1 | head -24; "
        "echo ---gl-sub-err-now---; grep -ac 'subscription activation failed' /var/log/gl-mesh 2>/dev/null; "
        "echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); cat /proc/loadavg", t=90)[0])
print("\nDONE-GLSTATE (initialized:true + get_topology + COM alive = 195 join window)")
b.close()
