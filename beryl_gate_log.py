"""Read-only: what did the gate actually say during the failed scans?
Plus full gl-mesh UCI config and the onboarding-policy stores.
This answers whether 'enabled:false' preconfig is the gate or a red herring."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] gl-mesh log: gate/scan/blocked/candidate lines ==")
print(bsh("grep -aiE 'blocked|candidate|preconfig|direct_|scan|onboard' /var/log/gl-mesh 2>/dev/null | tail -60"))

print("\n== [2] gl-mesh log: last 80 lines (context of failure) ==")
print(bsh("tail -80 /var/log/gl-mesh 2>/dev/null"))

print("\n== [3] full /etc/config/gl-mesh ==")
print(bsh("cat /etc/config/gl-mesh 2>/dev/null | head -120"))

print("\n== [4] onboarding-policy UCI ==")
print(bsh("uci show 2>/dev/null | grep -iE 'onboarding_policy|onb_policy' | head -20"))
print(bsh("ls /etc/config/ 2>/dev/null | grep -iE 'onb|mesh|policy' | head"))

print("\n== [5] i1905d log: RX of spoofed frames + any response ==")
print(bsh("grep -aiE 'RX|SEARCH|candidate|auth|reject|fail' /var/log/i1905d.log 2>/dev/null | tail -40"))

b.close()
print("\nDONE")
