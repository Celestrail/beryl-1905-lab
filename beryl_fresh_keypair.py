"""ROUND: get the CURRENT controller keypair, decisively.
[1] is 0x0004 broadcasting NOW? (i1905d log tail + timestamp)
[2] if stalled -> /etc/init.d/gl-mesh restart (restarts i1905d+gl-mesh, re-runs
    cntr_init -> gen/load keypair + cntr_broadcast_pubkey; re-arms new_join_confirmed)
[3] 90s filtered eth1 capture -> current 0x0004
[4] extract CTR_PUBKEY+SALT via module parser (sliding offsets) -> /tmp files -> pull to PC
[5] refresh_onbd_code + read the live code (valid for the fire round)
NO frames fired this round."""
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

print("== [1] current 0x0004 broadcast state ==")
now = bsh("date +%H:%M:%S")
print("now:", now)
print("-- last 6 i1905d lines --")
print(bsh("tail -6 /var/log/i1905d.log"))
print("-- count of 0x0004 in the current log file --")
print(bsh("grep -ac '0x0004' /var/log/i1905d.log; ls -la --time-style=+%H:%M:%S /var/log/i1905d.log"))

# decide: if the last 0x0004 line is >3min old (or absent), restart the service
last04 = bsh("grep -a '0x0004' /var/log/i1905d.log | tail -1")
print("last 0x0004 line:", (last04 or "(none)")[:120])
need_restart = not last04 or "20:4" not in last04 and "20:5" not in last04 and "20:6" not in last04

print("\n== [2] gl-mesh service state ==")
bsh("uci get gl-mesh.@base[0].onboard 2>/dev/null; uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null; uci get gl-mesh.@base[0].enabled 2>/dev/null", t=20)
if need_restart:
    print("-> restarting gl-mesh service (re-runs cntr_init + re-arms onboarding flags)")
    bsh("/etc/init.d/gl-mesh restart 2>&1 | head -5", t=90)
    time.sleep(25)
    print("-- i1905d log tail after restart --")
    print(bsh("tail -8 /var/log/i1905d.log"))
    print("-- any 0x0004 since restart? --")
    print(bsh("grep -ac '0x0004' /var/log/i1905d.log"))
else:
    print("(0x0004 still recent; no restart)")

print("\n== [3] 90s filtered eth1 capture ==")
bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1", t=20)
t0 = time.time()
print(bsh("( timeout 90 tcpdump -i eth1 -s 400 'ether proto 0x893a' -w /tmp/_f4.pcap >/dev/null 2>&1 ); "
          "ls -la /tmp/_f4.pcap 2>/dev/null", t=120), "| %.0fs" % (time.time()-t0))

data = b""
try:
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=PW, timeout=20)
    _, so, _ = c.exec_command("cat /tmp/_f4.pcap")
    while True:
        ck = so.read(131072)
        if not ck: break
        data += ck
    c.close()
except Exception as e:
    print("pull fail:", e)
print("pcap bytes:", len(data))

new4 = None; types = {}
if data:
    open(r"e:\backup-j-drive-20261126\novel-writing\beryl_f4.pcap","wb").write(data)
    os.environ.setdefault("ProgramFiles", r"C:\Program Files")
    np_ = r"C:\Program Files\Npcap\W64"
    if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
    from scapy.all import rdpcap
    pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_f4.pcap")
    CTR = bytes.fromhex("9483c48fcbf7")
    for p in pkts:
        rb = bytes(p)
        if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
            t = int.from_bytes(rb[14:16], "big")
            types[t] = types.get(t, 0) + 1
            if t == 0x0004: new4 = rb[14:]
    print("Beryl i1905 by type:", {("0x%04x"%k): v for k,v in sorted(types.items())})
    if new4:
        open(r"e:\backup-j-drive-20261126\novel-writing\_f4_l4.hex","w").write(new4.hex())
        print("CURRENT 0x0004 L4 len=%d" % len(new4))
    else:
        print("STILL no 0x0004 after restart+90s")

print("\n== [4] keypair extraction (module parser, sliding offsets) ==")
if new4:
    bsh("cat > /tmp/_new4.hex <<'H'\n%s\nH\nwc -c /tmp/_new4.hex" % new4.hex(), t=30)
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
local fh = io.open('/tmp/_new4.hex','r')
if fh == nil then print('no /tmp/_new4.hex'); return end
local hx = (fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c) ~= 'table' then print('cmdu_from failed: ' .. tostring(c)); return end
local v = c:get_tlv(11)
if type(v) ~= 'string' then print('vendor tlv type=' .. type(v)); return end
print('vendor len=' .. #v .. ' head=' .. hexb(v):sub(1,80))
local found = false
for off = 1, math.min(96, #v - 8) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, v:sub(off))
  if o and type(a1) == 'string' and #a1 == 32 and type(a2) == 'string' and #a2 == 32 then
    print('HIT@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
    print('CTR_SALT=' .. hexb(a2))
    local f1 = io.open('/tmp/_ctr_pk.hex','w'); f1:write(hexb(a1)); f1:close()
    local f2 = io.open('/tmp/_ctr_salt.hex','w'); f2:write(hexb(a2)); f2:close()
    print('SAVED /tmp/_ctr_pk.hex + /tmp/_ctr_salt.hex')
    found = true
    break
  end
end
if not found then
  -- dump full vendor value for offline study
  print('NO HIT; full vendor=' .. hexb(v))
end
"""
print(bsh("cat > /tmp/_ex.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_ex.lua 2>&1; rm -f /tmp/_ex.lua" % LUA, t=60))
pk = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
print("CTR_PUB :", pk or "(none)")
print("CTR_SALT:", salt or "(none)")

print("\n== [5] refresh + read live code ==")
print(bsh("ubus call gl-mesh refresh_onbd_code 2>&1 | head -3"))
time.sleep(1)
code = bsh("ubus call gl-mesh status 2>/dev/null | grep -aoE '\"code\" *: *\"[0-9]+\"' | grep -aoE '[0-9]{4,8}' | head -1")
print("LIVE CODE:", code or "(none)")

b.close()
print("\nDONE")

