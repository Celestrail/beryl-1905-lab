"""Find the cleanest ADOPTION patch lever: does GL mesh onboarding gate on a UCI/config allow-list
(direct_candidate_allowed / preconfig / joiner-mac) that we can just SET? If yes -> minimal reversible
patch. Also clean the partial .bin and note it for the option-3 subagent."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def q(cmd, t=60):
    rc,out,err = b.run(cmd, timeout=t); return (out or "").strip()

print("== gl-mesh UCI (full) - look for allow-list/preconfig/joiner-mac fields ==")
print(q("cat /etc/config/gl-mesh 2>/dev/null"))
print("\n== onbd-related UCI namespaces ==")
print(q("uci show gl-mesh 2>/dev/null | head -40"))
print("gl-client / gl-black_white_list (candidate gate candidates):")
print(q("echo '--- gl_black_white_list ---'; cat /etc/config/gl-black_white_list 2>/dev/null; "
        "echo '--- gl-client ---'; cat /etc/config/gl-client 2>/dev/null | head -30"))

print("\n== what does onbd read for candidate gating? (strings in onbd.lua: preconfig/allow/whitelist/candidate) ==")
print(q("strings /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | grep -aiE 'preconfig|preconfig_mac|allow|whitelist|white_list|candidate|factory|gl_client|gl_black|joiner|direct_cand' | sort -u | head -40"))

print("\n== search gl-mesh lua set of files for 'direct_candidate_allowed' definition site ==")
print(q("for f in /usr/local/lib/lua/5.4/gl/mesh/*.lua; do n=$(strings \"$f\" 2>/dev/null | grep -aic 'direct_candidate_allowed'); [ \"$n\" -gt 0 ] && echo \"$n $(basename $f)\"; done"))

print("\n== is there an onbd preconfig/allow-mac on-disk store? ==")
print(q("ls -la /etc/gl-mesh* /var/lib/gl-mesh* /etc/glinet/mesh* 2>/dev/null; find /etc /var -xdev -iname '*gl*mesh*' 2>/dev/null | head; find /etc /var -xdev -iname '*preconfig*' -o -iname '*onbd*' 2>/dev/null | grep -vi opkg | head"))

# clean partial bin if created
print("\n== workspace bin cleanup ==")
p = os.path.join(os.getcwd(), "mt3000-op-4.11.2-op25_beta1-1207-1124-1795510802.bin")
if os.path.exists(p):
    sz = os.path.getsize(p)
    print("partial bin exists: %.1f MB -> leaving for subagent analysis (official factory image)" % (sz/1e6))
    print("size:", sz, "bytes")
else:
    print("no partial bin in workspace (attachment stays in session; subagent can use its reference)")
b.close()
print("DONE")
