"""beryl_gl_islandctrl.py - READ-ONLY recon: can the island beerocks_controller host the
X_PRPLWARE-COM_WiFiController ODL object here? (no controller stop/start this turn, no 195 change)
 [1] island controller ODL: which file defines X_PRPLWARE-COM_WiFiController, its object block + %config
 [2] native prplmesh config tree: ODL files present? WiFiController absent there? (confirm)
 [3] island controller ABI: ldd with island LD path - any missing lib on open base?
 [4] island vs native controller conf: UDS port, ODL dir, PRPLMESH_DIR expectations
 [5] native controller current state + UDS occupancy (so we know what to stop before the switch)
 [6] duplicate boot_* instance inventory (pid list per launcher) - dedupe input for next apply
 [7] crash guard + health snapshot (195 still blocked, badarg baseline)
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(c, t=90):
    rc, out, err = b.run(c, timeout=t)
    return out + (("|ERR:"+err if err.strip() else ""))

I="/opt/mtkmesh/island"
print("== [1] island controller ODL: WiFiController definition ==")
print(run("grep -ln 'WiFiController' %s/opt/prplmesh/config/controller/odl/*.odl 2>/dev/null" % I))
print(run("grep -h -B2 -A6 'X_PRPLWARE-COM_WiFiController' %s/opt/prplmesh/config/controller/odl/*.odl 2>/dev/null | head -40" % I))
print("island ODL %config blocks:")
print(run("grep -h -A8 '^%config' %s/opt/prplmesh/config/controller/odl/*.odl 2>/dev/null | head -30" % I))

print("\n== [2] native prplmesh config tree ==")
print(run("find /opt/prplmesh -maxdepth 4 | head -40"))
print("native ODL files:")
print(run("find /opt/prplmesh -name '*.odl' 2>/dev/null | head -20"))
print("WiFiController in native tree?")
print(run("grep -rln 'WiFiController' /opt/prplmesh 2>/dev/null | head -5; echo done-grep"))

print("\n== [3] island controller ABI check (ldd w/ island LD) ==")
print(run("export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib; "
          "ldd %s/opt/prplmesh/bin/beerocks_controller 2>&1 | head -30" % (I,I,I,I)))
print("controller conf ODL refs:")
print(run("grep -aiE 'odl|PRPLMESH|uds|port' %s/opt/prplmesh/config/beerocks_controller.conf 2>/dev/null | head -20" % I))

print("\n== [4] native controller conf ==")
print(run("ls /opt/prplmesh/config/ 2>/dev/null; echo ---; "
          "grep -aiE 'odl|PRPLMESH|uds|port' /opt/prplmesh/config/beerocks_controller.conf 2>/dev/null | head -20"))
print("ODL dirs (native):")
print(run("ls /opt/prplmesh/config/controller/odl/ 2>/dev/null; echo ---agent---; ls /opt/prplmesh/config/agent/odl/ 2>/dev/null"))

print("\n== [5] native controller state + UDS ==")
print(run("/opt/prplmesh/bin/beerocks_cli -c status 2>&1 | head -12"))
print("beerocks UDS files:")
print(run("ls -la /tmp/beerocks/ 2>/dev/null; ls -la /opt/prplmesh/config/ 2>/dev/null | head -8"))
print("controller ODL load lines in log:")
print(run("grep -aiE 'odl|object|register|COM' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | head -20"))

print("\n== [6] duplicate boot_* instances (dedupe input) ==")
for pat in ("boot_glmesh","boot_i1905d","boot_wld","run-devinfo","amx-cli"):
    print(pat+":", run("ps | grep '%s' | grep -av grep | awk '{print $1}' | tr '\\n' ' '" % pat, t=30).strip())

print("\n== [7] crash guard + health ==")
print(run("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
          "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); "
          "cat /proc/loadavg; free | head -2 | cut -c1-56"))
print("\nDONE-ISLANDCTRL (WiFiController ODL file + ABI clean + conf/UDS facts = next: one controlled controller switch)")
b.close()
