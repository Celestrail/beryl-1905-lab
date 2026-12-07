"""Dig Beryl's i1905d/prplMesh config: role for 193 vs 195, any vendor/Nokia code, 1905 onboarding mechanism.
Grounds the 'Beryl announces root-as-nokia code, snatches 193' hypothesis."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()

def run(label, cmd, timeout=25):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip() or "(empty)")
    print()
    return out

# 1) prplmesh role/agent config: how Beryl declares itself (GW/controller) and per-agent 1905 role
run("prplmesh role uci", "uci show prplmesh | grep -iE 'role|gateway|agent|controller|mode|onboard|security|pin|code|1905|ieee' | head -40")

# 2) i1905d / mpc on-device config
run("i1905d config files", "ls -1 /etc/config/ 2>/dev/null | grep -iE 'i1905|mpc|mesh|ieee'; "
    "for f in /etc/config/i1905* /etc/config/mpc* /etc/config/gl-mesh; do [ -f \"$f\" ] && { echo '--- $f ---'; cat \"$f\"; }; done | head -120")

# 3) Any 'nokia' / 'bsgs' / vendor code strings in prplmesh assets
run("nokia/bsgs/vendor refs", "grep -rilnE 'nokia|bsgs|alcl|bsgscode|meshcode|networkcode' /opt/prplmesh /etc/config /usr/lib/lua 2>/dev/null | head -20")

# 4) prplmesh_cli help: is there a 'security'/'pin'/'onboard'/'role'/'force_root' command?
run("prplmesh_cli help", "/opt/prplmesh/bin/prplmesh_cli -c help 2>&1 | head -60")

# 5) recent i1905d log specifically about 193 vs 195 re-parent / root negotiation
run("i1905d log 193/195", "logread 2>/dev/null | grep -iE 'i1905d|mpc|1905' | grep -iE 'ac:8f:a9|e0:1f:2b|root|gw|re.?parent|snatch|topo' | tail -20")

b.close()
print("DONE")
