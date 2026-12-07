"""beryl_gl_joinwindow.py - controlled 195 join window on the open-base GL stack.
  reversible nft dump/unblock/reblock, crash guard (auto re-block on new bad-arg).
 [0] baseline (badarg, block present, dump the exact gl_195block table to /tmp for re-block)
 [1] unblock 195
 [2] watch 15s ticks: crash guard, i1905d RX for 195, open-controller agent lines
 [3] gl-mesh adoption lines + initialized + get_topology
 [4] 195 OOB workmode (18.1, best-effort)
 [5] close window: re-block unless adoption succeeded AND no crash
 [6] health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

DUMP = "/tmp/gl_195block.nft"
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

def g1(pat, f="/var/log/gl-mesh"):
    return R("grep -ac '%s' %s 2>/dev/null" % (pat, f), t=30)[0].strip()

print("== [0] baseline ==")
ba0 = g1("bad argument #2")
blk = R("nft list tables 2>/dev/null | grep -ac gl_195block", t=30)[0].strip()
print("badarg0=", ba0, "gl_195block-present=", blk)
print("dump rules:", R("nft list table inet gl_195block > %s 2>/dev/null; wc -l < %s" % (DUMP, DUMP), t=30)[0].strip())
print("rx195-0=", g1("e0:1f:2b", "/var/log/i1905d.log"),
      "| open-ctrl-agents-0=", g1("Agents connected", "/tmp/beerocks/logs/beerocks_controller.log"))
if blk == "0":
    print("ALREADY-UNBLOCKED (no gl_195block table); skipping unblock step")

print("\n== [1] unblock 195 (reversible: %s) ==" % DUMP)
print(R("nft delete table inet gl_195block 2>&1; echo now-blocked=$(nft list tables | grep -ac gl_195block)", t=30)[0])

crashed = False
rx0 = g1("e0:1f:2b", "/var/log/i1905d.log")
print("\n== [2] watch 15s x 12 (crash-guard) ==")
for i in range(12):
    time.sleep(15)
    ba = g1("bad argument #2")
    rx = g1("e0:1f:2b", "/var/log/i1905d.log")
    ag = g1("Agents connected", "/tmp/beerocks/logs/beerocks_controller.log")
    print("t+%2d  badarg=%s  rx195=%s  open-agents=%s" % ((i+1)*15, ba, rx, ag))
    if ba not in (ba0, "0"):
        print(">>> CRASH-GUARD TRIPPED (badarg %s -> %s) - re-blocking now" % (ba0, ba))
        crashed = True
        break

print("\n== [3] gl-mesh adoption state ==")
print(R("grep -aE 'add_node|add nodes|onboard|AGENT-SYNC|agent-sync|initialized|X_PRPLWARE-COM_Agent|topology' "
        "/var/log/gl-mesh | tail -22", t=60)[0])
st = R("ubus call gl-mesh status 2>/dev/null", t=40)[0]
print("initialized:", "true" if '"initialized": true' in st else "false",
      "| onbd:", [l for l in st.splitlines() if 'onbd' in l or 'code' in l][:2])
print("topology:", R("ubus call gl-mesh get_topology 2>&1 | head -20", t=40)[0][:600])

print("\n== [4] 195 OOB workmode @18.1 (best-effort) ==")
try:
    sys.path.insert(0, os.getcwd())
    from nokia_beacon2 import Beacon2
    w = Beacon2("192.168.18.1", "admin", "__PSK_CANDIDATE__")
    print("oob-login:", w.login())
    if w.login():
        r = w.s.get(w.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=12)
        print("workMode:", r.text.split("\r\n\r\n",1)[-1][:160])
except Exception as ex:
    print("OOB read failed (non-fatal):", str(ex)[:90])

print("\n== [5] close window ==")
topo = R("ubus call gl-mesh get_topology 2>&1", t=30)[0]
adopted = ("Command failed" not in topo) and ('"nodes"' in topo or "mac" in topo.lower())
print("topo-ok:", topo.strip().replace("\n", " ")[:160])
if crashed or not adopted:
    print("re-blocking (crashed=%s adopted=%s)" % (crashed, adopted))
    print(R("nft -f %s 2>&1 | head -4; echo now-blocked=$(nft list tables | grep -ac gl_195block)" % DUMP, t=40)[0])
else:
    print("adoption SUCCEEDED - leaving 195 UNBLOCKED (verify stability next)")

print("\n== [6] health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); cat /proc/loadavg; "
        "free | head -2 | cut -c1-56", t=40)[0])
print("\nDONE-JOINWINDOW (rx195>0 + open-agents up + gl-mesh add-nodes/initialized = 195 adopted; else re-blocked+stable)")
b.close()

