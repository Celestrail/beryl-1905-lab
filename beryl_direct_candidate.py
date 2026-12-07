"""Find the source of `direct_candidate_allowed` / `allowed_factory_macs`:
   UCI option (settable) or lfactory hardware store (locked)?  Then, if UCI-backed, set it and re-test.
 [1] native gl-mesh + mesh-utils + onbd_controller: literals around direct_candidate / allowed_factory / preconfig / uci option names
 [2] uci show gl-mesh: any allowed / direct_candidate / factory option already present
 [3] mesh-utils build_mesh_node_list / direct_candidate_allowed: which UCI option + which lfactory call feeds it
 [4] DECISIVE: if a UCI option is the source -> set it for both beacons, restart gl-mesh, re-fire agent-scan VIE,
     watch for '[PRECONFIG-CANDIDATE] controller authorized' + cntr_add_node no longer crashing.
"""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] literal hunt: direct_candidate / allowed_factory / preconfig / uci option ==")
print(bsh("for s in /usr/sbin/gl-mesh /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua /usr/local/lib/lua/5.4/gl/mesh/controller.lua; do "
          "echo \"--- $(basename $s) ---\"; strings \"$s\" 2>/dev/null | grep -aiE 'direct_candidate|allowed_factory|allowed_macs|preconfig|allowed|factory_mac|@node|node\\[|uci get|uci get.*gl-mesh' | sort -u | head -30; done", t=70))

print("== [2] uci show gl-mesh: any allowed / candidate / factory option ==")
print(bsh("uci show gl-mesh 2>/dev/null | grep -aiE 'allowed|candidate|factory|direct'; echo '(end - empty means none set)'; "
          "echo '--- try adding candidate/allowed options (dry, see if schema accepts) ---'; "
          "for opt in allowed_factory_macs direct_candidate candidate_allowed allowed_mac; do "
          "printf 'gl-mesh.@base[0].%s : ' $opt; uci -n get gl-mesh.@base[0].$opt 2>&1 | head -1; done; "
          "echo '--- per-node allowed flag probe ---'; uci -n get gl-mesh.@node[0].allowed 2>&1 | head -1", t=40))

print("== [3] mesh-utils: how build_mesh_node_list / direct_candidate_allowed are fed ==")
print(bsh("strings /usr/local/lib/lua/5.4/gl/mesh/mesh-utils.lua | grep -aiE 'direct_candidate|allowed_factory|allowed|build_mesh_node_list|add_node_white_list|get_factory_macs|preconfig|read_mesh_node|write_mesh_node|/proc/gl-black_white' | sort -u | head -30", t=50))

