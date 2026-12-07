"""beryl_gl_cutover_recover.py - kill the OLD setsid daemons by explicit pid, let procd respawn the 4th instance, verify all 4 running."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

OLD_PIDS = ["4922","5114","5281","17623","29172","29916"]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] registry: which 4th instance is not running? ==")
print(R("ubus call service list 2>/dev/null | awk '/\"gl-mesh\"/{f=1} f{print} f&&/^\\t\\},?/ && ++c==1{exit}' | grep -aE '\"(device-info|wld|i1905d|gl-mesh|running|pid|exit_code)\"' | head -40", t=30)[0])

print("\n== [2] kill OLD daemons by explicit pid (pkill is missing on this busybox) ==")
for p in OLD_PIDS:
    alive = R("kill -0 %s 2>/dev/null && echo alive || echo gone" % p, t=10)[0].strip()
    if "alive" in alive:
        R("kill %s 2>/dev/null" % p, t=10)
        print("  killed %s (was: %s)" % (p, alive))
    else:
        print("  %s already gone" % p)
time.sleep(12)

print("\n== [3] registry + daemons after kill ==")
print(R("ubus call service list 2>/dev/null | awk '/\"gl-mesh\"/{f=1} f{print} f&&/^\\t\\},?/ && ++c==1{exit}' | grep -aE '\"(device-info|wld|i1905d|gl-mesh|running|pid)\"' | head -32", t=30)[0])
psout = R("ps|grep -aE 'run-(wld|i1905d|glmesh|amxrt)|boot_(wld|i1905d|glmesh)|island/usr/bin/amxrt'|grep -av awk|grep -av grep", t=25)[0]
print(psout)

ok = False
for i in range(5):
    time.sleep(10)
    out = R("ubus call service list 2>/dev/null | awk '/\"gl-mesh\"/{f=1} f{print} f&&/^\\t\\},?/ && ++c==1{exit}'", t=30)[0]
    r4 = out.count('"running": true'); f4 = out.count('"running": false')
    print("  t+%ds running x%d (false x%d)" % ((i+1)*10, r4, f4))
    if r4 >= 4 and f4 == 0:
        ok = True
        print(out)
        break

print("\n== [4] daemons now ==")
print(R("ps|grep -aE 'run-(wld|i1905d|glmesh|amxrt)|boot_(wld|i1905d|glmesh)|island/usr/bin/amxrt'|grep -av awk|grep -av grep", t=25)[0])
print("guard:", R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])
print("\nDONE-RECOVER all4=%s (if yes, run the handshake: kill the NEW wld eco eco-pid -> respawn -> Initialized event -> flip)" % ok)
b.close()
