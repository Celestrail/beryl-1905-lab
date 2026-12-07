"""beryl_gl_rejoin.py - RE-CONNECT + observe post-reset 195 join (Beryl currently UNBLOCKED, dump at /tmp/gl_195block.nft).
 Reconnect-safe (fresh paramiko per batch). 195 just factory-reset -> should be join-capable.
 [0] Beryl reachable? re-block state? badarg? (baseline 0)
 [1] 195 back? (ping 8.195 / 18.1 from PC) + Beryl side: i1905d RX e0:1f:2b, last i1905d lines,
     gl-mesh adoption lines, get_topology, gl-mesh web node
 [2] open-controller agents
 [3] if NOT adopted yet: extend watch 2 min, crash-guard (re-block on new badarg)
 [4] close/keep + health
"""
import os, sys, time, subprocess
sys.path.insert(0, os.getcwd())

DUMP = "/tmp/gl_195block.nft"

def ssh_run(cmd, t=90):
    """fresh connection per call (reconnect-safe)."""
    from beryl_ssh import BerylSSH
    s = BerylSSH()
    rc, o, e = s.run(cmd, timeout=t)
    s.close()
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] Beryl reachable + guard state ==")
try:
    print(ssh_run("echo up=$(cut -d' ' -f1 /proc/uptime); echo blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block); "
                  "echo badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); "
                  "echo gl=$(ps|grep -ac boot_glmesh) i19=$(ps|grep -ac boot_i1905d) wld=$(ps|grep -ac boot_wld)", t=60)[0])
except Exception as ex:
    print("BERYL UNREACHABLE (SSH):", str(ex)[:120])
    print("(195 may still be rebooting/churning - wait, then re-run)")
    sys.exit(0)

print("\n== [1] 195 side + Beryl adoption snapshot ==")
back = None
for cand in ("192.168.8.195", "192.168.18.1"):
    p = subprocess.run("ping -n 1 -w 1500 " + cand, shell=True, capture_output=True, text=True, timeout=25)
    if "TTL" in p.stdout:
        back = cand
        break
print("195 back at:", back or "NONE")
print("RX e0:1f:2b count:", ssh_run("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip())
print("--last i1905d lines--")
print(ssh_run("tail -10 /var/log/i1905d.log", t=30)[0])
print("--gl-mesh adoption--")
print(ssh_run("grep -aE 'add_node|add nodes|onboard|Agent.Info|initialized|topology|notify_topology' /var/log/gl-mesh | tail -10", t=40)[0])
print("topology:", ssh_run("ubus call gl-mesh get_topology 2>&1", t=40)[0][:500])
print("open-ctrl agents:", ssh_run("grep -ac 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log", t=30)[0].strip())

print("\n== [2] if not adopted, extend watch 2 min (crash-guard) ==")
ba0 = ssh_run("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
rx0 = ssh_run("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
crashed = False
adopted = False
for i in range(8):
    time.sleep(15)
    ba = ssh_run("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
    rx = ssh_run("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip()
    ag = ssh_run("grep -ac 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log", t=30)[0].strip()
    topo = ssh_run("ubus call gl-mesh get_topology 2>&1", t=40)[0]
    has = "e0:1f:2b" in topo and "Command failed" not in topo
    adopted = adopted or has
    print("t+%2d rx=%s(open-agents=%s) badarg=%s topo-has-195=%s" % ((i+1)*15, rx, ag, ba, has))
    if ba not in (ba0, "0"):
        crashed = True
        print(">>> CRASH-GUARD: badarg %s->%s, re-blocking now" % (ba0, ba))
        break
print("--195 RX lines--")
print(ssh_run("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -12", t=30)[0])
print("--gl-mesh tail--")
print(ssh_run("tail -12 /var/log/gl-mesh", t=30)[0])

print("\n== [3] close/keep ==")
if crashed or not adopted:
    print("re-blocking (crashed=%s adopted=%s)" % (crashed, adopted))
    print(ssh_run("nft -f " + DUMP + "; echo now-blocked=$(nft list tables|grep -ac gl_195block)", t=40)[0])
else:
    print("ADOPTED - leaving unblocked; verify >5min stability next")
print("\n== [4] health ==")
print(ssh_run("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
              "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=30)[0])
print("\nDONE-REJOIN (rx195>0 + topology-has-195 + initialized = 195 joined; else re-blocked + 195 state)")
