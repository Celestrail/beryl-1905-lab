"""Pin Beryl's exact model + GL firmware version, then locate the official GL.iNet MT3000 download."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] exact model + GL firmware version ==")
print(bsh("echo '--- gl-inet device ---'; cat /etc/glinet/DeviceInfo 2>/dev/null | head; "
          "echo '--- version files ---'; for f in /etc/glinet/version /etc/version /etc/glinet/fw_version /tmp/glinet/version; do "
          "  echo \"[$f]\"; cat $f 2>/dev/null; done; "
          "echo '--- opkg gl base ---'; opkg list-installed 2>/dev/null | grep -aiE 'glinet|gl-base|amx-base|gl-sdk' | head; "
          "echo '--- hardware model ---'; cat /sys/devices/soc0/serial_number 2>/dev/null; "
          "grep -aiE 'machine|board' /proc/device-tree/compatible 2>/dev/null; cat /proc/device-tree/model 2>/dev/null"))

print("== [2] where GL stores pre-provisioned nodes / onboarding allowlist (the real gate source) ==")
print(bsh("echo '--- glinet dir ---'; ls -la /etc/glinet/ 2>/dev/null | head -30; "
          "echo '--- any json/db with mac/node/preconfig ---'; "
          "find /etc/glinet /etc/amx /var/lib -maxdepth 2 -iname '*.json' 2>/dev/null | head -20; "
          "grep -rliE 'preconfig|factory_mac|direct_candidat|node_add|allow' /etc/glinet 2>/dev/null | head; "
          "echo '--- gl-mesh uci full ---'; uci show gl-mesh 2>/dev/null; "
          "echo '--- gl-mesh data dir ---'; ls -la /etc/amx/wld/ /etc/amx/modules/ 2>/dev/null | head -30"))
b.close()
print("DONE")
