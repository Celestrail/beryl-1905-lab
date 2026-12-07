"""Robust Beryl health + 195 stabilization snapshot. Fresh SSH conn per batch.
[0] reachability + uptime (did it just reboot? how long up?)
[1] gl-mesh crash-loop rate: count 'bad argument #2' / restart lines over a 60s window
[2] i1905d + gl-mesh + beerocks process liveness
[3] current 195 i1905 RX rate (is it searching now? stopped?)
[4] open controller agent count + any 195 station
[5] verdict: stable / crash-looping; what to do next
All read-only, reconnect-safe."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def batch(cmds, t=40):
    """Run a list of commands in ONE fresh SSH conn; return dict of outputs."""
    out = {}
    try:
        b = BerylSSH()
        for name in cmds:
            rc, o, e = b.run(cmds[name], timeout=t)
            out[name] = (o or "").strip()
        b.close()
    except Exception as ex:
        out.setdefault("_ssh", "(conn failed: %s)" % str(ex)[:60])
    return out

print("== [0] reachability + uptime ==")
d = batch({"up": "uptime; echo '---'; cat /proc/uptime",
           "host": "cat /etc/hostname 2>/dev/null; date"}, t=30)
print("ssh:", d.get("_ssh", "OK"))
print(d.get("up", "")[:200])

print("\n== [1] gl-mesh crash-loop rate (60s window) ==")
d = batch({"g0": "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null",
           "r0": "grep -ac 'gl-mesh version: 1.0.1' /var/log/gl-mesh 2>/dev/null",
           "cr": "grep -a 'bad argument #2' /var/log/gl-mesh 2>/dev/null | tail -2"})
b0 = d.get("g0", "0"); r0 = d.get("r0", "0")
time.sleep(60)
d = batch({"g1": "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null",
           "r1": "grep -ac 'gl-mesh version: 1.0.1' /var/log/gl-mesh 2>/dev/null",
           "last": "tail -3 /var/log/gl-mesh 2>/dev/null | grep -aviE 'CALL|RETURN|wait' | head -3"})
b1 = d.get("g1", "0"); r1 = d.get("r1", "0")
print("bad-arg crash lines: %s -> %s over 60s  (%s)" % (b0, b1,
      "STABLE" if b0 == b1 else "CRASH-LOOPING (+%s)" % (int(b1) - int(b0))))
print("restart markers   : %s -> %s over 60s  (%s)" % (r0, r1,
      "STABLE" if r0 == r1 else "RESTART-LOOPING"))
print("last gl-mesh line :", d.get("last", "")[:200])

print("\n== [2] process liveness ==")
d = batch({"ps": "ps -A 2>/dev/null | grep -aE 'gl-mesh|i1905d|beerocks_controller|dropbear' | grep -av grep | awk '{print $1\" \"$NF}' | head -8"})
print(d.get("ps", "(empty)"))

print("\n== [3] 195 i1905 RX rate (is it searching now?) ==")
d = batch({"m": "wc -l < /var/log/i1905d.log 2>/dev/null"})
mk = d.get("m", "0")
time.sleep(25)
d = batch({"r": "awk 'NR>+%s' /var/log/i1905d.log 2>/dev/null | grep -a 'e0:1f:2b' | tail -4" % mk,
           "n": "awk 'NR>+%s' /var/log/i1905d.log 2>/dev/null | grep -ac 'e0:1f:2b'" % mk})
print("195 i1905 lines in last 25s:", d.get("n", "0"))
print(d.get("r", "(none - 195 not currently i1905-active)")[:300])

print("\n== [4] open controller + 195 station ==")
d = batch({"ag": "timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | head -c 300"})
print(d.get("ag", ""))

print("\n== [5] VERDICT ==")
looping = (b1 != b0)
if not looping:
    print("gl-mesh STABLE (no new crashes in 60s). 195's i1905 activity has lapsed "
          "(OOB onboarding window closed again). Next: re-open 195's joiner window and "
          "complete the fronthaul association so it holds ONLINE.")
else:
    print("gl-mesh STILL CRASH-LOOPING -> root cause of online->offline. Must fix the "
          "broker.lua ffi.copy crash before 195 can hold.")
print("DONE")
