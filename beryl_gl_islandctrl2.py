"""beryl_gl_islandctrl2.py - READ-ONLY. Finish island-controller recon cleanly.
No controller stop/start, no 195 change.
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
I = "/opt/mtkmesh/island"

def R(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else "")

LD = "export LD_LIBRARY_PATH=" + I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"
ODL = I + "/opt/prplmesh/config/controller/odl/"
CONFC = I + "/opt/prplmesh/config/beerocks_controller.conf"

print("== [1] island controller ABI (ldd w/ island LD) ==")
print(R(LD + "; ldd " + I + "/opt/prplmesh/bin/beerocks_controller 2>&1 | head -28"))

print("\n== [2] island controller conf: ODL dir / PRPLMESH_DIR / UDS ==")
print(R("grep -aiE 'odl|PRPLMESH|uds|port|dir' " + CONFC + " 2>/dev/null | head -25"))
print("does island conf point at island ODL dir? files present:")
print(R("ls " + ODL + " | head; echo '---'; test -f " + CONFC + " && echo CONFC-EXISTS || echo CONFC-MISSING"))

print("\n== [3] native controller conf ODL dir (contrast) ==")
print(R("grep -aiE 'odl|PRPLMESH|uds|port|dir' /opt/prplmesh/config/beerocks_controller.conf 2>/dev/null | head -25"))
print(R("ls /opt/prplmesh/config/controller/odl/ 2>/dev/null | head; echo ---WiFiController-in-native---; "
        "grep -rln 'WiFiController' /opt/prplmesh/config 2>/dev/null | head"))

print("\n== [4] native controller ODL-load lines in log ==")
print(R("grep -aiE 'odl|X_PRPLWARE|register|dm_ext' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | head -20"))

print("\n== [5] island ODL proxy-object alias (the X_PRPLWARE-COM_WiFiController mapping) ==")
print(R("grep -h 'proxy-object' " + ODL + "*.odl 2>/dev/null | head"))
print(R("grep -h 'WiFiController' " + ODL + "*.odl 2>/dev/null | head -5"))

print("\n== [6] duplicate boot_* instances (dedupe input) ==")
for pat in ("boot_glmesh", "boot_i1905d", "boot_wld", "run-devinfo", "amx-cli"):
    out = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    print(pat + ": " + out.strip())

print("\n== [7] native controller state ==")
print(R("/opt/prplmesh/bin/beerocks_cli -c status 2>&1 | head -14"))

print("\n== [8] crash guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); "
        "cat /proc/loadavg; free | head -2 | cut -c1-56"))
print("\nDONE-ISLANDCTRL2")
b.close()
