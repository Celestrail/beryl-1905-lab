"""DEFINITIVE 195 adoption check (bounded ~2.5 min, reconnect-safe, read-only).
gl-mesh just stabilized; verify 195 is now a STABLE GL node (what the web shows online).
[1] gl-mesh crash-free over window (bad-arg delta + last crash time)
[2] GL topology: is e0:1f:2b a node? (get_topology full)
[3] gl-mesh log: 'add nodes success' / on_pairing / PRECONFIG since last clean restart
[4] 195 fronthaul .85: associated to any Beryl BSS (iw station on ra0/rax0/rax3)?
[5] open controller Agents + 195 station entry (clean?)
[6] 195's own OOB view: root_info (does 195 see Beryl as root?) + workMode
Verdict: ADOPTED-HOLDING / ADOPTED-FLAPPING / NOT-A-GL-NODE"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def batch(cmds, t=40):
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

def badarg():
    return int(batch({"b": "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"}).get("b", 0) or 0)

print("== [1] gl-mesh crash-free window ==")
b0 = badarg()
last_crash = batch({"lc": "grep -a 'bad argument #2' /var/log/gl-mesh 2>/dev/null | tail -1"}).get("lc", "")
print("bad-arg count:", b0, "| last crash line:", last_crash[:140])

print("\n== [2] GL topology (is 195 a node?) ==")
topo = batch({"t": "ubus call gl-mesh get_topology 2>/dev/null"}).get("t", "")
print(topo[:1200] if topo else "(get_topology empty)")
node195 = "e0:1f:2b" in topo or "E0:1F:2B" in topo.upper()
print(">>> 195 IS a GL topology node:", node195)

print("\n== [3] gl-mesh adoption lines since restart ==")
add = batch({"a": "grep -aiE 'add nodes|on_pairing|PRECONFIG-CANDIDATE|adding agent' /var/log/gl-mesh 2>/dev/null | tail -8"}).get("a", "")
print(add or "(no add-node / pairing lines yet)")

print("\n== [4] 195 fronthaul .85 association ==")
assoc = False
for rf in ("ra0", "rax0", "rax3"):
    st = batch({"s": "iw dev %s station dump 2>/dev/null | grep -aB2 -A6 'MAC_26'" % rf}).get("s", "")
    if st:
        assoc = True
        print("### %s: 195 fronthaul ASSOCIATED:\n%s" % (rf, st[:300]))
print(">>> 195 fronthaul associated to a Beryl BSS:", assoc)

print("\n== [5] open controller + 195 station ==")
ag = batch({"ag": "timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | head -c 300"}).get("ag", "")
print(ag)
print(batch({"db": "grep -aiE 'e0:1f:2b' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | tail -5"}).get("db", ""))

print("\n== [6] 195 OOB self-view ==")
try:
    import requests, urllib3
    urllib3.disable_warnings()
    UA = {"User-Agent": "Dalvik/2.1.0"}
    j = requests.get("https://192.168.18.1/login_app.cgi?chk", verify=False, timeout=8, headers=UA).json()
    print("195 chk: onboard=%s gwstatus=%s gwready=%s" % (j.get("onboard"), j.get("gwstatus"), j.get("gwready")))
except Exception as e:
    print("18.1 unreachable:", str(e)[:60])

# stability tail: confirm no new crash + topology still present
time.sleep(90)
b1 = badarg()
topo2 = batch({"t": "ubus call gl-mesh get_topology 2>/dev/null"}).get("t", "")
still = "e0:1f:2b" in topo2 or "E0:1F:2B" in topo2.upper()
print("\n== STABILITY (90s) ==")
print("bad-arg %d -> %d : %s" % (b0, b1, "STABLE" if b0 == b1 else "CRASHED +(%d)" % (b1 - b0)))
print("195 still a GL node:", still)

print("\n== VERDICT ==")
if node195 and b0 == b1 and still:
    print("ADOPTED-HOLDING: 195 is a stable GL node; web should show Node_b3:81 ONLINE.")
elif node195 and (b0 != b1 or not still):
    print("ADOPTED-FLAPPING: 195 is a GL node but dropping (gl-mesh crash or topology timeout).")
elif b0 == b1:
    print("NOT-A-GL-NODE: gl-mesh stable but 195 not in topology - fronthail/WSC handoff still incomplete.")
else:
    print("gl-mesh CRASHING AGAIN - re-block 195; this is the broker.lua vendor wall.")
print("DONE")

