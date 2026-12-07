"""Decisive recon: is the RUNTIME broker.lua / mesh_core.lua text or bytecode, where is gl-mesh's cwd,
how does it deploy files/, can a patch persist? 195 is L2-blocked so gl-mesh should run stable.
[0] full init.d/gl-mesh (launch line, cwd, unpack step)
[1] find every broker.lua / mesh_core.lua + the 'files/mesh_shared' & 'files/common' trees on disk
[2] classify each candidate: first-16 hex + Lua magic (1b4c7561 or 18Lua54) = bytecode, else text
[3] start gl-mesh (blocked trigger absent), find PID via /proc (ps broken), readlink cwd,
    list the runtime files/ tree
[4] read runtime broker.lua + mesh_core.lua crash lines (131/147 and 490) - text or bytecode?
[5] stability guard: bad-arg count + gl-mesh up; re-block if it moves
No config change; service-only start (reversible)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def bsh1(cmd, t=60):
    for k in range(3):
        try:
            b = BerylSSH(); rc, o, e = b.run(cmd, timeout=t); b.close()
            return (o or "").strip()
        except Exception:
            time.sleep(2)
    return "(ssh x3)"

def badarg():
    return int(bsh1("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or 0)

print("== [0] full init.d/gl-mesh ==")
print(bsh1("cat /etc/init.d/gl-mesh 2>/dev/null"))

print("\n== [1] all broker.lua / mesh_core.lua + files/ trees ==")
print(bsh1("find /usr /etc /root /tmp /var -xdev \\( -name 'broker.lua' -o -name 'mesh_core.lua' \\) 2>/dev/null; "
           "echo '--- files/mesh_shared dirs ---'; find /usr /etc /root /tmp /var -xdev -type d -name 'mesh_shared' 2>/dev/null; "
           "find /usr /etc /root /tmp /var -xdev -type d -path '*files/common' 2>/dev/null"))

print("\n== [2] classify on-disk candidates (hex head + magic) ==")
print(bsh1("for f in $(find /usr /etc /root /tmp /var -xdev -name 'broker.lua' 2>/dev/null); do echo \"## $f\"; xxd \"$f\" | head -1; strings \"$f\" 2>/dev/null | head -3; echo; done"))

print("\n== [3] start gl-mesh + find runtime cwd ==")
print("start:", bsh1("/etc/init.d/gl-mesh start 2>&1 | head -3", t=90))
time.sleep(8)
# find PID via /proc (ps -A broken on this box)
pidout = bsh1("for p in /proc/[0-9]*; do c=$(tr -d '\\0' < $p/cmdline 2>/dev/null); case \"$c\" in *gl-mesh*|*eco*) echo \"$p :: $c\";; esac; done | head -8")
print("gl-mesh/eco procs:\n" + (pidout or "(none found in /proc)"))
cwd = bsh1("for p in /proc/[0-9]*; do c=$(tr -d '\\0' < $p/cmdline 2>/dev/null); case \"$c\" in *gl-mesh*) readlink $p/cwd;; esac; done | sort -u | head -4")
print("runtime cwd(s):", cwd or "(none)")
# also the .eco main
print("cwd listing of files/:", bsh1("d=$(for p in /proc/[0-9]*; do c=$(tr -d '\\0' < $p/cmdline 2>/dev/null); case \"$c\" in *gl-mesh*) readlink $p/cwd;; esac; done | sort -u | head -1); echo CWD=$d; ls -la $d/files/mesh_shared/ 2>/dev/null | head; echo '--- common ---'; ls -la $d/files/common/ 2>/dev/null | head")

print("\n== [4] runtime crash lines ==")
print(bsh1("d=$(for p in /proc/[0-9]*; do c=$(tr -d '\\0' < $p/cmdline 2>/dev/null); case \"$c\" in *gl-mesh*) readlink $p/cwd;; esac; done | sort -u | head -1); "
          "echo \"### broker.lua hex head + 131-150\"; xxd $d/files/mesh_shared/broker.lua | head -1; sed -n '128,152p' $d/files/mesh_shared/broker.lua 2>/dev/null; "
          "echo '### mesh_core.lua hex head + 485-495'; xxd $d/files/common/mesh_core.lua | head -1; sed -n '485,495p' $d/files/common/mesh_core.lua 2>/dev/null"))

print("\n== [5] stability guard ==")
ba = badarg()
print("crash count:", ba, "| gl-mesh up:", "gl-mesh" in bsh1("ubus list 2>/dev/null"))
time.sleep(20)
ba2 = badarg()
print("after 20s:", ba2, "->", "STABLE" if ba2 == ba else "CRASHING (re-block + stop)")
if ba2 > ba:
    print(bsh1("/etc/init.d/gl-mesh stop 2>/dev/null; echo stopped"))
print("DONE-RECON2")
