"""Read the REAL onboarding-controller logic (plain Lua source) to find the keypair + 'info' origin
   and the embedded gl.mesh.preconfig backing. Decisive for option 1.
 [1] source vs bytecode check on the gl/mesh files
 [2] onbd_controller.lua FULL source
 [3] the preconfig module it requires + its backing
 [4] /proc/gl-black_white_list full
 [5] all UCI configs: any onbd/preconfig/allowed/factory/pubkey option
 [6] native + lfactory: path/option literals they read (uci get/set, /etc, /data, /tmp)
"""
import os, sys
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] source or bytecode? ==")
print(bsh("for f in onbd_controller controller core mesh_preconfig; do "
          "printf '%s: ' $f; head -c 8 /usr/local/lib/lua/5.4/gl/mesh/$f.lua 2>/dev/null | od -An -tx1 | tr -d '\\n'; echo; done; "
          "printf 'mesh_preconfig.lua: '; head -c 8 /usr/local/lib/lua/5.4/gl/mesh_preconfig.lua | od -An -tx1 | tr -d '\\n'; echo; "
          "echo '--- first 3 lines onbd_controller ---'; head -3 /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua", t=40))

print("== [2] onbd_controller.lua FULL source ==")
src = bsh("cat /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua", t=40)
open(os.path.join(os.getcwd(), "onbd_controller.lua"), "w", encoding="utf-8").write(src)
print("saved onbd_controller.lua (%d bytes)" % len(src))
# print the interesting functions
for marker in ("cntr_add_node","cntr_verify_agent","cntr_init","cntr_broadcast_pubkey",
               "direct_candidate_allowed","allowed_factory","preconfig","gen_x25519","pubkey","pending_scan"):
    idx = 0
    hits = 0
    while True:
        i = src.find(marker, idx)
        if i < 0: break
        hits += 1
        if hits <= 3:
            print("   ...%s... : %s" % (marker, src[max(0,i-60):i+90].replace("\n"," | ")))
        idx = i + 1
    print("   [%s x%d]" % (marker, hits))

print("== [3] which preconfig module + its backing ==")
print(bsh("grep -raoE \"require *['\"][^'\"]*preconfig[^'\"]*['\"]\" /usr/local/lib/lua/5.4/gl/ 2>/dev/null | sort -u; "
          "echo '--- find any preconfig file on disk ---'; find /usr /lib /etc /data -iname '*preconfig*' 2>/dev/null; "
          "echo '--- controller.lua preconfig/pubkey lines ---'; grep -anE 'preconfig|allowed_factory|direct_candidate|pubkey|cntr_' /usr/local/lib/lua/5.4/gl/mesh/controller.lua 2>/dev/null | head -25", t=50))

print("== [4] /proc/gl-black_white_list full ==")
print(bsh("ls -la /proc/gl-black_white_list/ 2>/dev/null; echo '--- mesh_node ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null; "
          "echo '--- control ---'; cat /proc/gl-black_white_list/control 2>/dev/null; echo '--- all entries ---'; "
          "for f in /proc/gl-black_white_list/*; do [ -f \"$f\" ] && echo \"== $f ==\" && head -c 400 \"$f\" && echo; done", t=40))

print("== [5] all UCI: onbd/preconfig/factory/pubkey options ==")
print(bsh("uci show 2>/dev/null | grep -aiE 'preconfig|allowed|factory_mac|pubkey|privkey|whitelist|onbd|adopt' | head -30; "
          "echo '--- configs that mention mesh/preconfig ---'; for c in $(uci -q get @ 2>/dev/null; ls /etc/config 2>/dev/null); do :; done; "
          "grep -rslaiE 'preconfig|allowed_factory|direct_candidate' /etc/config 2>/dev/null | head", t=50))

print("== [6] native/lfactory path + uci literals ==")
print(bsh("for s in /usr/sbin/gl-mesh /usr/sbin/i1905d /usr/local/lib/lua/5.4/lfactory.so /usr/local/lib/lua/5.4/gl/mesh/i1905c.so /usr/local/lib/lua/5.4/gl/mesh/crypt.so; do "
          "echo \"--- $(basename $s) ---\"; strings \"$s\" 2>/dev/null | grep -aE '^/etc|^/data|^/tmp|uci |black_white|mesh_node|preconfig|allowed_factory|cntr_' | sort -u | head -12; done", t=60))
b.close()
print("DONE")
