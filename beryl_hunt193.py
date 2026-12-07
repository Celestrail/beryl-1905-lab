"""Patient monitor for 193 after reset: find its v4 address, radios, clients, and confirm LAN join vs BSGS re-provision."""
import os, sys, time, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=35):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:180])
    print()
    return out

# 1) GL.iNet DHCP lease file + 193 MAC lease (bounded, no recursive grep)
run("leases",
    "ls -1 /etc/dnsmasq.leases 2>/dev/null; "
    "cat /etc/dnsmasq.leases 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b'; echo ---")

# 2) ping a small set of candidate v4 addresses for 193 (it took a fresh lease)
run("candidates",
    "for ip in 192.168.8.193 192.168.8.195 192.168.8.196 192.168.8.197 192.168.8.198 192.168.8.199 192.168.8.200; do "
    "  if ping -c1 -W1 $ip >/dev/null 2>&1; then echo \"LIVE $ip\"; fi; done; echo done")

# 3) GL client table (authoritative v4 + MAC association) - bounded
run("clients",
    "ubus call gl-mesh topology 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b|193|195' | head -40")

b.close()
