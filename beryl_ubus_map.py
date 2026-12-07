import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run(
    "echo '######## gl-mesh ubus method map ########'; "
    "ubus call gl-mesh 2>&1 | head -100; "
    "echo '######## i1905d ubus method map ########'; "
    "ubus call i1905d 2>&1 | head -50; "
    "echo '######## gl-mesh onbd/search-related methods ########'; "
    "ubus call gl-mesh 2>&1 | grep -iE 'onb|search|scan|wps|trigger|start|join' | head -20",
    timeout=40)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:300])
b.close()
print("DONE")
