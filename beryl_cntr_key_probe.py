"""Find the controller X25519 key store on Beryl + learn the crypt API so we can seed a keypair.
 [1] onbd_controller / controller / core string pools: key-related + paths (where cntr pubkey loads from)
 [2] on-disk: /etc/amx, /data, gl-mesh-related key files anywhere
 [3] uci gl-mesh base section full dump (any hidden pubkey option?)
 [4] gl-mesh process open fds / env (which key file it actually reads)
 [5] eco: call crypt.gen_x25519_key() + list crypt funcs to learn the exact keypair shape
 [6] strings of i1905c.so + amx core for key-store paths ('cntr','keypair','mesh_key')
"""
import os, sys, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] key-related strings + paths in controller modules ==")
print(bsh("for f in onbd_controller controller core; do echo \"--- $f ---\"; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/$f.lua | grep -aiE 'pubkey|privkey|keypair|gen_x25519|/etc|/data|amx/|cntr_|mesh.?key|\\.key|json|odl|uci ' | sort -u | head -30; done", t=60))

print("== [2] on-disk key stores ==")
print(bsh("ls -la /etc/amx/ 2>/dev/null; find /etc/amx -type f 2>/dev/null | head -20; "
          "ls -la /data 2>/dev/null | head; find /etc /data /root /usr/share -iname '*key*' 2>/dev/null | grep -avE 'ssl/|/usr/lib|certs|kernel' | head -20; "
          "ls -la /etc/config/gl-mesh* /etc/gl-mesh* /etc/mesh* 2>/dev/null", t=50))

print("== [3] full gl-mesh UCI base section ==")
print(bsh("uci get gl-mesh.@base[0] 2>/dev/null; uci export gl-mesh 2>/dev/null | head -40", t=30))

print("== [4] gl-mesh process fds / env ==")
print(bsh("GP=$(pidof gl-mesh); echo pid=$GP; ls -l /proc/$GP/fd 2>/dev/null | grep -aiE 'key|mesh|amx|odl' | head -15; "
          "tr '\\0' '\\n' < /proc/$GP/environ 2>/dev/null | grep -aiE 'mesh|key|amx' | head", t=40))

print("== [5] crypt API introspection under eco ==")
PROBE = r"""
local ok, crypt, e = pcall(require, 'gl.mesh.crypt')
print('crypt ok=' .. tostring(ok) .. ' err=' .. tostring(e))
if ok then
  for k, v in pairs(crypt) do print('  crypt.' .. k .. ' (' .. type(v) .. ')') end
  local okk, kp, ke = pcall(crypt.gen_x25519_key)
  print('gen_x25519_key ok=' .. tostring(okk))
  if okk then
    print('kp type=' .. type(kp))
    if type(kp) == 'table' then
      for k, v in pairs(kp) do print('  kp.' .. k .. ' type=' .. type(v) .. ' len=' .. tostring(#(v or ''))) end
    elseif type(kp) == 'string' then
      print('kp string len=' .. #kp)
      print('kp first 80 hex: ' .. kp:sub(1,80):gsub('.', function(c) return string.format('%02x', c:byte()) end))
    end
  end
end
print('CRYPT_DONE')
"""
rc, out, err = b.run("cat > /tmp/_ck.lua <<'CKEOF'\n%s\nCKEOF\n/usr/bin/eco /tmp/_ck.lua 2>&1 | head -30; rm -f /tmp/_ck.lua" % PROBE, timeout=60)
print(out if out.strip() else "(empty)")

print("== [6] C modules: key-store paths ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/i1905c.so 2>/dev/null | grep -aiE 'cntr|key|store|mesh_node|preconfig|black_white' | sort -u | head -20; "
          "echo '--- gl-mesh binary ---'; strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'cntr_.*key|keypair|/etc/amx|mesh.*key' | sort -u | head -15", t=50))
b.close()
print("DONE")
