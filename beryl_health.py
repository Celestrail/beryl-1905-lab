"""Post gl-mesh-restart health check: 195 radios + client count intact? 193 still bare? internet ok?"""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(l,c,t=25):
    rc,out,err=b.run(c,timeout=t)
    print("==== %s ====" % l); print(out.strip()[:900] or "(empty)"); print()

run("195 radios + clients on Beryl",
    "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | awk '/e0:1f:2b/{f=1} f{print} f&&/Device\\[3/{exit}' | head -20")
run("193 block (expect bare)", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A3 'ac:8f:a9'")
run("Beryl internet", "ping -c1 -W1 8.8.8.8 >/dev/null 2>&1 && echo INET-OK || echo INET-DEAD")
run("agents total", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE '\"Agents connected\": [0-9]+'")
b.close()
print("DONE")
