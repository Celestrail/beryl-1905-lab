"""beryl_gl_serviceobj.py - READ-ONLY.
 [1] did gl-mesh EVER attempt start_wld / service add / SM waiting? (all rotated + current logs)
 [2] does a GL ubus 'service'/'proc' registry object exist on this base?
 [3] REPORT3 poll
 [4] guard + health
"""
import os, sys, time, glob
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] start_wld / service add / SM-waiting attempts across ALL gl-mesh logs ==")
print(R("for f in /var/log/gl-mesh /var/log/gl-mesh.00* ; do [ -f \"$f\" ] || continue; echo \"--- $f\"; grep -aE 'service add|service delete|start_proc|start_wld|stop_wld|proc_running|ubus_init|add_common|waiting|wps trigger|handle_.*_state|enter_.*_state' \"$f\" | head -15; done; echo; echo '== distinct boot pids and their last 2 lines (where each boot parked) =='; grep -ao 'gl-mesh\\[[0-9]*\\]' /var/log/gl-mesh | sort -u | head -40", t=60)[0])

print("\n== [2] GL ubus service registry present? ==")
print(R("ubus list 2>/dev/null | grep -aiE 'service|proc|instance|procd' ; echo ---generic---; ubus list 2>/dev/null | head -30; echo; echo ---try-service-call---; ubus call service list 2>&1 | head -3; ubus call service add 2>&1 | head -2", t=30)[0])

print("\n== [3] REPORT3 poll (PC) ==")
f = os.path.join(os.getcwd(), "wld_disasm", "REPORT3.md")
print("REPORT3:", os.path.exists(f), os.path.getsize(f) if os.path.exists(f) else 0)
rec = sorted(glob.glob(os.path.join(os.getcwd(), "wld_disasm", "*.py")), key=lambda x: os.stat(x).st_mtime, reverse=True)[:3]
for g in rec:
    print("  active:", os.path.basename(g), int(time.time() - os.stat(g).st_mtime), "s ago")

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-SERVICEOBJ (did gl-mesh reach start_wld? does the GL ubus service registry exist?)")
b.close()
