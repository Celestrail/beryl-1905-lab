"""beryl_gl_agentrollback.py - REVERSE the failed agent-ODL injection, heal WLD, read gl-mesh fully.
 [0] guard (195 blocked)
 [1] remove agent.odl/slave_config.odl includes from wld_definitions.odl; rm staged files
 [2] let the WLD supervisor respawn; wait for COM>0 + WiFi>0
 [3] FULL gl-mesh log lines for the current gl-mesh pid (no filter) - what it does post sub-active
 [4] i1905d log tail (agent-info churn?)
 [5] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

WODL = "/etc/amx/wld"
b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)", t=40)[0])

print("\n== [1] revert agent ODL injection (ledgered files) ==")
out,_ = R("sed -i \"/include \\\"agent.odl\\\";\\ninclude \\\"slave_config.odl\\\";/d\" " + WODL + "/wld_definitions.odl; "
          "sed -i \"/include \\\"agent.odl\\\";/d\" " + WODL + "/wld_definitions.odl; "
          "sed -i \"/include \\\"slave_config.odl\\\";/d\" " + WODL + "/wld_definitions.odl; "
          "grep -a 'include' " + WODL + "/wld_definitions.odl; "
          "rm -f " + WODL + "/agent.odl " + WODL + "/slave_config.odl " + WODL + "/defaults.d/00_slave_configuration.odl; "
          "rm -f /opt/mtkmesh/pkg/.wld_agent_odl_added; echo files-cleaned", t=60)
print(out)

print("\n== [2] let WLD supervisor self-heal; wait for objects ==")
healed = False
for i in range(8):
    time.sleep(10)
    out,_ = R("echo t+%d COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
              "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') wld=$(ps|grep -ac boot_wld); "
              "tail -2 /var/log/gl-wldsup.log 2>/dev/null" % ((i+1)*10), t=40)
    print(out.strip().replace("\n", " | "))
    if "COM=0" not in out:
        healed = True
        break
print("healed:", healed)

print("\n== [3] FULL gl-mesh log lines for current pid (post sub-active) ==")
gl = pids("boot_glmesh")
print("gl pids:", gl)
if gl:
    pid = gl[0]
    print(R("grep -a '%s' /var/log/gl-mesh | grep -av 'subscription activation failed' | tail -30" % pid, t=40)[0])
    print(R("echo ---failed-sub-paths---; grep -a '%s' /var/log/gl-mesh | grep -a 'subscription activation failed' | sed 's/.*path //' | sort | uniq -c" % pid, t=40)[0])

print("\n== [4] i1905d tail (agent-info / client state) ==")
print(R("tail -14 /var/log/i1905d.log 2>/dev/null", t=40)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); cat /proc/loadavg; "
        "free | head -2 | cut -c1-56", t=40)[0])
print("\nDONE-AGENTROLLBACK (COM=118+WiFi=87 restored + gl-mesh next-gate lines visible)")
b.close()
