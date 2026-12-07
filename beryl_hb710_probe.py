"""Direct probe for HB710 (MAC_04, last known 192.168.8.142)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("ping -c 2 -W 1 192.168.8.142 2>&1 | tail -3", timeout=20)
print("==== ping 192.168.8.142 ====")
print(out.strip() or "(no output)")
rc, out, err = b.run("ip neigh | grep -i 20:e1:5d || echo 'no neigh'", timeout=15)
print("==== neigh 20:e1:5d ====")
print(out.strip())
rc, out, err = b.run("logread -e 0 | grep -i '20:e1:5d' | tail -5", timeout=20)
print("==== any logread 20:e1:5d ====")
print(out.strip() or "(none)")
rc, out, err = b.run("tail -80 /var/log/i1905d.log | grep -oE '(src|dst): [0-9a-f]{2}(:[0-9a-f]{2}){5}' | sort -u", timeout=20)
print("==== distinct 1905 MACs in i1905d tail-80 ====")
print(out.strip() or "(no 1905 traffic at all)")
b.close()
print("DONE")

