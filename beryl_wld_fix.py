"""Fix the root cause of onbd_scan_status=failed: the repeating wld 'restore backhaul BSS access
failed: iwpriv rax3 set AccessPolicy failed: -1'. Enumerate radios, repro the iwpriv call,
read wld logs + wireless config, look for a uci knob to disable backhaul-BSS restore."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()

rc, out, _ = b.run(
    "echo '== wireless devices =='; iw dev 2>/dev/null; "
    "echo '== ra3 ifconfig =='; ifconfig rax3 2>/dev/null | head -5; "
    "echo '== repro iwpriv AccessPolicy =='; iwpriv rax3 2>/dev/null | head; "
    "iwpriv rax3 set AccessPolicy deny 2>&1 | head -3; "
    "echo '== wld logs =='; ls /var/log/ | grep -i wld; tail -n 20 /var/log/wld* 2>/dev/null; "
    "echo '== wireless uci (ra3 / backhaul section) =='; "
    "uci show wireless 2>/dev/null | grep -iE 'ra3|backhaul|accesspolicy|bss' | head -20; "
    "echo '== gl-mesh init: backhaul BSS restore code =='; "
    "grep -anE 'AccessPolicy|backhaul BSS|restore' /etc/init.d/gl-mesh 2>/dev/null | head; "
    "grep -ran 'restore backhaul' /usr/lib/lua 2>/dev/null | head -3",
    timeout=45)
print(out)
b.close()
print("DONE")
