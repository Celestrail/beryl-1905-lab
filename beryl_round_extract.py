"""ROUND (last before firmware pivot): extract CNTR_PUBKEY+SALT from Beryl's own files,
confirm probe-transport target, verify ICS health, refresh code. Read-only.
[1] /tmp/_vt*.hex + _p4/_blob (i1905d VIE table) - mtime + content
[2] i1905d / gl-mesh ubus trace with -v (full dumps)
[3] gl-mesh core: subscribe_probe_req target service
[4] template oracle: cmdu_from(0x0004 template) -> parse_single_pubkey_vie sliding offsets
[5] live code + refresh_onbd_code
[6] PC-side: 5s sniff on Ethernet4 (ICS liveness for the fire step)
"""
import sys, os, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=45):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] i1905d VIE-table files ==")
print(bsh("ls -la /tmp/_vt*.hex 2>/dev/null; echo --; for f in /tmp/_vt*.hex; do echo \"### $f\"; wc -c < \"$f\"; head -c 300 \"$f\"; echo; done"))
print("-- /tmp files newer than today 19:00 (recent i1905d writes) --")
print(bsh("find /tmp -maxdepth 1 -newermt '2026-12-06 19:00' -type f 2>/dev/null | head -15"))

print("\n== [2] trace dumps with -v ==")
print(bsh("ubus -v call i1905d trace 2>&1 | head -c 2000"))
print("-- gl-mesh trace --")
print(bsh("ubus -v call gl-mesh trace 2>&1 | head -c 2000"))

print("\n== [3] probe-transport: who publishes probe_req ==")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiB2 -aA2 'subscribe_probe_req' | head -12"))
print(bsh("ubus list 2>/dev/null | grep -aiE 'probe|hostif|wifi|wsc' | head -10"))

print("\n== [4] template oracle (cmdu_from + sliding parser) ==")
d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
L4 = TEMPLATE[16:]
import datetime
print("template file mtime:", os.path.getmtime(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json") and datetime.datetime.fromtimestamp(os.path.getmtime(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json")).isoformat())
bsh("cat > /tmp/_tpl4.hex <<'H'\n%s\nH\nwc -c /tmp/_tpl4.hex" % L4.hex(), t=30)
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
local fh = io.open('/tmp/_tpl4.hex', 'r')
local hx = ''
if fh ~= nil then hx = fh:read('*a') or ''; fh:close() end
hx = hx:gsub('%s', '')
if hx == '' then print('EMPTY /tmp/_tpl4.hex'); return end
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c) ~= 'table' then print('cmdu_from failed: ' .. tostring(c)); return end
local v = c:get_tlv(11)
if type(v) ~= 'string' then print('vendor tlv type=' .. type(v)); return end
print('template vendor len=' .. #v)
for off = 1, math.min(64, #v) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, v:sub(off))
  if o and type(a1) == 'string' and type(a2) == 'string' then
    print('HIT@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
    print('CTR_SALT=' .. hexb(a2))
    local f1 = io.open('/tmp/_ctr_pk.hex', 'w'); f1:write(hexb(a1)); f1:close()
    local f2 = io.open('/tmp/_ctr_salt.hex', 'w'); f2:write(hexb(a2)); f2:close()
    print('saved /tmp/_ctr_pk.hex /tmp/_ctr_salt.hex')
    return
  end
end
print('NO parser hit on template vendor; head=' .. hexb(v):sub(1,96))
"""
print(bsh("cat > /tmp/_tpl.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_tpl.lua 2>&1; rm -f /tmp/_tpl.lua" % LUA, t=60))
print("-- oracle over i1905d's own VIE-table files (_vt*.hex) + _p4/_blob (authoritative, no wire) --")
LUA2 = r"""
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
local files = { '/tmp/_vt2412509065.hex', '/tmp/_p4.hex', '/tmp/_blob.hex' }
for _, fpath in ipairs(files) do
  local fh = io.open(fpath, 'r')
  if fh == nil then print(fpath .. ': (missing)'); end
  if fh ~= nil then
    local hx = (fh:read('*a') or ''):gsub('%s', '')
    fh:close()
    print('### ' .. fpath .. ' bytes=' .. (#hx//2) .. ' head=' .. hx:sub(1,48))
    local raw = hex2b(hx)
    local ok, c = pcall(i1905.cmdu_from, raw)
    print('  cmdu_from ok=' .. tostring(ok))
    if ok and type(c) == 'table' then
      local v = c:get_tlv(11)
      if type(v) == 'string' then
        print('  vendor len=' .. #v)
        for off = 1, math.min(96, #v) do
          local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, v:sub(off))
          if o and type(a1) == 'string' and type(a2) == 'string' then
            print('  HIT@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
            print('  CTR_SALT=' .. hexb(a2))
            local f1 = io.open('/tmp/_ctr_pk.hex', 'w'); f1:write(hexb(a1)); f1:close()
            local f2 = io.open('/tmp/_ctr_salt.hex', 'w'); f2:write(hexb(a2)); f2:close()
            print('  saved /tmp/_ctr_pk.hex + /tmp/_ctr_salt.hex')
            break
          end
        end
      else
        print('  vendor tlv type=' .. type(v))
      end
    end
  end
end
"""
print(bsh("cat > /tmp/_vt.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_vt.lua 2>&1; rm -f /tmp/_vt.lua" % LUA2, t=60))
print("-- pull back any extracted key material --")
print(bsh("for f in /tmp/_ctr_pk.hex /tmp/_ctr_salt.hex; do [ -e \"$f\" ] && echo \"### $f\" && cat \"$f\"; echo; done; echo (end)"))

print("\n== [5] live code + refresh ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
print(bsh("ubus call gl-mesh refresh_onbd_code 2>&1 | head -5"))
time.sleep(1)
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))

b.close()

print("\n== [6] PC ICS liveness: 5s sniff on Ethernet4 ==")
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np_ = r"C:\Program Files\Npcap\W64"
if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
try:
    from scapy.all import conf, sniff
    IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
    pk = sniff(iface=IF, count=20, timeout=5)
    print("frames in 5s:", len(pk))
    ctr = bytes.fromhex("9483c48fcbf7")
    i1905 = [bytes(p) for p in pk if len(bytes(p))>16 and bytes(p)[12:14]==b'\x89\x3a' and bytes(p)[6:12]==ctr]
    print("Beryl i1905 frames seen:", len(i1905), "-> ICS Beryl->PC liveness:", "OK" if i1905 else "DEAD (fire via Beryl-side TX instead)")
except Exception as e:
    print("sniff error:", e)
print("\nDONE")
