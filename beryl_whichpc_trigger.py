"""(1) Which beacon does the PC (192.168.8.227) hang off?  (2) Can Beryl trigger 193 onboarding remotely?
   All bounded, read-only.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s (rc=%d) ====" % (name, rc))
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:200])
    print()
    return out

# The PC is the host we SSH from. Its MAC is whatever owns 192.168.8.227 on Beryl.
# Find 227's MAC, then see which device (Beryl direct cable, or a beacon VAP) owns it.
run("pc_mac", "ip -o neigh 2>/dev/null | grep '192.168.8.227'; echo ---")
run("pc_in_beacon_vap",
    "cm=$(/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null); "
    "echo \"$cm\" | grep -iE 'DESKTOP|PC|227' ; echo '--- (empty = PC not under a beacon VAP)')")

# Is the PC behind a beacon? its gateway / which interface. Check Beryl's client table for 227's MAC.
run("pc_client_entry",
    "ubus call gl-mesh topology 2>/dev/null | grep -iE '50:56:bf|__PC_NAME__|227' ; echo '--- '")

# Now: can we remotely trigger Beryl's 1905/EasyMesh onboarding to adopt 193?
# Enumerate live gl-mesh + i1905d ubus methods (surface changed since last probe).
run("ubus_objs", "ubus list 2>/dev/null | grep -iE 'gl-mesh|i1905|1905|mesh'")
run("gl_mesh_methods", "ubus call gl-mesh 2>&1 | head -40")
run("i1905d_methods", "ubus call i1905d 2>&1 | head -40")

# onbd scan status + the rotating GL code (is the onboarding window currently open?)
run("onbd_state", "ubus call gl-mesh status 2>/dev/null | grep -iE 'onbd|onboard|code|remain|scan' ; echo ---")

b.close()

