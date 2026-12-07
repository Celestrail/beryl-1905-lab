"""Find GL's ONBOARDING_POLICY writer (the true whitelist) + where it persists, and read prplmesh ODL.
Targets the readable source modules + ODL + /etc/acl, not the compiled gate."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] onboarding_policy / direct_candidate / preconfig in the READABLE GL sources ==")
print(bsh("grep -anE 'onboarding_policy|ONBOARDING_POLICY|direct_candidat|preconfig|precfg|factory_mac|node_add' "
          "/usr/local/lib/lua/5.4/gl/mesh/controller.lua /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua "
          "/usr/local/lib/lua/5.4/gl/mesh/utils-vendor.lua /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null | head -40", t=40))

print("== [2] does the policy persist to uci / json / proc? (concrete storage) ==")
print(bsh("echo '--- uci: onboarding / policy keys anywhere ---'; "
          "uci show 2>/dev/null | grep -aiE 'onboarding|policy|precfg|direct_cand' | head; "
          "echo '--- /etc/acl/admin/prplmesh.json ---'; cat /etc/acl/admin/prplmesh.json 2>/dev/null | head -40; "
          "echo '--- prplmesh ODL: association/onboarding objects ---'; "
          "ls /opt/prplmesh/config/controller/odl/ 2>/dev/null; "
          "grep -rlaiE 'onboard|associat|wsc|candidate' /opt/prplmesh/config/ 2>/dev/null | head", t=40))

print("== [3] how the RUNNING controller exposes onboarding-policy writes (ubus/amx surface) ==")
print(bsh("echo '--- gl-mesh ubus methods (list) ---'; ubus -s /var/run/ubus/ubus.sock call gl-mesh 2>&1 | head -3; "
          "echo '--- amx/onbd ubus objects ---'; ubus list 2>/dev/null | grep -aiE 'onb|mesh|wps|1905|preconfig|policy' | head; "
          "echo '--- i1905d ubus objects ---'; ubus list 2>/dev/null | grep -aiE 'i1905|prpl|X_PRPL' | head; "
          "echo '--- /opt/prplmesh controller service running? ---'; ps -ww | grep -aiE '[b]eerocks|[p]rplmesh|[i]ee1905|[i]1905d' | head", t=40))

print("== [4] features.lua: is ONBOARDING_POLICY a uci/features flag I can set? ==")
print(bsh("echo '--- features source (compiled? show magic) ---'; head -c 4 /usr/local/lib/lua/5.4/gl/mesh/features.lua | od -An -c | head -1; "
          "echo '--- uci gl-mesh: any policy/onboard knob ---'; uci show gl-mesh 2>/dev/null; "
          "echo '--- gl-cloud / onboarding-policy files on disk ---'; find /etc /var -iname '*onboard*' -o -iname '*precfg*' 2>/dev/null | grep -av log | head", t=40))

b.close()
print("DONE")