print("== [4] DECISIVE: attempt to set the allowed-list + re-test candidate authorization ==")
def rpc(m,p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch=G.rpc("challenge",{"username":"root"})["result"]; cr=G.sha256_crypt(os.environ.get("GLPW","__GLPW__"),ch["salt"])
    sid=G.rpc("login",{"username":"root","hash":hashlib.sha256(("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r=G.rpc("call",[sid,"mesh",m]+([p] if p is not None else [])); return r.get("result",r.get("error"))

# Try a battery of UCI options that plausibly feed allowed_factory_macs / direct_candidate.
cand_opts = [
  ("gl-mesh.@base[0].allowed_factory_macs","MAC_17,MAC_24"),
  ("gl-mesh.@base[0].allowed_macs","MAC_17,MAC_24"),
  ("gl-mesh.@base[0].direct_candidate","1"),
  ("gl-mesh.@base[0].candidate_allowed","1"),
]
print("--- UCI option set attempts (schema may reject unknown options silently) ---")
for path,val in cand_opts:
    r=bsh("uci set '%s=%s' >/dev/null 2>&1; uci commit gl-mesh >/dev/null 2>&1; uci -q get %s 2>&1; echo \"(set rc=$?)\"" % (path,val,path), t=30)
    print("  %s -> %s" % (path, r.strip()))

# Regardless of which took effect, restart gl-mesh and re-fire the agent-scan VIE, then watch for PRECONFIG-CANDIDATE.
before=int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
print(bsh("uci set gl-mesh.@base[0].new_join_confirmed=1; uci set gl-mesh.@base[0].onboard=1; uci commit gl-mesh; /etc/init.d/gl-mesh restart; sleep 8; grep -ac 'cntr has no pubkey' /var/log/gl-mesh", t=60))

# Re-fire the agent-scan VIE (OUI_TYPE_AGENT_SCAN) for both beacons across a scan window.
BUILD = r"""
local i1905=require 'gl.mesh.i1905'
local onbd=require 'gl.mesh.onbd'
local crypt=require 'gl.mesh.crypt'
local utils=require 'gl.mesh.utils'
local OUI=utils.get_gl_mesh_oui()
local function hx(s) local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local function fire(tag,mac)
  local fk=mac:gsub(':','')
  local pk=crypt.gen_x25519_key()
  local attrs=string.char(onbd.DATA_TYPE_FACTORY_MAC)..fk
            ..string.char(onbd.DATA_TYPE_PUBKEY)..pk
            ..string.char(onbd.DATA_TYPE_MODEL)..'Beacon 2'
  local okv,vie=pcall(onbd.build_vie,onbd.OUI_TYPE_AGENT_SCAN,attrs)
  if not okv then print(tag..' VIEFAIL') return end
  local content=OUI..string.pack('>I4',onbd.OUI_TYPE_AGENT_SCAN)..vie
  local c=i1905.cmdu_new(i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH,0x8200)
  c:set_src(mac);c:set_dest('MAC_03');c:set_fid(0);c:set_last_fragment(true)
  pcall(function() c:set_relay_mcast(false) end)
  pcall(function() c:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE,fk) end)
  pcall(function() c:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC,content) end)
  local okp,pkt=pcall(function() return c:pack() end)
  if okp and type(pkt)=='string' then print(tag..' '..hx(pkt)) end
end
fire('F193','MAC_17')
fire('F195','MAC_24')
"""
rc,out,err=b.run("cat > /tmp/_fz.lua <<'FZ'\n%s\nFZ\n/usr/bin/eco /tmp/_fz.lua 2>&1; rm -f /tmp/_fz.lua"%BUILD,timeout=60)
lines={}
for ln in out.splitlines():
    p=ln.split(' ',1)
    if p[0] in ('F193','F195'): lines[p[0]]=p[1].strip()
from scapy.all import conf, Ether, Raw, sendp
fr193=Ether(dst="MAC_03",src="MAC_17",type=0x893a)/Raw(load=bytes.fromhex(lines.get('F193','')))
fr195=Ether(dst="MAC_03",src="MAC_24",type=0x893a)/Raw(load=bytes.fromhex(lines.get('F195','')))
IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()),None)
print("trigger ->", json.dumps(rpc("trigger_onbd_scan",{}))[:60])
t0=time.time()
while time.time()-t0 < 60:
    sendp(fr193,iface=IF,loop=0,verbose=False); sendp(fr195,iface=IF,loop=0,verbose=False); time.sleep(8)
time.sleep(8)
out=bsh("sed -n '%d,$p' /var/log/gl-mesh 2>/dev/null | grep -aE 'PRECONFIG|candidat|adding agent|add node|auth|blocked|scan (started|finished)|direct_candidate' | head -25" % (before+1), t=40)
print("== gl-mesh verdict ==")
print(out if out.strip() else "(none)")
print("cntr-has-no-pubkey count now:", bsh("grep -ac 'cntr has no pubkey' /var/log/gl-mesh").strip())
ws=rpc("get_wps_status",{})
print("wpslist:", json.dumps([(e.get("mac"),e.get("status"),e.get("last_status")) for e in ws.get("wpslist",[])]))
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node").strip())
b.close()
print("DONE")


