"""Precise VIE/candidate shape probe (read-only, gl-mesh untouched, 195 blocked):
- call onbd exported builders with safe inputs -> dump GL OUI + VIE hex layout
- call parse_agent_scan_vie with a sample GL VIE -> candidate shape
- call calc_proof -> confirm signature
- locate gl.mesh.preconfig anywhere on disk (amx/ subdirs)
- read /proc/gl-black_white_list/mesh_node content (whitelist state)
Feeds the onbd/onbd_controller overlay patch authoring."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def q(cmd, t=90):
    rc,o,e = b.run(cmd, timeout=t)
    return (o or "").strip(), (e or "").strip()

LUA = r"""
package.path='/usr/local/lib/lua/5.4/?.lua;'..package.path
package.cpath='/usr/local/lib/lua/5.4/?.so;'..package.cpath
local ok,M=pcall(require,'gl.mesh.onbd')
print('onbd ok=',ok)
if not ok then print(M); os.exit(0) end
local ffi=require('ffi')
-- OUI constants + GL OUI
print('OUI_TYPE: NONE=%s CNTR_PUBKEY=%s CNTR_BH=%s AGEN_AUTH=%s AGENT_SCAN=%s'%(M.OUI_TYPE_NONE,M.OUI_TYPE_CNTR_PUBKEY,M.OUI_TYPE_CNTR_BH,M.OUI_TYPE_AGEN_AUTH,M.OUI_TYPE_AGENT_SCAN))
local oku,utils=pcall(require,'gl.mesh.utils-vendor')
if oku and utils then print('GL OUI field:',utils.GL_MESH_OUI, utils.GL_MESH_OUI_BIN and ffi.string(utils.GL_MESH_OUI_BIN,#utils.GL_MESH_OUI_BIN)) end
-- probe builder signatures (safe: no state change, pure functions)
local function trycall(name,args)
  local f=M[name]; if type(f)~='function' then print(name..': (not fn)'); return end
  local r=table.pack(pcall(f,unpack(args)))
  print(string.format('%s(%d args) -> ok=%s r1=%s r2=%s',name,#args,tostring(r[1]),tostring(r[2]) and tostring(r[2]):sub(1,80),tostring(r[3]) and tostring(r[3]) and tostring(r[3]):sub(1,80)))
end
trycall('calc_proof',{'aa','bb','1234'})
trycall('build_vie',{M.OUI_TYPE_NONE,{}})
trycall('build_pubkey_vie_hex',{M.OUI_TYPE_CNTR_PUBKEY,{M.DATA_TYPE_PUBKEY,'00'},M.DATA_TYPE_SALT})
trycall('build_vie_hex',{M.OUI_TYPE_NONE,{}})
trycall('parse_agent_scan_vie',{'AABBCCDDEEFF'})
-- a plausible GL agent-scan VIE sample: OUI(3)+type(1)+len + payload; feed 8 bytes
trycall('parse_agent_scan_vie',{ffi.string('\x00\x00\x00\x04\x01',7)})
-- dump keys of a successful parse if any returned table
local function dump(v,depth)
  if depth>1 then return end
  if type(v)~='table' then return end
  local ks={} for k,_ in pairs(v) do ks[#ks+1]=tostring(k) end; table.sort(ks)
  print('  table keys: '..table.concat(ks,' '))
end
local ok2,cand=pcall(M.parse_agent_scan_vie,ffi.string('\x00\x00\x00\x04\x01',7))
print('parse result ok2=',ok2,ok2 and type(cand) or tostring(cand))
dump(cand,0)
"""
print("== VIE shape probe (eco runtime) ==")
out,err = q("cat > /tmp/_vie_probe.lua <<'AGNEOF'\n%s\nAGNEOF\ntimeout 30 /usr/bin/eco -e \"dofile('/tmp/_vie_probe.lua')\" 2>&1 | head -50" % LUA, 90)
print(out or "(empty)")
if err.strip(): print("ERR:", err[:300])

print("\n== preconfig / amx subdirs ==")
print(q("ls -la /usr/local/lib/lua/5.4/gl/mesh/amx/ /usr/local/lib/lua/5.4/gl/mesh/amxrt/ 2>/dev/null | head -20; "
        "find /usr/local/lib/lua -xdev -name 'preconfig*' 2>/dev/null; echo end-find")[0])

print("\n== /proc/gl-black_white_list ==")
print(q("echo '--- mesh_node ---'; cat /proc/gl-black_white_list/mesh_node 2>/dev/null; echo '--- mesh_iface ---'; cat /proc/gl-black_white_list/mesh_iface 2>/dev/null; echo '--- control ---'; cat /proc/gl-black_white_list/control 2>/dev/null | head -8")[0])

print("\n== 195 i1905 presence now (has its joiner side woken up?) ==")
print(q("grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log 2>/dev/null; tail -5 /var/log/i1905d.log | grep -a 'e0:1f:2b' | tail -2")[0])
b.close()
print("DONE-VIE-PROBE")
