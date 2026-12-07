"""Adapt prplmesh-stock to Beryl (MT7981): enable UCI + controller-only start, calm.
[1] uci: enabled=1, management_mode=Multi-AP-Controller (preflight skips agent sockets),
     keep Beryl's UCI ssid/passphrase; commit
[2] socket compat symlinks (wl0-ap0->wlan0, wl1-ap0->rax3) so agent-mode preflight would
     also pass later (harmless now)
[3] start prplmesh; poll 30s; beerocks_cli status; log tail; Beryl health
[4] leave system calm; i1905d rip is the NEXT step (from island), not today"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=90, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(8)

print("== [1] UCI adapt ==")
print(q("uci set prplmesh.config.enabled=1; "
        "uci set prplmesh.config.management_mode=Multi-AP-Controller; "
        "uci commit prplmesh; "
        "uci show prplmesh | grep -aE 'enabled|management_mode|onboarding|operational|ssid' | head -8", t=60)[:400])

print("\n== [2] hostapd socket compat symlinks ==")
print(q("ln -sf /var/run/hostapd/wlan0 /var/run/hostapd/wl0-ap0; "
        "ln -sf /var/run/hostapd/rax3 /var/run/hostapd/wl1-ap0; "
        "ls -la /var/run/hostapd/ | grep -aE 'wl[01]-ap0|wlan0|rax3'", t=60)[:300])

print("\n== [3] start controller (calm) ==")
print(q("/etc/init.d/prplmesh stop 2>/dev/null; sleep 2; /etc/init.d/prplmesh start 2>&1 | head -4; echo started", t=90)[:300])
time.sleep(12)
procs = q("ps | grep -aE 'beerocks|ieee1905' | grep -av grep | head -8")
print("procs:", procs or "(none)")
for i in range(4):
    time.sleep(12)
    st = q("/opt/prplmesh/bin/beerocks_cli -c status 2>&1 | head -25", t=45)
    if st and "CONNFAIL" not in st and "no such" not in st.lower():
        break
print("beerocks_cli status:\n", (st or "(still none)")[:1200])
print("\nlogs:", q("tail -12 /tmp/prplmesh*.log 2>/dev/null; tail -8 /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null")[:600])

print("\n== [4] Beryl health (must stay calm) ==")
print(q("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; df -h /tmp | tail -1; "
        "ps | grep -ac beerocks")[:300])
print("\nDONE-ADAPT (next: rip i1905d + gl-mesh UI from island into /opt/mtkmesh island prefix, LD-isolated, start, then 195 adopt)")
