"""PIN the HB710 flap: (1) associate/disassociate timeline on its 1905 MACs, (2) is it now on a
DIFFERENT IP than .142 (Deco can re-address), (3) current neigh/dhcp for ANY e1:5d MAC,
(4) is Beryl actually broadcasting EasyMesh right now (its own VENDOR/TOPOLOGY TX to mcast)."""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

# 1) association timeline for ANY e1:5d MAC (20/22 variants)
rc, out, err = b.run("grep -aE 'e1:5d' /var/log/i1905d.log | grep -aiE 'TOPOLOGY_DISCOVERY|TOPOLOGY_RESPONSE|DISCOVERY|UNASSOC|ASSOC|LEAVE|join|leave' | tail -25", timeout=20)
print("==== HB710 1905 association timeline (last 25) ====")
print(out.strip() or "(none)")

# 2) ALL DHCP events for any e1:5d MAC (catch a re-address)
rc, out, err = b.run("logread -e 0 | grep -iE 'e1:5d' | grep -i dhcp | tail -10", timeout=20)
print("\n==== DHCP for any e1:5d MAC (re-address check) ====")
print(out.strip() or "(none)")

# 3) current neighbor for any e1:5d
rc, out, err = b.run("ip neigh | grep -i 'e1:5d' || echo 'NONE'", timeout=15)
print("\n==== current neighbors (e1:5d) ====")
print(out.strip())

# 4) is Beryl broadcasting its own EasyMesh (TX to mcast MAC_03)?
rc, out, err = b.run("tail -30 /var/log/i1905d.log | grep -a 'MAC_03' | grep -a 'TX src: 94:83' | tail -6", timeout=15)
print("\n==== Beryl EasyMesh broadcasts (TX to mcast) ====")
print(out.strip() or "(Beryl NOT broadcasting EasyMesh to the control group - onboarding window closed)")

# 5) i1905d agent+controller liveness + onboarding flag
rc, out, err = b.run("uci get prplmesh.config.onboarding; uci get gl-mesh.@base[0].onboard 2>/dev/null; /opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -iE 'Agents connected|Controller\"'", timeout=25)
print("\n==== Beryl controller/onboarding flags ====")
print(out.strip() or "(none)")
b.close()
print("DONE")

