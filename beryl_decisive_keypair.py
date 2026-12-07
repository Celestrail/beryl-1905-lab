"""DECISIVE pass: does the controller have a working x25519 CNTR keypair + broadcast it?
This decides: code-join viable (capture pubkey -> build proof) vs pivot to firmware transplant.
[1] i1905d log tail + current ifaces (is it still TXing 0x0004 on eth1?)
[2] gl-mesh log: 'no pubkey' / 'broadcast' / 'skip auth' state
[3] force re-broadcast: trigger_onbd_scan + refresh_onbd_code, then capture 0x0004 on eth1
[4] try to read the cntr keypair directly from gl-mesh (ubus/eco) if exposed"""
import sys, os, json, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sniff
from beryl_ssh import BerylSSH

CTR = "MAC_09"
ctr_b = bytes.fromhex(CTR.replace(":",""))
b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] i1905d current TX state ==")
print(bsh("tail -8 /var/log/i1905d.log 2>/dev/null"))
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aE 'ifname|relay|up' | head -20"))

print("\n== [2] gl-mesh: pubkey / broadcast / skip-auth state (whole log) ==")
print(bsh("grep -aniE 'no pubkey|broadcast|skip auth|cntr_init|gen_x25519' /var/log/gl-mesh | tail -15"))

print("\n== [3] force re-broadcast + capture 0x0004 on eth1 ==")
print(bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1; ubus call gl-mesh refresh_onbd_code 2>&1 | head -3"))
time.sleep(2)
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
got = []
for attempt in range(3):
    pkts = sniff(iface=IF, count=300, timeout=12)
    for p in pkts:
        rb = bytes(p)
        if len(rb) > 16 and rb[12:14] == b'\x89\x3a' and rb[6:12] == ctr_b:
            if int.from_bytes(rb[14:16], "big") == 0x0004:
                got.append(rb[14:])
    print("  attempt %d: 0x0004 frames=%d" % (attempt+1, len(got)))
    if got: break
    time.sleep(2)

if got:
    live = got[-1]
    bsh("cat > /tmp/_live4.hex <<'H'\n%s\nH" % live.hex(), t=30)
    print("\n== CAPTURED live 0x0004, len=%d; extracting CNTR_PUBKEY on Beryl ==" % len(live))
    LUA = r"""
    package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
    package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
    local onbd  = require 'gl.mesh.onbd'
    local i1905 = require 'gl.mesh.i1905'
    local utils = require 'gl.mesh.utils'
    local hexb = function(s) if type(s)~='string' then return 'NA' end
      local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
    local hex2b = function(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
    local fh = io.open('/tmp/_live4.hex','r'); local hx=(fh:read('*a') or ''):gsub('%s',''); fh:close()
    local raw = hex2b(hx)
    local ok, c = pcall(i1905.cmdu_from, raw)
    if not ok then print('cmdu_from failed: '..tostring(c)); return end
    local v = c:get_tlv(11)
    if type(v)~='string' then print('vendor tlv type='..type(v)); return end
    local p = 4; local ctr_pk, ctr_salt
    while p + 3 <= #v do
      local vt = v:byte(p); local vl = v:byte(p+1)*256 + v:byte(p+2)
      local attrs = v:sub(p+3, p+2+vl)
      if vt == onbd.OUI_TYPE_CNTR_PUBKEY then
        local ap = 1
        while ap + 2 <= #attrs do
          local at = attrs:byte(ap); local al = attrs:byte(ap+1); ap = ap+2
          if at == onbd.DATA_TYPE_PUBKEY then ctr_pk = attrs:sub(ap, ap+al-1)
          elseif at == onbd.DATA_TYPE_SALT then ctr_salt = attrs:sub(ap, ap+al-1) end
          ap = ap + al
        end
      end
      p = p + 3 + vl
    end
    print('CTR_PUB =' .. (ctr_pk and hexb(ctr_pk) or '(none)'))
    print('CTR_SALT= ' .. (ctr_salt and hexb(ctr_salt) or '(none)'))
    print('HAVE_KEYPAIR=' .. tostring(ctr_pk ~= nil and ctr_salt ~= nil))
    """
    print(bsh("cat > /tmp/_ex.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ex.lua 2>&1; rm -f /tmp/_ex.lua" % LUA, t=60))
else:
    print("\nNo 0x0004 after 3 attempts -> controller is NOT broadcasting a pubkey.")
    print("== [4] try reading cntr keypair from gl-mesh memory ==")
    print(bsh("ubus call gl-mesh preconfig_info 2>&1 | head; echo --; ubus call gl-mesh status 2>/dev/null | grep -aE 'code|remain' | head -3"))

b.close()
print("\nDONE")

