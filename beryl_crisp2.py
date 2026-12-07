"""Crisp post-cycle read: is HB710 back online (neigh/dhcp/1905 activity since 21:00)?
Did Beryl issue ANY autoconfig to e1:5d in the last 5 min? What are HB710's latest i1905d lines?"""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("ip neigh | grep -iE 'e1:5d' || echo 'NO e1:5d NEIGH'", timeout=15)
print("==== e1:5d neighbors ====")
print(out.strip())
rc, out, err = b.run("logread -e 0 | grep -i 'e1:5d' | grep -i dhcp | tail -4", timeout=20)
print("==== e1:5d dhcp (recent) ====")
print(out.strip() or "(none)")
rc, out, err = b.run("tail -60 /var/log/i1905d.log | grep -a 'e1:5d' | tail -12", timeout=20)
print("==== i1905d last-60-lines e1:5d ====")
print(out.strip() or "(no e1:5d traffic in last 60 lines - node quiet/offline)")
rc, out, err = b.run("grep -ac 'AP_AUTOCONFIGURATION' /var/log/i1905d.log; grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -ac 'e1:5d' || echo 0", timeout=15)
print("autoconfig total / to-e1:5d:", out.strip().replace("\n"," "))
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -c 'e1:5d' || echo 0", timeout=30)
print("conn_map e1:5d lines:", out.strip())
b.close()
print("DONE")
