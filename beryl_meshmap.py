"""Read-only: map Beryl's EasyMesh onboarding stack and where the code is stored."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa: E402

b = BerylSSH()
cmds = {
    "procs": "ps wwww 2>/dev/null | grep -Ei 'mesh|1905|prpl|i1905|ubusd|hostapd|wpa_supp' | grep -v grep",
    "ubus_modules": "ubus list 2>/dev/null | grep -i mesh; echo '---all ubus---'; ubus list 2>/dev/null | tr ' ' '\\n' | head -80",
    "ubus_m": "ubus call mesh 2>/dev/null | head -40",
    "onbd_code": "grep -rlEi 'onbd|onboard|easymesh|1905|ALCL|mesh_code|onboarding' /etc/config /etc 2>/dev/null | head -30",
    "config_mesh": "cat /etc/config/mesh 2>/dev/null; echo '---network---'; grep -rlEi 'mesh|1905' /etc/config 2>/dev/null",
    "find_bins": "ls -la /usr/bin/ | grep -Ei 'mesh|1905|prpl' 2>/dev/null; echo '---sbin---'; ls /usr/sbin 2>/dev/null | grep -Ei 'mesh|1905'",
    "find_libs": "find / -maxdepth 5 -name '*1905*' -o -name '*prplmesh*' -o -name '*meshd*' 2>/dev/null | head -30",
    "find_strings": "for f in $(find /usr /lib /root -maxdepth 3 -type f -name 'ubus' -o -name 'meshd' -o -name 'prplmesh*' 2>/dev/null); do echo \"== $f\"; strings \"$f\" 2>/dev/null | grep -Ei 'onbd|onboard_code|easymesh|ALCL|1905' | head; done",
}
for name, cmd in cmds.items():
    rc, out, err = b.run(cmd)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out[:3000])
    if err.strip():
        print("ERR:", err[:400])
    print()

b.close()
