"""ROUND: current keypair, decisively.
[1] 260s i1905-filtered in-box capture on eth1 (spans the ~152s 0x0004 cycle)
[2] pull pcap; find current 0x0004 from CTR MAC
[3] Beryl Lua: structural walk of _p4.hex (407B vendor) -> pin i1905 VIE layout
    (try OUI-once & OUI-per-VIE x LEN1/LEN2BE; for any type==1 VIE, rewrap attrs
     into WLAN EID form 'dd LEN 9483c4 01 attrs' and feed parse_single_pubkey_vie)
[4] same oracle on the NEW capture if [2] got one
[5] live code
"""
import sys, os, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH

HOST, PW = "192.168.8.1", os.environ.get("GLPW", "__GLPW__")
b = BerylSSH()
def bsh(cmd, t=45):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] 260s i1905 capture on eth1 ==")
bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1", t=20)
t0 = time.time()
print(bsh("( timeout 260 tcpdump -i eth1 -s 400 'ether proto 0x893a' -w /tmp/_m4.pcap >/dev/null 2>&1 ); "
          "ls -la /tmp/_m4.pcap 2>/dev/null", t=290), "| %.0fs" % (time.time()-t0))
print("-- i1905d 0x0004 lines in the window --")
print(bsh("grep -a '0x0004' /var/log/i1905d.log | tail -5"))

data = b""
try:
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=PW, timeout=20)
    _, so, _ = c.exec_command("cat /tmp/_m4.pcap")
    while True:
        ck = so.read(131072)
        if not ck: break
        data += ck
    c.close()
except Exception as e:
    print("pull failed:", e)
print("pcap bytes:", len(data))

new4 = None; types = {}
if data:
    open(r"e:\backup-j-drive-20261126\novel-writing\beryl_m4.pcap","wb").write(data)
    os.environ.setdefault("ProgramFiles", r"C:\Program Files")
    np_ = r"C:\Program Files\Npcap\W64"
    if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
    from scapy.all import rdpcap
    pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_m4.pcap")
    CTR = bytes.fromhex("9483c48fcbf7")
    for p in pkts:
        rb = bytes(p)
        if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
            t = int.from_bytes(rb[14:16], "big")
            types[t] = types.get(t, 0) + 1
            if t == 0x0004: new4 = rb[14:]
    print("Beryl i1905 by type:", {("0x%04x"%k): v for k,v in sorted(types.items())})
    if new4:
        open(r"e:\backup-j-drive-20261126\novel-writing\_m4_l4.hex","w").write(new4.hex())
        print("CURRENT 0x0004 captured, L4 len=%d" % len(new4))
        bsh("cat > /tmp/_new4.hex <<'H'\n%s\nH\nwc -c /tmp/_new4.hex" % new4.hex(), t=30)

print("\n== [3] Beryl Lua: structural layout oracle ==")
LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s)
  if type(s) ~= 'string' then return 'NA' end
  local t = {}
  for i=1,#s do t[#t+1] = string.format('%02x', s:byte(i)) end
  return table.concat(t)
end
local function hex2b(h)
  return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end))
end
local OUI = ('9483c4'):gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)

