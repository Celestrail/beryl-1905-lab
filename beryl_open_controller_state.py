"""PATH A step 1 (read-only): query the OPEN controller's live onboarding state via
the on-box CLIs, and confirm what the open stack is doing on the radios. Then find
195's joiner-flip writer. No mutations.
[1] beerocks_cli / prplmesh_cli: controller status, agent list, onboarding, connected agents
[2] open controller AMX object state (AgentConnected events, agent info)
[3] beerocks onboarding logs (accepting? why no agent seen?)
[4] 195: re-probe its workmode/onboard writer surface (the joiner flip)"""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] open controller status via CLIs ==")
print("### beerocks_cli -h (find subcommands)")
print(bsh("timeout 15 /opt/prplmesh/bin/beerocks_cli -h 2>&1 | head -30"))
print("### prplmesh_cli -h")
print(bsh("timeout 15 /opt/prplmesh/bin/prplmesh_cli -h 2>&1 | head -20"))
print("-- try common status queries --")
for q in ("status", "controller_status", "agent_status", "agents", "onboarding", "topology"):
    r = bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c %s 2>&1 | head -20" % q, t=20)
    if r and "Error" not in r and "Unknown" not in r:
        print("### prplmesh_cli -c %s:" % q)
        print(r[:1200])
for q in ("controller status", "agents", "onboarding"):
    r = bsh("timeout 10 /opt/prplmesh/bin/beerocks_cli %s 2>&1 | head -12" % q, t=20)
    if r and "Error" not in r:
        print("### beerocks_cli '%s':" % q)
        print(r[:600])

print("\n== [2] open controller AMX object state ==")
print(bsh("ubus -v call 'X_PRPLWARE-COM_Controller' get_status 2>&1 | head -30"))
print(bsh("ubus call 'X_PRPLWARE-COM_Controller' get_status 2>&1 | head -30"))
print("-- controller agent-connected / current agents --")
print(bsh("ubus call 'X_PRPLWARE-COM_Controller.AgentConnectedEvent' get 2>&1 | head -20"))
print(bsh("ubus list 2>/dev/null | grep -a 'AgentConnected\\|Agent.Info.Fronthaul\\|Agent.WPS' | head"))

print("\n== [3] open controller onboarding logs ==")
print(bsh("ls /tmp/beerocks/logs/ 2>/dev/null | head; echo --; tail -20 /tmp/beerocks/logs/beerocks_controller*.log 2>/dev/null | grep -aiE 'onboard|agent|join|assoc|accept|search' | tail -15"))

print("\n== [4] 195 joiner-flip writer surface ==")
print("-- 195 zerotouch / workmode CGIs present? --")
for cgi in ("whw_zerotouchonb_status_app.cgi", "whw_beacon_mode_app.cgi",
            "whw_zerotouchonb_app.cgi", "whw_mesh_status_app.cgi"):
    r = bsh("timeout 8 curl -sk -o /dev/null -w '%%{http_code}' 'https://192.168.8.195/%s' 2>/dev/null; echo" % cgi, t=15)
    print("  %-34s -> %s" % (cgi, r))
print("-- 195 current workmode (getWorkMode) --")
print(bsh("timeout 8 curl -sk 'https://192.168.8.195/whw_beacon_mode_app_status_web_app.cgi?getWorkMode' 2>/dev/null | head -c 400; echo"))

b.close()
print("\nDONE")
