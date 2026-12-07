"""Option-1 target: find the controller X25519 keypair store + what 'info' is.
 [1] lua/luac disassembler available on Beryl? (to read onbd_controller bytecode)
 [2] disassemble onbd_controller.lua -> cntr_add_node + keypair/pubkey origin (if luac present)
 [3] keypair-store hunt: all .so + native strings for preconfig/cntr/keypair/mesh_key/black_white
 [4] on-disk key candidates: /data, /etc (non-cert), /tmp, /etc/amx ODL for a mesh/controller key object
 [5] gl-mesh UCI: ALL base options (full dump, unfiltered)
 [6] gl-mesh-old-ip-guard binary (the procfs black_white_list backer): its string literals
"""
import os, sys
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] disassembler availability ==")
print(bsh("for x in luac luac5.4 lua lua5.4 lua5.4-5.4 eco; do printf '%s: ' $x; command -v $x || echo '(missing)'; done; "
          "echo '--- eco -h / version ---'; /usr/bin/eco -v 2>&1 | head -3; /usr/bin/eco -h 2>&1 | head -6; "
          "echo '--- any lua toolchain under /usr ---'; find /usr -iname 'lua*' -type f 2>/dev/null | head", t=50))

print("== [2] disassemble onbd_controller (if tooling) ==")
print(bsh("if command -v luac >/dev/null 2>&1; then echo '-- luac -l onbd_controller --'; "
          "luac -l -p /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>&1 | head -80; "
          "elif command -v lua >/dev/null 2>&1; then echo '-- lua disasm fallback --'; fi; "
          "echo '--- grep the bytecode const pool for keypair/store strings (readable) ---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua | grep -aiE 'pubkey|privkey|keypair|cntr_|gen_x25519|random_bytes|salt|shared|preconfig|direct_candidate|allowed|pending|info|store|/data|/etc|get_|set_' | sort -u | head -60", t=60))

print("== [3] keypair-store hunt across native + .so ==")
print(bsh("SOS=' /usr/sbin/gl-mesh /usr/sbin/i1905d /usr/sbin/gl-mesh-old-ip-guard /usr/local/lib/lua/5.4/lfactory.so /usr/local/lib/lua/5.4/gl/mesh/i1905c.so /usr/local/lib/lua/5.4/gl/mesh/crypt.so'; "
          "for s in $SOS; do [ -f \"$s\" ] || continue; echo \"--- $(basename $s) ---\"; "
          "strings \"$s\" 2>/dev/null | grep -aiE 'preconfig|direct_candidate|allowed_factory|cntr_|mesh_key|controller_key|black_white|keypair|/data/|/etc/.*mesh|/tmp/.*mesh|mesh_node' | sort -u | head -20; done", t=80))

print("== [4] on-disk key candidates ==")
print(bsh("echo '--- /data tree (key/mesh) ---'; find /data -maxdepth 3 -type f 2>/dev/null | grep -aiE 'key|mesh|secret|onbd|cntr' | head -20; "
          "echo '--- /data top ---'; ls -la /data 2>/dev/null | head; "
          "echo '--- /etc mesh/cntr key files (excl certs/ssl) ---'; find /etc -maxdepth 3 -type f 2>/dev/null | grep -aiE 'mesh|cntr|onbd|gl_' | grep -avE 'cert|ssl|openvpn|dropbear|nginx|uhttpd' | head -20; "
          "echo '--- /tmp mesh/gl key files ---'; find /tmp -maxdepth 2 -type f 2>/dev/null | grep -aiE 'mesh|cntr|key|onbd' | head -20; "
          "echo '--- amx ODL: any key/mesh object ---'; grep -rslaiE 'keypair|x25519|mesh_key|controller' /etc/amx 2>/dev/null | head", t=70))

print("== [5] gl-mesh UCI ALL base options ==")
print(bsh("uci show gl-mesh 2>/dev/null; echo '--- raw file ---'; cat /etc/config/gl-mesh 2>/dev/null", t=40))

print("== [6] gl-mesh-old-ip-guard literals ==")
print(bsh("ls -la /usr/sbin/gl-mesh-old-ip-guard 2>/dev/null; file /usr/sbin/gl-mesh-old-ip-guard 2>/dev/null; "
          "strings /usr/sbin/gl-mesh-old-ip-guard 2>/dev/null | grep -aiE 'preconfig|allowed|factory|cntr|pubkey|mesh_node|black_white|whitelist|/etc|/data|/tmp|uci' | sort -u | head -30", t=60))

b.close()
print("DONE")