-- parse a vendor TLV value (post OUI) under 4 layout models, reporting VIEs
local function walk(v, tag)
  local models = {}
  -- M1: OUI once; VIE = TYPE(1)+LEN(1)+DATA(LEN)
  models.M1 = {desc='OUI-once T1L1', step=function(v,p)
    if p+3 > #v then return nil end
    local ty, ln = v:byte(p), v:byte(p+1)
    if p+2+ln > #v then return nil end
    return ty, ln, v:sub(p+2, p+1+ln), p+2+ln
  end}
  -- M2: OUI per-VIE; VIE = OUI(3)+TYPE(1)+LEN(1)+DATA(LEN)
  models.M2 = {desc='OUI-per T1L1', step=function(v,p)
    if p+6 > #v then return nil end
    if v:sub(p,p+2) ~= OUI:sub(1,2) then return nil end  -- OUI check (2 bytes enough)
    local ty, ln = v:byte(p+3), v:byte(p+4)
    if p+5+ln > #v then return nil end
    return ty, ln, v:sub(p+5, p+4+ln), p+5+ln
  end}
  -- M3: OUI once; VIE = TYPE(1)+LEN(2BE)+DATA
  models.M3 = {desc='OUI-once T1L2', step=function(v,p)
    if p+4 > #v then return nil end
    local ty = v:byte(p); local ln = v:byte(p+1)*256 + v:byte(p+2)
    if p+3+ln > #v then return nil end
    return ty, ln, v:sub(p+3, p+2+ln), p+3+ln
  end}
  for mname, m in pairs(models) do
    local p = 1
    local okcount = 0
    io.write(tag .. ' | ' .. m.desc .. ' : ')
    local found1 = nil
    while true do
      local o, ty, ln, data, np = m.step(v, p)
      if ty == nil or ty < 0 then break end
      okcount = okcount + 1
      if ty == onbd.OUI_TYPE_CNTR_PUBKEY then
        found1 = data
        print(('VIE ty=%d ln=%d@%d'):format(ty, ln, p-1))
        print('  attrs=' .. hexb(data):sub(1,80))
        -- rewrap candidates for parse_single_pubkey_vie
        local variants = {
          WLAN = ('%s%s%s'):format(string.char(0xdd), string.char(3+#OUI+1+#data), OUI .. string.char(onbd.OUI_TYPE_CNTR_PUBKEY) .. data),
          WLANnoL = OUI .. string.char(onbd.OUI_TYPE_CNTR_PUBKEY) .. data,
          RAW = data,
          VIE = OUI .. string.char(onbd.OUI_TYPE_CNTR_PUBKEY) .. string.char(#data) .. data,
        }
        for vn, vs in pairs(variants) do
          local ok, a1, a2 = pcall(onbd.parse_single_pubkey_vie, vs)
          if ok and type(a1)=='string' and #a1==32 and type(a2)=='string' and #a2==32 then
            print(('HIT[%s.%s] CTR_PUB=%s'):format(mname, vn, hexb(a1)))
            print('CTR_SALT=' .. hexb(a2))
            local f1 = io.open('/tmp/_ctr_pk.hex','w'); f1:write(hexb(a1)); f1:close()
            local f2 = io.open('/tmp/_ctr_salt.hex','w'); f2:write(hexb(a2)); f2:close()
            print('SAVED /tmp/_ctr_pk.hex + /tmp/_ctr_salt.hex')
            return
          end
        end
        print('  (no parse variant hit for this VIE)')
      end
      p = np
      if p == nil then break end
    end
    if okcount == 0 then print('walk died early') end
  end
end

for src, fpath in ipairs({{'_p4 (23:19)', '/tmp/_p4.hex'}, {'_new4 (current)', '/tmp/_new4.hex'}}) do
  print('### source: ' .. src)
  local fh = io.open(fpath, 'r')
  if fh == nil then print('  (missing)'); end
  if fh ~= nil then
    local hx = (fh:read('*a') or ''):gsub('%s','')
    fh:close()
    local raw = hex2b(hx)
    local ok, c = pcall(i1905.cmdu_from, raw)
    if not ok or type(c) ~= 'table' then print('  cmdu_from failed: ' .. tostring(c)) end
    if ok then
      local v = c:get_tlv(11)
      if type(v) ~= 'string' then print('  vendor tlv type=' .. type(v)) end
      if type(v) == 'string' then
        print('  vendor len=' .. #v)
        -- vendor value starts with OUI(3); walk from after OUI
        if v:sub(1,3) == OUI then walk(v:sub(4), src) end
      end
    end
  end
end
"""
out = bsh("cat > /tmp/_walk.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_walk.lua 2>&1; rm -f /tmp/_walk.lua" % LUA, t=90)
print(out)

print("\n-- pull extracted key material (if any) --")
print(bsh("for f in /tmp/_ctr_pk.hex /tmp/_ctr_salt.hex; do [ -e \"$f\" ] && echo \"### $f\" && cat \"$f\"; echo; done; echo (end)"))

print("\n== [5] live code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

