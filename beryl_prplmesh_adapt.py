"""Adapt the installed prplmesh-stock to Beryl (MT7981) and bring it up as controller.
[1] read: init script, config templates, apk file list, Beryl hostapd socket names
[2] adapt config: AP control sockets -> Beryl's /var/run/hostapd/{global,wlan0,wlan1,rax3},
    role=controller, fronthaul disabled for now; keep 195 joiner path open
[3] start via init; verify procs + beerocks_cli status; health check (keep Beryl calm)
Small ops only; 195 stays AP_Bridge."""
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

print("== [1] current state ==")
print("apk file list (key paths):")
print(q("grep -aE 'bin/|conf|init.d|lib/' /lib/apk/packages/prplmesh-stock.list 2>/dev/null | head -30") or "(no list)")
print("\ninit script (first 60 lines):")
print(q("head -60 /etc/init.d/prplmesh") or "?")
print("\ncontroller conf:")
print(q("cat /etc/prplmesh/beerocks_controller.conf 2>/dev/null | head -60") or "(none)")
print("\nagent conf:")
print(q("cat /etc/prplmesh/beerocks_agent.conf 2>/dev/null | head -40") or "(none)")
print("\nUCI /etc/config/prplmesh:")
print(q("cat /etc/config/prplmesh 2>/dev/null | head -40") or "(none)")
print("apk-new conf:")
print(q("cat /etc/config/prplmesh.apk-new 2>/dev/null | head -20") or "(none)")
print("\nBeryl hostapd sockets:", q("ls /var/run/hostapd/ 2>/dev/null") or "(none)")
print("i1905d present?", q("ls /usr/sbin/i1905d 2>/dev/null || echo absent") or "?")
print("\n== [2] probe: does init script do a socket preflight that blocks start? ==")
print(q("grep -anE 'wl[01]|ap_control|socket|preflight|precheck|return|exit' /etc/init.d/prplmesh 2>/dev/null | head -25") or "(grep empty)")
