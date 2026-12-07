"""beryl_gl_churn.py - READ-ONLY. WLD churn cadence + cause.
 [1] live-watch WLD eco pid every 2s for 40s (detect churn now)
 [2] wldsup.log tail (with any timestamps) + gl-mesh-wld last WLD pids
 [3] why does WLD exit? last WLD stderr/stdout lines; any ODL/eco errors
 [4] is it the ODL state? verify current ODL + wld.lua parse on a DRY run
 [5] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] live-watch WLD eco pid x20 @2s (churn now?) ==")
prev=None; changes=[]
for i in range(20):
    cur = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '", t=12)[0].strip()
    if cur != prev:
        changes.append("%ds -> %s" % (i*2, cur))
    prev = cur
    time.sleep(2)
print("pid changes over 40s:", " | ".join(changes) if changes else "NONE (stable)")

print("\n== [2] wldsup.log cadence ==")
print(R("tail -20 /var/log/gl-wldsup.log 2>/dev/null; echo ---count-last-5min---; grep -ac 'respawn in 4s' /var/log/gl-wldsup.log", t=25)[0])

print("\n== [3] why does WLD exit? (recent WLD log tail + any eco/lua errors) ==")
print(R("tail -15 /var/log/gl-mesh-wld 2>/dev/null; echo ---any-err/stacktrace---; grep -aE 'error|Error|ERR|stack traceback|panic|core dump|SIGSEGV|cannot|failed' /var/log/gl-mesh-wld 2>/dev/null | tail -15", t=25)[0])

print("\n== [4] current ODL + wld.lua parse health ==")
print(R("echo '--- wld_definitions line5:'; sed -n '5p' /etc/amx/wld/wld_definitions.odl; echo '--- ODL backups (experiment trail):'; ls -1 /etc/amx/wld/*.odl* 2>/dev/null; echo '--- dry-parse wld.lua (does it load ODL clean?):'; grep -ac 'ERROR' /var/log/gl-wldsup.log", t=30)[0])

print("\n== [5] amxrt single-instance? (a 2nd amxrt would fail-bind pwhm_usp.sock) ==")
print(R("ps|grep -a 'island/usr/bin/amxrt'|grep -av grep; echo ---count---; ps|grep -a 'island/usr/bin/amxrt'|grep -av grep|wc -l", t=20)[0])

print("\n== [6] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-CHURN (is WLD churning on its own now? what's the exit cause?)")
b.close()
