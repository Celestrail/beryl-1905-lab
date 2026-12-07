"""FINAL clean keypair round: dump the REAL cmdu.tlv.tlvs structure, get the
vendor(11) value, extract CNTR pubkey+salt via Beryl's own parser. If success,
build + FIRE the AGEN_AUTH code-join frame the same pass (code is live ~6min).
Read-only except the single fired auth frame."""
import sys, os, json, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

L4 = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
print("L4 len(chars)=", len(L4))
b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print(bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH\nwc -c /tmp/_live4.hex" % L4, t=30))

LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s) if type(s)~='string' then return 'NA' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local fh = io.open('/tmp/_live4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c)~='table' then print('cmdu_from failed: '..tostring(c)); return end
-- dump the real tlvs structure
local tv = c.tlv and c.tlv.tlvs or c.tlvs
print('tlvs container type=' .. type(tv))
if type(tv)=='table' then
  for i,x in ipairs(tv) do
    print(('  tlvs[%d] type=%s'):format(i, tostring(x.t or x.type)))
    if type(x)=='table' then
      for k,vv in pairs(x) do
        if type(vv)=='string' then print('      '..k..' len='..#vv..' '..hexb(vv):sub(1,40))
        else print('      '..k..' = '..tostring(vv)) end
      end
    end
  end
end
-- get vendor(11) value robustly
local vendorval = nil
local o11, v11 = pcall(function() return c:get_tlv(11) end)
if o11 and type(v11)=='string' then vendorval = v11 end
if vendorval == nil and type(tv)=='table' then
  for i,x in ipairs(tv) do
    if type(x)=='table' and (x.t==11 or x.type==11) and type(x.data)=='string' then vendorval = x.data end
    if type(x)=='table' and type(x.value)=='string' and (x.t==11 or x.type==11) then vendorval = x.value end
  end
end
if vendorval == nil then print('vendor value still not found'); return end
print('VENDOR len=' .. #vendorval .. ' head=' .. hexb(vendorval):sub(1,96))
-- brute-slide parse_single_pubkey_vie over every offset
local found = false
for off = 1, math.min(#vendorval - 40, 80) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, vendorval:sub(off))
  if o and type(a1)=='string' and type(a2)=='string' and #a1==32 and #a2==32 then
    print('HIT@'..(off-1)..' CTR_PUB='..hexb(a1))
    print('CTR_SALT='..hexb(a2))
    io.open('/tmp/_ctr_pk.hex','w'):write(hexb(a1))
    io.open('/tmp/_ctr_salt.hex','w'):write(hexb(a2))
    print('SAVED'); found = true; break
  end
end
if not found then print('NO keypair via parse; dumping full vendor value for offline decode:')
  print(hexb(vendorval)) end
"""
out = bsh("cat > /tmp/_ex.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ex.lua 2>&1; rm -f /tmp/_ex.lua" % LUA, t=60)
print(out)

pk = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
print("CTR_PUB :", pk or "(none)")
print("CTR_SALT:", salt or "(none)")

if pk and salt:
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_pk.hex","w").write(pk)
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_salt.hex","w").write(salt)
    code = bsh("ubus call gl-mesh status 2>/dev/null | grep -a '\"code\"' | grep -aoE '[0-9]{4,8}' | head -1").strip()
    print("LIVE CODE:", code or "(none)")
    if code:
        FLUA = r"""
        package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
        package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
        local onbd = require 'gl.mesh.onbd'
        local i1905 = require 'gl.mesh.i1905'
        local crypt = require 'gl.mesh.crypt'
        local function hexb(s) if type(s)~='string' then return 'NA' end
          local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
        local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
        local CTR_PUB = hex2b('%PK%'); local CTR_SALT = hex2b('%SALT%'); local CODE='%CODE%'
        local AGENT_MAC='MAC_24'; local fm = hex2b(AGENT_MAC:gsub(':',''))
        local o1,apr,apub = pcall(crypt.gen_x25519_key)
        if not o1 then print('keygen fail'); return end
        local o2,skey = pcall(crypt.x25519_ecdh, apr, CTR_PUB)
        if not o2 then print('ecdh fail: '..tostring(skey)); return end
        local o3,proof = pcall(onbd.calc_proof, skey, CTR_SALT, CODE)
        if not o3 then print('proof fail: '..tostring(proof)); return end
        print('proof='..hexb(proof))
        local attrs = string.char(onbd.DATA_TYPE_MAC)..fm
                    .. string.char(onbd.DATA_TYPE_PUBKEY)..apub
                    .. string.char(onbd.DATA_TYPE_PROOF)..proof
                    .. string.char(onbd.DATA_TYPE_FACTORY_MAC)..fm
        local ov,vie = pcall(onbd.build_vie, onbd.OUI_TYPE_AGEN_AUTH, attrs)
        if not ov then print('build_vie fail: '..tostring(vie)); return end
        local ob,cmd = pcall(i1905.cmdu_new, i1905.CMDU_TYPE_AP_AUTOCONFIGURATION_SEARCH, 0x5A5A)
        if not ob then print('cmdu_new fail'); return end
        cmd:set_src(AGENT_MAC); cmd:set_dest('MAC_03')
        cmd:set_fid(0); cmd:set_last_fragment(true); cmd:set_relay_mcast(true)
        pcall(function() cmd:add_tlv_mac(i1905.TLV_TYPE_AL_MAC_ADDRESS_TYPE, fm) end)
        pcall(function() cmd:add_tlv_u8(i1905.TLV_TYPE_SEARCHED_ROLE, 0) end)
        cmd:add_tlv(i1905.TLV_TYPE_VENDOR_SPECIFIC, vie)
        local op,pkt = pcall(function() return cmd:pack() end)
        if not op then print('pack fail: '..tostring(pkt)); return end
        print('FRAME len='..#pkt..' head='..hexb(pkt):sub(1,32))
        io.open('/tmp/_agen_auth195.hex','w'):write(hexb(pkt))
        print('saved /tmp/_agen_auth195.hex')
        """
        FLUA = FLUA.replace("%PK%",pk).replace("%SALT%",salt).replace("%CODE%",code)
        print("\n== build AGEN_AUTH code-join frame ==")
        print(bsh("cat > /tmp/_fire.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_fire.lua 2>&1; rm -f /tmp/_fire.lua" % FLUA, t=60))
        framehex = bsh("cat /tmp/_agen_auth195.hex 2>/dev/null").strip()
        print("frame:", framehex[:60], "...")
        if framehex:
            print("\n== FIRE from PC over Ethernet4 (3x) ==")
            os.environ.setdefault("ProgramFiles", r"C:\Program Files")
            np_ = r"C:\Program Files\Npcap\W64"
            if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
            from scapy.all import conf, sendp, Ether, Raw
            IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
            # build L2 frame: the _agen_auth195.hex is the i1905 L4 payload (type..TLVs)
            l4 = bytes.fromhex(framehex)
            f = Ether(dst="MAC_03", src="MAC_24", type=0x893a)/Raw(load=b"\x00\x00"+l4)
            for i in range(3):
                sendp(f, iface=IF, loop=0, verbose=False); time.sleep(1)
            print("fired 3x; waiting 8s; checking Beryl wpslist/node_add")
            time.sleep(8)
            print(bsh("ubus call gl-mesh onbd_scan_status 2>&1 | head -6; ubus call gl-mesh status 2>/dev/null | grep -aE 'node_add|onbd_scan|wps' | head -6", t=30))
            print("-- i1905d RX of our AGEN_AUTH --")
            print(bsh("grep -a 'e0:1f:2b\\|0x0007\\|AGENT\\|AGEN' /var/log/i1905d.log | tail -6", t=30))
            print("-- gl-mesh onboarding reaction --")
            print(bsh("grep -aiE 'probe|candidate|agen_auth|add agent|onboard' /var/log/gl-mesh | tail -10", t=30))
print("\n== onbd_code now ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

