"""beryl_gl_ctrlswitch.py - ONE controlled, reversible operation.
Goal: register the legacy X_PRPLWARE-COM_* objects that gl-mesh (island Lua) subscribes to,
by staging ONLY the island ODL files that reference WiFiController into the native ODL dir
and restarting the native prplmesh. Plus a clean dedupe of duplicate GL daemons.
Reversible: staged ODLs ledgered, auto-rolled-back on failure. 195 stays L2-blocked.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

IODL = "/opt/mtkmesh/island/opt/prplmesh/config/controller/odl"
NODL = "/opt/prplmesh/config/controller/odl"
LEDGER = "/opt/mtkmesh/pkg/.odl_added"

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

def pids(pat):
    # bracket trick: never match our own shell's argv
    br = pat[0] + "[" + pat[1] + "]" + pat[2:]
    out, _ = R("ps | grep '%s' | grep -av grep | awk '{print $1}' | tr '\\n' ' '" % br, t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] 195-block + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); cat /proc/loadavg")[0])
print("uci prplmesh:", R("uci show prplmesh 2>/dev/null | head -12")[0])

print("\n== [1] dedupe boot_* to single instances (bracket-grep safe) ==")
for pat in ("boot_glmesh", "boot_i1905d", "boot_wld"):
    ps_ = pids(pat)
    extra = ps_[1:]
    print(pat, "pids=", ps_, "killing=", extra)
    for pid in extra:
        R("kill -9 " + pid + " 2>/dev/null", t=20)
time.sleep(2)
# relaunch any slot that's now empty
for pat, lr in (("boot_glmesh","run-glmesh.sh"),("boot_i1905d","run-i1905d.sh"),("boot_wld","run-wld.sh")):
    if not pids(pat):
        R("setsid sh /opt/mtkmesh/" + lr + " >>/var/log/gl-" + lr + ".log 2>&1 </dev/null & sleep 3", t=30)
        print("relaunched", lr)
time.sleep(5)
print("post-dedupe:", {k: pids(k) for k in ("boot_glmesh","boot_i1905d","boot_wld")})

print("\n== [2] STAGE island ODL files referencing WiFiController -> native ODL dir ==")
out,_ = R("rm -f " + LEDGER + "; mkdir -p " + NODL + "; "
          "for f in $(grep -rl 'WiFiController' " + IODL + " 2>/dev/null); do b=$(basename $f); "
          "if [ ! -e " + NODL + "/$b ]; then cp -a $f " + NODL + "/$b && echo $b >> " + LEDGER + " && echo 'stage $b'; else echo 'exists $b'; fi; done; "
          "echo staged=$(cat " + LEDGER + " 2>/dev/null | tr '\\n' ' ')", t=60)
print(out)

print("\n== [3] restart native prplmesh (controller) + wait for COM objects ==")
print(R("/etc/init.d/prplmesh restart 2>&1 | head -6; echo restart-rc=$?", t=90)[0])
com_now = "0"
for _ in range(12):
    time.sleep(5)
    out,_ = R("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=30)
    com_now = out.strip()
    if com_now not in ("0",""):
        break
print("X_PRPLWARE-COM objects after wait:", com_now)

print("\n== [4] verify ==")
print(R("echo COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
        "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
        "ctrl=$(ps|grep -c beerocks_controller) i19=$(ps|grep -ac boot_i1905d) gl=$(ps|grep -ac boot_glmesh); "
        "echo ---init---; ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|remain|code' | head -6; "
        "echo ---odl-log---; grep -aiE 'odl|import|parse|unknown' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | tail -8")[0])

ctrl_ok, _ = R("ps | grep -c beerocks_controller", t=30)
if com_now.strip() in ("0","") or ctrl_ok.strip() == "0":
    print("\n== [5] ROLLBACK staged ODL + controller restart ==")
    print(R("while read -r f; do rm -f " + NODL + "/$f && echo 'rm $f'; done < " + LEDGER + " 2>/dev/null; "
            "rm -f " + LEDGER + "; /etc/init.d/prplmesh restart 2>&1 | head -4; echo rolled-back", t=90)[0])
else:
    print("\n== [5] OK - COM alias registered, no rollback ==")

print("\n== [6] crash guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); cat /proc/loadavg; free | head -2 | cut -c1-56")[0])
print("\nDONE-CTRLSWITCH")
b.close()
