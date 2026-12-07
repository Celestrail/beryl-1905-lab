"""Reversible: back up Beryl mesh config, enable the onboarding controller, verify.

Safeguards:
  - .bak copies of gl-mesh + prplmesh UCI before any change (instant revert).
  - steering stays passive; wired_backhaul stays 0.
  - after restart, read-only checks that the Nokia pair (193/195) is still alive.
Nothing here writes to the Nokia.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def show(name, cmd, to=30):
    rc, out, err = b.run(cmd, timeout=to)
    print("==== %s (rc=%d) ====" % (name, rc))
    if out.strip():
        print(out[:2500])
    if err.strip():
        print("ERR:", err[:300])
    print()

show("backup",
     "cp -a /etc/config/gl-mesh /etc/config/gl-mesh.bak.$(date +%s 2>/dev/null || echo 1) ; "
     "cp -a /etc/config/prplmesh /etc/config/prplmesh.bak ; ls -la /etc/config/*.bak* 2>/dev/null")
show("before", "uci show gl-mesh; echo ---PRPL---; uci show prplmesh | grep -E 'onboarding|operational|enable'")

# Enable the controller + onboarding listener (reversible; steering stays passive)
show("enable",
     "uci set gl-mesh.@base[0].enabled=1; "
     "uci set gl-mesh.@base[0].onboard=1; "
     "uci set prplmesh.config.onboarding=1; "
     "uci set prplmesh.config.operational=1; "
     "uci commit gl-mesh; uci commit prplmesh; "
     "/etc/init.d/gl-mesh restart; sleep 3; echo restarted")

show("after_procs", "ps wwww 2>/dev/null | grep -Ei 'i1905d|wld|gl-mesh' | grep -v grep")
show("after_uci", "uci show gl-mesh | grep -E 'enabled|onboard'; uci show prplmesh | grep -E 'onboarding|operational'")

# Read-only survival checks for the two Nokias (do NOT touch them)
show("nokia_alive",
     "ping -c1 -W1 192.168.8.193 >/dev/null 2>&1 && echo 193 ALIVE || echo 193 NO-REPLY; "
     "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195 ALIVE || echo 195 NO-REPLY")
show("beryl_internet", "ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo BERYL-INTERNET-OK || echo BERYL-NO-INET")

b.close()
