"""Find the BSGS security/handshake state between 193 and Beryl.
The 0b:01:97 (97:01:0b) vendor OUI = BSGS/BSWS. 193's frames already name Beryl's MAC.
If onboarding is waiting on a BSGS security assoc / PIN / PSK, THIS is 'the code'."""
import sys, os, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(l, c, t=30):
    rc, out, err = b.run(c, timeout=t)
    print("==== %s ====" % l)
    print(out.strip()[:1600] or "(empty)")
    print()

run("i1905d BSGS/vendor/security/pin lines (all)",
    "grep -aiE 'bsgs|0b0197|97:01:0b|bsws|vendor|security|assoc|pin|psk|prekey|pairing|ieee1905.*security' /var/log/i1905d.log 2>/dev/null | tail -25")

run("i1905d lines mentioning 193 (any type)",
    "grep -ai 'MAC_17' /var/log/i1905d.log 2>/dev/null | tail -15")

# is i1905d even running BSGS? check its config for bsgs/prekey
run("i1905d config bsgs/prekey/security fields",
    "grep -aiE 'bsgs|prekey|psk|security|assoc|pin' /etc/config/i1905d* /etc/config/gl-mesh* /opt/prplmesh/config/controller/* 2>/dev/null | grep -viE 'ssid|wep' | head -20")

# GL side: is there a 'new_join_confirmed' or security confirm for 193?
run("gl-mesh new_join / security uci",
    "uci show gl-mesh 2>/dev/null | grep -iE 'join|security|pin|prekey|confirm|onboard' | head")
b.close()
print("DONE")

