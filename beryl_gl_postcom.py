"""beryl_gl_postcom.py - READ-ONLY. WiFiController sub is active; why is initialized still false?
Find the NEXT gate: all gl-mesh AMX sub paths (which active vs failing), the log after the
sub-active timestamp, i1905d-ready state, and full gl-mesh status fields. No restarts, 195 blocked.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
        "gl=$(ps|grep -ac boot_glmesh) i19=$(ps|grep -ac boot_i1905d) wld=$(ps|grep -ac boot_wld)", t=50)[0])

print("\n== [1] ALL AMX sub paths gl-mesh wants + active-vs-fail counts ==")
print(R("echo ---requested-paths---; grep -ahoE 'X_PRPLWARE-COM_[A-Za-z.]+|COM_[A-Za-z]+'"
        " /var/log/gl-mesh 2>/dev/null | sort | uniq -c; "
        "echo ---active-lines---; grep -ac 'subscription active' /var/log/gl-mesh; "
        "grep -a 'subscription active' /var/log/gl-mesh 2>/dev/null | sed 's/.*path //' | sort -u; "
        "echo ---failing-now---; grep -a 'subscription activation failed' /var/log/gl-mesh | tail -3", t=60)[0])

print("\n== [2] gl-mesh log AFTER the sub-active moment (what's next?) ==")
print(R("grep -an 'subscription active' /var/log/gl-mesh | tail -1; "
        "awk 'NR>=1' /var/log/gl-mesh 2>/dev/null | tail -30", t=60)[0])

print("\n== [3] i1905d-ready / connect lines ==")
print(R("grep -aiE 'i1905d ready|connect i1905d|wait i1905d|agent|Agent.Info|topology' "
        "/var/log/gl-mesh 2>/dev/null | tail -20", t=60)[0])

print("\n== [4] FULL gl-mesh status fields ==")
print(R("ubus call gl-mesh status 2>&1", t=60)[0])

print("\n== [5] i1905d state: beaming? any 195 RX? client count ==")
print(R("echo ---i19-TX/RX---; grep -aE 'TX src|RX|new client|agent' /var/log/i1905d.log 2>/dev/null | tail -12; "
        "echo ---uds-client---; ss -x 2>/dev/null | grep -a uds_broker | head -4", t=60)[0])

print("\n== [6] health ==")
print(R("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[0])
print("\nDONE-POSTCOM (names the NEXT gl-mesh init gate: i1905d-ready / a 2nd sub / agent-info / topology)")
b.close()
