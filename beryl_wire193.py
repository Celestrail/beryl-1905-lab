"""Re-measure 193 wire presence on Beryl after physical yellow reset. Bounded, 195 stable check."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:150])
    print()
    return out

# 193 physical MAC on br-lan? any v4 lease now?
run("neigh", "ip -o neigh 2>/dev/null | grep -iE 'MAC_17|MAC_24'")
run("dhcp", "logread 2>/dev/null | grep -iE 'dnsmasq-dhcp' | grep -iE 'ac:8f:a9' | tail -8")
# agent count + 195 stability + internet
run("agents", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE 'Agents connected.: [0-9]+'")
run("d2_195", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/Device\\[2\\]/{f=1} f{print} /Device\\[3\\]/{f=0}' | grep -c 'CLIENT\\['")
run("regress", "ping -c1 -W1 192.168.8.195 >/dev/null 2>&1 && echo 195-OK || echo 195-x; ping -c1 -W2 1.1.1.1 >/dev/null 2>&1 && echo INET-OK || echo INET-X")

# has 193 come up with mgmt now (maybe took a fresh lease address)?
run("mgmt_sweep",
    "for o in $(seq 2 254); do ip=192.168.8.$o; "
    "timeout 0.5 bash -c 'echo > /dev/tcp/$ip/443' 2>/dev/null && echo \"443-OPEN $ip\"; done; echo done")

b.close()

