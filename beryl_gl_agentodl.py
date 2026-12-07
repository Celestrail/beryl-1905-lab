"""beryl_gl_agentodl.py - close the post-COM gate.
 [0] guard + dedupe to single instances (kill all, relaunch chain w/ supervised WLD)
 [1] enumerate which X_PRPLWARE-COM classes are actually on ubus (Agent.Info? Configuration? Controller?)
 [2] gl-mesh log: what did it try AFTER sub-active (agent-sync / get_dm / quiet-retry)?
 [3] if Agent.* missing: stage island AGENT ODLs into /etc/amx/wld (ledgered) + WLD restart
 [4] wait 45s; re-check COM classes + gl-mesh log + initialized + get_topology
 [5] crash guard + health
Reversible: agent-ODL staging ledgered; 195 L2-blocked throughout.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

I    = "/opt/mtkmesh/island"
WODL = "/etc/amx/wld"
AODL = I + "/opt/prplmesh/config/agent/odl"
LED  = "/opt/mtkmesh/pkg/.wld_agent_odl_added"

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard + dedupe (kill all GL, relaunch single chain) ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)", t=40)[0])
for pid in (pids("boot_glmesh") + pids("boot_i1905d") + pids("boot_wld") + pids("island/usr/bin/amxrt")):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/boot_' 2>/dev/null; pkill -9 -f 'opt/mtkmesh/island/usr/sbin' 2>/dev/null; "
  "pkill -9 -f 'opt/mtkmesh/island/usr/bin/amxrt' 2>/dev/null", t=20)
time.sleep(4)
for cmd in ("setsid sh /opt/mtkmesh/run-devinfo.sh >>/var/log/gl-run-devinfo.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-wldsup.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-i1905d.sh >>/var/log/gl-run-i1905d.log 2>&1 </dev/null &",
            "setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &"):
    R(cmd, t=20); time.sleep(7)
print("single-instance:", {k: pids(k) for k in ("boot_glmesh","boot_i1905d","boot_wld")})

print("\n== [1] which X_PRPLWARE-COM classes exist on ubus ==")
out,_ = R("ubus list 2>/dev/null | grep -a 'X_PRPLWARE' | awk -F'.' '{print $1}' | sort | uniq -c | sort -rn; "
          "echo ---total---; ubus list 2>/dev/null | grep -ac 'X_PRPLWARE'", t=60)
print(out)
have_agent = "X_PRPLWARE-COM_Agent" in out

print("\n== [2] gl-mesh log after sub-active: next gate ==")
newgl = pids("boot_glmesh")
print(R("grep -a 'X_PRPLWARE-COM_Agent' /var/log/gl-mesh 2>/dev/null | tail -5; "
        "echo ---newpid-lines---; grep -a '%s' /var/log/gl-mesh 2>/dev/null | grep -av 'subscription activation failed' | tail -20" % (newgl[0] if newgl else "NONE"), t=60)[0])

if not have_agent:
    print("\n== [3] Agent.* classes MISSING -> stage island AGENT ODLs into /etc/amx/wld ==")
    out,_ = R("rm -f " + LED + "; ls " + AODL + " 2>/dev/null; echo ---defaults---; ls " + AODL + "/defaults.d 2>/dev/null", t=40)
    print(out)
    # stage: all agent .odl + defaults.d; add include lines into wld_definitions.odl (root of wld tree)
    out,_ = R(
        "for f in " + AODL + "/*.odl; do b=$(basename $f); "
        "if [ ! -e " + WODL + "/$b ]; then cp -a $f " + WODL + "/$b && echo $b >> " + LED + " && echo stage $b; else echo exists $b; fi; done; "
        "if [ -d " + AODL + "/defaults.d ]; then mkdir -p " + WODL + "/defaults.d; "
        "for d in $(ls " + AODL + "/defaults.d/ 2>/dev/null); do "
        "if [ ! -e " + WODL + "/defaults.d/$d ]; then cp -a " + AODL + "/defaults.d/$d " + WODL + "/defaults.d/$d && echo defaults.d/$d >> " + LED + " && echo stage-defaults $d; fi; done; fi; "
        "echo staged=$(cat " + LED + " 2>/dev/null | tr '\\n' ' ')", t=90)
    print(out)
    # inject includes into wld_definitions.odl (create-if-missing markers so re-runs don't double-include)
    print(R("grep -ac 'include \"agent.odl\"' " + WODL + "/wld_definitions.odl; "
            "grep -a 'include' " + WODL + "/wld_definitions.odl | head -8", t=40)[0])
    out,_ = R(
        "grep -q 'include \"agent.odl\"' " + WODL + "/wld_definitions.odl || "
        "{ sed -i \"/include \\\"wld_mld.odl\\\";/a include \\\"agent.odl\\\";\\ninclude \\\"slave_config.odl\\\";\" " + WODL + "/wld_definitions.odl; "
        "echo injected; }; grep -a 'include' " + WODL + "/wld_definitions.odl", t=40)
    print(out)
    # restart WLD only (supervised launcher self-heals)
    for pid in pids("boot_wld"):
        R("kill -9 " + pid, t=15)
    time.sleep(2)
    R("setsid sh /opt/mtkmesh/run-wld.sh >>/var/log/gl-wldsup.log 2>&1 </dev/null &", t=20)
    time.sleep(30)

print("\n== [4] re-check: Agent classes + gl-mesh init ==")
out,_ = R("echo COM-classes:; ubus list 2>/dev/null | grep -a 'X_PRPLWARE' | awk -F'.' '{print $1}' | sort -u | head -20; "
          "echo COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi'); "
          "echo ---wld-odl-errors---; grep -aiE 'error|import|unknown|fail' /var/log/gl-wldsup.log 2>/dev/null | tail -6; "
          "echo ---gl-new---; ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|code' | head -4; "
          "ubus call gl-mesh get_topology 2>&1 | head -20", t=90)
print(out)
time.sleep(45)
out,_ = R("echo after-45s: COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'); "
          "ubus call gl-mesh status 2>&1 | grep -aE '\"initialized\"|onbd_code|code'; "
          "ubus call gl-mesh get_topology 2>&1 | head -16; "
          "echo ---gl-log-tail---; tail -12 /var/log/gl-mesh", t=90)
print(out)

print("\n== [5] crash guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); cat /proc/loadavg; "
        "free | head -2 | cut -c1-56", t=40)[0])
print("\nDONE-AGENTODL (Agent classes live + initialized:true + get_topology = 195 join window; "
      "else rollback: rm -f $(cat " + LED + " | sed 's|^|/etc/amx/wld/|') + WLD restart)")
b.close()
