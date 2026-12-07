"""OPTION 1: find the CLEANEST adoption lever before bytecode-patching.
- full gl-mesh ubus method surface (is add_node_white_list_runtime_mac / preconfig exposed?)
- gl-mesh status fields (any whitelist/preconfig/candidate state)
- UCI gl-mesh preconfig switches
- gl.mesh.preconfig module keys (load under eco)
- Beryl current gl-sdk5-mesh + gl-mesh version (to compare vs 4.11.2 / 4.11.3 images)
Read-only; gl-mesh stable under guard."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def q(cmd, t=60):
    rc,o,e=b.run(cmd,timeout=t); return (o or "").strip()

print("== gl-mesh ubus methods (all) ==")
print(q("ubus methods gl-mesh 2>/dev/null"))

print("\n== gl-mesh status (full) - look for whitelist/preconfig/candidate/node fields ==")
print(q("ubus call gl-mesh status 2>/dev/null | head -c 1500"))

print("\n== UCI gl-mesh: any preconfig/whitelist/allowed options ==")
print(q("uci show gl-mesh 2>/dev/null | grep -aiE 'preconfig|white|allow|node|factory|onboard|join'"))

print("\n== strings across gl-mesh lua set: whitelist / preconfig / authorize / force-add ==")
print(q("for f in /usr/local/lib/lua/5.4/gl/mesh/*.lua; do "
        "hits=$(strings \"$f\" 2>/dev/null | grep -aiE 'white_list|whitelist|preconfig|add_node_white|authorize|force_add|manual_add|direct_candidate' | sort -u | tr '\\n' ';'); "
        "[ -n \"$hits\" ] && echo \"$(basename $f): $hits\"; done", 60))

print("\n== gl.mesh.preconfig module keys (under eco) ==")
LUA = r"""
package.path='/usr/local/lib/lua/5.4/?.lua;'..package.path
local ok,M=pcall(require,'gl.mesh.preconfig')
if not ok then print('preconfig pcall err: '..tostring(M)); return end
print('preconfig type=',type(M))
if type(M)=='table' then
  local ks={} for k,v in pairs(M) do ks[#ks+1]=tostring(k)..':'..type(v) end; table.sort(ks)
  print('KEYS: '..table.concat(ks,' '))
end
"""
print(q("cat > /tmp/_pc.lua <<'AGNEOF'\n%s\nAGNEOF\ntimeout 25 /usr/bin/eco -e \"dofile('/tmp/_pc.lua')\" 2>&1 | head -20" % LUA, 60))

print("\n== Beryl current firmware + gl-sdk5-mesh version ==")
print("openwrt_release:", q("grep -aE 'RELEASE|REVISION|TARGET' /etc/openwrt_release 2>/dev/null"))
print("gl version file:", q("cat /etc/gl_version 2>/dev/null; cat /usr/share/glinet/version 2>/dev/null; echo end"))
print("gl-sdk5-mesh pkg:", q("grep -aiE 'Package: gl-sdk5-mesh|^Version' /usr/lib/opkg/info/gl-sdk5-mesh.control 2>/dev/null | head -3"))
print("gl-mesh version:", q("ubus call gl-mesh status 2>/dev/null | grep -a version | head -1"))
b.close()
print("DONE-LEVER-PROBE")
