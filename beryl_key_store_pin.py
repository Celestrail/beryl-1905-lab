"""Pin down the controller-key store.
 [1] full /usr/local/lib/lua/5.4/gl/mesh listing (preconfig.lua? lfactory*? on-disk copies?)
 [2] gl-mesh binary: raw 'preconfig'/'keypair' hits with offsets
 [3] mesh_preconfig.lua (underscore/lfactory wrapper) const pool -> C surface
 [4] eco: require lfactory + enumerate + try get preconfig/cntr fields
 [5] UCI global: any pubkey/privkey option anywhere; /etc/config mesh-ish configs
 [6] amx persistent data dirs (where ODL objects store values)
 [7] crypto design check: does x25519_ecdh retain the last-gen privkey? (ecdh(dummy) after gen)"""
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

print("== [1] gl/mesh module dir ==")
print(bsh("ls -la /usr/local/lib/lua/5.4/gl/mesh/ | head -50; echo '--- gl/ top ---'; ls -la /usr/local/lib/lua/5.4/gl/ | head -30", t=30))

print("== [2] gl-mesh binary raw hits ==")
print(bsh("grep -abo -i 'preconfig' /usr/sbin/gl-mesh 2>/dev/null | head; grep -abo -i 'cntr_' /usr/sbin/gl-mesh 2>/dev/null | head -6; "
          "echo '--- i1905d binary ---'; grep -abo -i 'preconfig\\|cntr_' /usr/sbin/i1905d 2>/dev/null | head -8; "
          "echo '--- i1905c.so ---'; grep -abo -i 'preconfig\\|cntr_' /usr/local/lib/lua/5.4/gl/mesh/i1905c.so 2>/dev/null | head -8", t=60))

print("== [3] mesh_preconfig.lua C surface ==")
print(bsh("ls -la /usr/local/lib/lua/5.4/gl/mesh_preconfig.lua /usr/local/lib/lua/5.4/gl/lfactory* /usr/local/lib/lua/5.4/lfactory* 2>/dev/null; "
          "strings /usr/local/lib/lua/5.4/gl/mesh_preconfig.lua 2>/dev/null | head -40; "
          "echo '--- find lfactory .so ---'; find /usr/local/lib /usr/lib -iname '*lfactory*' 2>/dev/null", t=40))

print("== [4] eco lfactory introspection ==")
PROBE = r"""
local ok, lf, e = pcall(require, 'lfactory')
print('lfactory ok=' .. tostring(ok) .. ' err=' .. tostring(e))
if ok then for k, v in pairs(lf) do print('  lf.' .. k .. ' (' .. type(v) .. ')') end end
local ok2, mp, e2 = pcall(require, 'gl.mesh_preconfig')
print('mesh_preconfig ok=' .. tostring(ok2))
if ok2 and type(mp) == 'table' then
  for k, v in pairs(mp) do print('  mp.' .. k .. ' (' .. type(v) .. ')') end
  for _, fn in ipairs({function() return mp.get_factory_macs() end, function() return mp.get() end, function() return mp.dump() end}) do
    local okf, r = pcall(fn)
    if okf then print('  get ->', type(r), r) end
  end
end
-- dotted preconfig, direct (non-pcall) for a real error
local okd, mod, ed = pcall(require, 'gl.mesh.preconfig')
print('dotted preconfig ok=' .. tostring(okd) .. ' err=' .. tostring(ed) .. ' type=' .. type(mod))
if okd and type(mod) == 'table' then for k, v in pairs(mod) do print('  precfg.' .. k .. ' (' .. type(v) .. ')') end end
print('LF_DONE')
"""
rc, out, err = b.run("cat > /tmp/_lf.lua <<'LFEOF'\n%s\nLFEOF\n/usr/bin/eco /tmp/_lf.lua 2>&1 | head -40; rm -f /tmp/_lf.lua" % PROBE, timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("ERR:", err.strip()[:200])

print("== [5] UCI global key hunt ==")
print(bsh("uci show 2>/dev/null | grep -aiE 'pubkey|privkey|keypair|x25519' | head; echo '--- /etc/config mesh-ish ---'; "
          "ls /etc/config/ | grep -aiE 'mesh|i1905|wifi|amx'; for c in i1905d mesh amx gl-i1905; do echo \"-- uci show $c --\"; uci show $c 2>/dev/null | head -12; done", t=50))

print("== [6] amx persistent data ==")
print(bsh("ls -la /tmp/amx* /var/lib/amx* /etc/amx/data 2>/dev/null; find /tmp /var/lib -maxdepth 3 -iname '*mesh*' 2>/dev/null | head -15; "
          "echo '--- i1905d log: key/cntr lines ---'; grep -aiE 'pubkey|privkey|cntr_|keypair' /var/log/i1905d.log 2>/dev/null | tail -8", t=50))

print("== [7] crypto design: does ecdh retain last-gen privkey ==")
PROBE2 = r"""
local crypt = require 'gl.mesh.crypt'
local a = crypt.gen_x25519_key()
print('gen#1 len=' .. #a)
-- dummy peer pubkey (all 0x07)
local dummy = string.rep('\x07', 32)
local ok, s, e = pcall(crypt.x25519_ecdh, dummy)
print('ecdh(dummy after gen) ok=' .. tostring(ok) .. ' err=' .. tostring(e))
if ok then print('shared len=' .. #s .. ' first16=' .. (s:sub(1,16):gsub('.', function(c) return string.format('%02x', c:byte()) end))) end
local ok2, s2, e2 = pcall(crypt.x25519_ecdh)
print('ecdh(no-arg) ok=' .. tostring(ok2) .. ' err=' .. tostring(e2))
print('CRYPT2_DONE')
"""
rc, out, err = b.run("cat > /tmp/_c2.lua <<'C2EOF'\n%s\nC2EOF\n/usr/bin/eco /tmp/_c2.lua 2>&1 | head -20; rm -f /tmp/_c2.lua" % PROBE2, timeout=60)
print(out if out.strip() else "(empty)")
b.close()
print("DONE")
