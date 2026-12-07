"""beryl_gl_ownwld.py - READ-ONLY.
 [1] is our WLD (29172) under which procd instance? (is it the gl-mesh service's 'wld' child or a separate gl-wld instance?)
 [2] does gl-mesh have a way to be told WLD is up? (check /tmp pid files, procd instances, ubus 'wld' object methods)
 [3] confirm WLD's Initialized event fires reliably (count events across boots)
 [4] guard + health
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

print("\n== [1] procd instances owning wld (who is the supervisor?) ==")
print(R("ps -o pid,ppid,cmd 2>/dev/null | grep -ai 'run-wld\\|boot_wld\\|procd\\|init' | grep -av grep | head; echo ---ppid-of-wld---; pid=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1); ppid=$(ps|awk -v p=$pid '$1==p{print $2}' 2>/dev/null); echo wld=$pid ppid=$ppid; ps|awk -v q=$ppid '$1==q{print}' 2>/dev/null | head -2", t=25)[0])
print(R("ls /tmp/.procd 2>/dev/null; ls /var/run/.procd 2>/dev/null; echo ---instances---; for f in /tmp/.procd/*/pid; do d=$(dirname $f); echo \"$(basename $(dirname $d)) = $(cat $f 2>/dev/null)\"; done 2>/dev/null | head -30", t=25)[0])

print("\n== [2] any 'wld' ubus object + its methods (a signal gl-mesh could watch) ==")
print(R("ubus list 2>/dev/null | grep -ai '^wld\\b\\|wld$'; echo ---; for o in wld WLD gl-wld; do echo -n \"$o methods: \"; ubus call $o 2>&1 | head -1; done", t=25)[0])

print("\n== [3] WLD Initialized event count across all boots (reliable?) ==")
print(R("grep -ac 'initialized change event sent' /var/log/gl-mesh-wld /var/log/gl-wldsup.log 2>/dev/null; echo ---last---; grep -a 'initialized change event sent' /var/log/gl-mesh-wld /var/log/gl-wldsup.log 2>/dev/null | tail -3", t=20)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-OWNWLD (is WLD a gl-mesh procd child or external? reliable Initialized event? ubus wld handle?)")
b.close()
