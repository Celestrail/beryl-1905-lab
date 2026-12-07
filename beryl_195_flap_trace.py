"""195 'online->offline' flap: pin WHAT dropped it. Read-only.
[1] gl-mesh log deltas: add nodes success / remove / disconnect / on_pairing (whole log + rotated)
[2] prplmesh controller: agent flap (Agents 2->1?) + controller log disconnect lines
[3] i1905d: any disconnect / 195 stop frames + current eth1 neighbour state
[4] 195 fronthaul (.85): is it associated to ANY Beryl BSS (bh-6Q1Nep3K0A / Jim)? station dump
[5] open controller agent list now (macs + state)
[6] 195 OOB ?chk now (gwstatus / workMode / is it still searching)"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [1] gl-mesh: add / remove / disconnect / pairing (all logs) ==")
print(bsh("grep -ahaiE 'add nodes|adding agent|PRECONFIG-CANDIDATE|remove|disconnect|on_pairing|e0:1f:2b|agent' /var/log/gl-mesh /tmp/log/gl-mesh.00* 2>/dev/null | grep -aviE 'CALL|RETURN|wait|query firmware|dm:object' | tail -40"))

print("\n== [2] prplmesh agent flap + controller disconnect ==")
print("-- current agents --")
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | head -c 400"))
print("-- controller log: disconnect / agent lost / station --")
print(bsh("grep -aiE 'disconnect|agent lost|Failed to get station|not found in|AgentConnected|AgentDisconnected' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | tail -20"))

print("\n== [3] i1905d disconnect / neighbour state ==")
print("-- recent i1905d lines mentioning e0:1f:2b (any type, last 15) --")
print(bsh("grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | tail -15"))
print("-- eth1 neighbours now --")
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aA5 'eth1' | head -8"))

print("\n== [4] 195 fronthaul .85 association on Beryl ==")
for rf in ("ra0", "rax0", "rax3"):
    st = bsh("iw dev %s station dump 2>/dev/null | grep -aB1 -A5 'MAC_26'" % rf, t=20)
    if st:
        print("### %s: ASSOCIATED" % rf); print(st[:300])
    else:
        print("### %s: (no .85 station)" % rf)
print("-- Beryl's backhaul BSSes (what .85 should join) --")
print(bsh("iw dev rax3 scan 2>/dev/null | grep -aiB1 -A2 'bh-6Q1Nep3K0A\\|Jim' | head -12"))

print("\n== [5] open controller agent detail ==")
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c agents 2>&1 | head -30"))
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c show_agents 2>&1 | head -30"))

print("\n== [6] 195 OOB now ==")
try:
    import requests, urllib3
    urllib3.disable_warnings()
    for ip in ("192.168.18.1",):
        try:
            r = requests.get("https://%s/login_app.cgi?chk" % ip, verify=False, timeout=8,
                             headers={"User-Agent": "Dalvik/2.1.0"})
            j = r.json()
            print("%s chk: onboard=%s gwstatus=%s gwready=%s" % (ip, j.get("onboard"), j.get("gwstatus"), j.get("gwready")))
            try:
                print("   workMode:", r2.text[:120] if (r2:=requests.get("https://%s/whw_beacon_mode_app_status_web_app.cgi?getWorkMode" % ip, verify=False, timeout=8)) else "?")
            except Exception:
                pass
        except Exception as e:
            print("%s unreachable: %s" % (ip, str(e)[:50]))
except Exception as e:
    print("195 web probe ERR", str(e)[:80])

b.close()
print("\nDONE")

