"""beryl_gl_dmtools.py - READ-ONLY. Use GL's OWN DM tools to answer: is the DM store serving
WiFi.Initialized / WiFi.EndPoint.ConnectionStatus at all? (amx-cli / amx_poll_object / amx_monitor_dm
/ amx_wait_for, island LD path). Plus: gl-mesh's CURRENT 'query initialized state' log lines.
 [0] guard
 [1] locate amx tools + island LD; amx-cli -s status (hub live?)
 [2] read the two DM values gl-mesh wants (poll_object / monitor_dm / cli, several syntaxes)
 [3] gl-mesh log: all 'WLD-SYNC query' lines (completed vs failed vs empty) for the current pid
 [4] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]
LD = "export LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib"
IB = "/opt/mtkmesh/island/usr/bin"

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
print("amxrt:", pids("island/usr/bin/amxrt"), "wld:", pids("boot_wld"), "gl:", pids("boot_glmesh"), "i19:", pids("boot_i1905d"))
print("COM:", R("ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM", t=30)[0].strip(),
      "WiFi:", R("ubus list 2>/dev/null|grep -ac '^WiFi'", t=30)[0].strip())

print("\n== [1] locate amx DM tools + hub status ==")
print(R("ls -la " + IB + "/amx* 2>/dev/null; ls -la /opt/mtkmesh/island/bin/amx* 2>/dev/null | head", t=40)[0])
print(R(LD + "; echo ---cli-status---; timeout 25 " + IB + "/amx-cli -s status 2>&1 | head -6; "
        "pkill -9 -f amx-cli 2>/dev/null; echo amxcli-left=$(ps|grep -ac amx-cli)", t=60)[0])

print("\n== [2] READ the two DM values (every plausible tool/syntax) ==")
# amx_poll_object
for target in ("WiFi.Initialized", "WiFi", "X_PRPLWARE-COM_WiFiController", "WiFi.EndPoint.ConnectionStatus"):
    out = R(LD + "; timeout 20 " + IB + "/amx_poll_object " + target + " 2>&1 | head -6; pkill -9 -f amx_poll_object 2>/dev/null", t=40)[0]
    print("poll_object %s => %s" % (target, out.strip().replace("\n"," | ")[:220]))
# amx_monitor_dm (watch 6s for any Initialized event + value)
print("---monitor_dm 6s---")
out = R(LD + "; timeout 6 " + IB + "/amx_monitor_dm 2>&1 | head -16; pkill -9 -f amx_monitor_dm 2>/dev/null", t=30)[0]
print(out.strip()[:500] or "(monitor_dm produced no output)")
# amx_wait_for
out = R(LD + "; timeout 8 " + IB + "/amx_wait_for 'WiFi.Initialized==true' 2>&1 | head -4; pkill -9 -f amx_wait_for 2>/dev/null", t=25)[0]
print("wait_for =>", out.strip()[:200] or "(none)")
# amx-cli explicit dm get forms
for form in ("-s get X_PRPLWARE-COM_WiFiController.Initialized", "get X_PRPLWARE-COM_WiFiController.Initialized",
             "-s 'get X_PRPLWARE-COM_WiFiController'"):
    out = R(LD + "; timeout 15 " + IB + "/amx-cli " + form + " 2>&1 | head -5; pkill -9 -f amx-cli 2>/dev/null", t=30)[0]
    print("cli %s => %s" % (form, out.strip().replace("\n"," | ")[:200]))

print("\n== [3] gl-mesh current-pid WLD-SYNC query lines ==")
glp = pids("boot_glmesh")
print("gl pids:", glp)
print(R("grep -a 'WLD-SYNC\\|query initialized\\|query EndPoint\\|empty response\\|on_wld_initialized' /var/log/gl-mesh | tail -14", t=40)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg; pkill -9 -f amx_ 2>/dev/null; true", t=40)[0])
print("\nDONE-DMTOOLS (DM tools return a value = store alive, gl-mesh-client gap; all empty = DM store not exposed -> DM-proxy/backend fix)")
b.close()
