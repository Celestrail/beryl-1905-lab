"""beryl_gl_state.py - READ-ONLY fast state probe (no blocking procd commands)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=40):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    return [p for p in R("ps|grep -a "+pat+"|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()]

print("== pids ==")
print("gl=" + ",".join(pids("boot_glmesh")) + " wld=" + ",".join(pids("boot_wld")) +
      " i19=" + ",".join(pids("boot_i1905d")) + " amxrt=" + ",".join(pids("island/usr/bin/amxrt")))
print("\n== gl-mesh status ==")
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|onbd_code\\|code\\|remain\\|error'", t=25)[0])
print("\n== is gl-mesh service managed? (init.d stop-able, non-blocking) ==")
print(R("ls -la /etc/init.d/gl-mesh 2>&1; echo ---; head -3 /etc/init.d/gl-mesh 2>&1", t=20)[0])
print("\n== guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
b.close()
