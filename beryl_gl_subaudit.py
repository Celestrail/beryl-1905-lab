"""beryl_gl_subaudit.py - READ-ONLY. The definitive trigger-side audit.
 [1] gl-mesh log section for CURRENT pid: ALL lines (incl. 'create subscription', 'waiting for activation')
 [2] every 'create subscription N' across the whole log (which sub ids ever appeared)
 [3] ubus: is X_PRPLWARE-COM_Agent / .Info / .Configuration PUBLISHED in WLD's DM tree?
 [4] uci gl-mesh base config re-confirmed (mode/enabled/onboard)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])
curgl = [p for p in R("ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'", t=15)[0].split() if p.isdigit()][0]

print("\n== [1] current gl-mesh (%s) full log section ==" % curgl)
print(R("grep -a 'gl-mesh\\[%s\\]' /var/log/gl-mesh | head -40" % curgl, t=25)[0])

print("\n== [2] every 'create subscription' / 'waiting for activation' ever ==")
print(R("grep -a 'create subscription\\|waiting for activation\\|subscription active\\|activation failed' /var/log/gl-mesh | tail -25", t=25)[0])
print("distinct sub ids:")
print(R("grep -ao 'create subscription [0-9]*' /var/log/gl-mesh | sort -u | tr '\\n' ' '; echo", t=20)[0])

print("\n== [3] is the COM_Agent tree published? ==")
print(R("ubus list 2>/dev/null | grep -a 'Agent' | head -20; echo ---; ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=30)[0])

print("\n== [4] uci gl-mesh base ==")
print(R("uci show gl-mesh | head -25", t=20)[0])

print("\n== [5] guard + health ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=25)[0])
print("\nDONE-SUBAUDIT (which gl-mesh subscriptions ever existed + is the Agent tree published?)")
b.close()
