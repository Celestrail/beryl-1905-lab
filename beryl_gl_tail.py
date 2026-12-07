"""beryl_gl_tail.py - READ-ONLY. Raw tail of gl-mesh + i1905d logs; where is gl-mesh parked?"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])

print("\n== [1] gl-mesh log tail (last 25 lines, raw) ==")
print(R("tail -25 /var/log/gl-mesh", t=20)[0])

print("\n== [2] i1905d log tail (last 12) ==")
print(R("tail -12 /var/log/i1905d.log 2>/dev/null || tail -12 /var/log/gl-i1905d 2>/dev/null || echo 'no i19 log found'; ls /var/log/ | grep -ai 'i19\\|mesh'", t=20)[0])

print("\n== [3] gl-mesh log: total lines + last 5 timestamps ==")
print(R("wc -l /var/log/gl-mesh; echo ---; tail -5 /var/log/gl-mesh | cut -c1-160", t=20)[0])

print("\n== [4] gl-mesh status ==")
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized\\|code\\|remain'", t=20)[0])

print("\n== [5] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=20)[0])
print("\nDONE-TAIL (gl-mesh parking spot identified)")
b.close()
