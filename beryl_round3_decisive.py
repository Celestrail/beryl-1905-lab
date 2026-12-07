"""ROUND (read-only except i1905d restart + capture):
[1] i1905.lua: source or bytecode? If source -> exact vendor-VIE build/parse code
[2] gl-mesh 'subscribe_probe_req' target (WiFi probe vs i1905 event) + 'probe:' log history
[3] i1905d restart (procd respawn) + 60s in-box capture -> current 0x0004
[4] fixed layout oracle over captured 0x0004 AND _p4.hex -> CTR_PUBKEY+SALT
[5] live onbd_code"""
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

print("== [1] i1905.lua source check ==")
kind = bsh("head -c 20 /usr/local/lib/lua/5.4/gl/mesh/i1905.lua | od -A n -t x1 | head -1")
print("magic:", kind)
if "19" not in kind and "27" not in kind[:6]:
    print("TEXT source! vendor VIE build/parse region:")
    print(bsh("grep -an 'vendor\\|OUI\\|VIE\\|0xdd\\|WLAN' /usr/local/lib/lua/5.4/gl/mesh/i1905.lua | head -30"))
    print(bsh("sed -n '1,60p' /usr/local/lib/lua/5.4/gl/mesh/i1905.lua"))
    # dump the function that builds vendor VIEs (search for 0xdd packing)
    print(bsh("grep -an 'pack\\|char(221)\\|\\\\\\\\xdd\\|eid' /usr/local/lib/lua/5.4/gl/mesh/i1905.lua | head -20"))

print("\n== [2] probe transport target ==")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiB3 -A6 'subscribe_probe_req' | head -30"))
print("-- ever any 'probe:' event lines in gl-mesh log (current + rotated)? --")
print(bsh("grep -ah 'probe:' /var/log/gl-mesh /tmp/log/gl-mesh.* 2>/dev/null | tail -5; echo (end)"))

print("\n== [3] i1905d restart + fresh 0x0004 ==")
ipid = bsh("pidof i1905d").split()[0] if bsh("pidof i1905d") else "?"
print("i1905d pid before:", ipid)
bsh("kill %s 2>/dev/null; sleep 4; pidof i1905d || echo NOT-RESPAWNED" % ipid, t=20)
newpid = bsh("pidof i1905d")
print("i1905d pid now:", newpid if newpid else "(not respawned -> will need gl-mesh restart)")
if newpid:
    bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1", t=20)
    t0 = time.time()
    print(bsh("( timeout 60 tcpdump -i eth1 -s 400 'ether proto 0x893a' -w /tmp/_r4.pcap >/dev/null 2>&1 ); ls -la /tmp/_r4.pcap 2>/dev/null", t=80), "| %.0fs" % (time.time()-t0))
    data = b""
    try:
        c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(HOST, username="root", password=PW, timeout=20)
        _, so, _ = c.exec_command("cat /tmp/_r4.pcap")
        while True:
            ck = so.read(131072)
            if not ck: break
            data += ck
        c.close()
    except Exception as e:
        print("pull fail:", e)
    print("pcap bytes:", len(data))
    if data:
        open(r"e:\backup-j-drive-20261126\novel-writing\beryl_r4.pcap","wb").write(data)
        os.environ.setdefault("ProgramFiles", r"C:\Program Files")
        np_ = r"C:\Program Files\Npcap\W64"
        if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
        from scapy.all import rdpcap
        pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_r4.pcap")
        CTR = bytes.fromhex("9483c48fcbf7")
        types = {}
        new4 = None
        for p in pkts:
            rb = bytes(p)
            if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
                t = int.from_bytes(rb[14:16], "big")
                types[t] = types.get(t, 0) + 1
                if t == 0x0004: new4 = rb[14:]
        print("i1905 by type:", {("0x%04x"%k): v for k,v in sorted(types.items())})
        if new4:
            open(r"e:\backup-j-drive-20261126\novel-writing\_r4_l4.hex","w").write(new4.hex())
            bsh("cat > /tmp/_new4.hex <<'H'\n%s\nH" % new4.hex(), t=30)
            print("CURRENT 0x0004 captured, len=%d" % len(new4))
        else:
            print("no 0x0004 after i1905d restart -> controller likely has NO keypair")
    print("-- i1905d log after restart --")
    print(bsh("grep -a '0x0004' /var/log/i1905d.log | tail -4; tail -4 /var/log/i1905d.log"))

print("\n== [4] layout oracle (fixed) over _p4.hex + _new4.hex ==")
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
local OUI = hex2b('9483c4')

local function try_parse_all(v, label)
  print('  ' .. label .. ': vendor len=' .. #v .. ' head=' .. hexb(v):sub(1,64))
  local done = false
  -- every model x every start offset, feeding parse_single_pubkey_vie
  for off = 1, math.min(40, #v - 10) do
    local seg = v:sub(off)
    local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, seg)
    if o and type(a1) == 'string' and #a1 == 32 and type(a2) == 'string' and #a2 == 32 then
      print('HIT@' .. (off-1) .. ' CTR_PUB=' .. hexb(a1))
      print('CTR_SALT=' .. hexb(a2))
      local f1 = io.open('/tmp/_ctr_pk.hex', 'w'); f1:write(hexb(a1)); f1:close()
      local f2 = io.open('/tmp/_ctr_salt.hex', 'w'); f2:write(hexb(a2)); f2:close()
      print('SAVED keypair files')
      done = true
      break
    end
  end
  if not done then print('  no parse hit from any offset') end
end

local files = {}
table.insert(files, {tag = '_p4.hex (23:19)', fpath = '/tmp/_p4.hex'})
table.insert(files, {tag = '_new4.hex (current)', fpath = '/tmp/_new4.hex'})
for _, e in ipairs(files) do
  print('### ' .. e.tag)
  local fh = io.open(e.fpath, 'r')
  if fh == nil then print('  (missing)') end
  if fh ~= nil then
    local hx = (fh:read('*a') or ''):gsub('%s', '')
    fh:close()
    local raw = hex2b(hx)
    local ok, c = pcall(i1905.cmdu_from, raw)
    if not ok or type(c) ~= 'table' then print('  cmdu_from failed: ' .. tostring(c)) end
    if ok then
      local v = c:get_tlv(11)
      if type(v) == 'string' then try_parse_all(v, e.tag) end
    end
  end
end
"""
print(bsh("cat > /tmp/_walk2.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_walk2.lua 2>&1; rm -f /tmp/_walk2.lua" % LUA, t=90))
print("-- pull keypair files --")
print(bsh("for f in /tmp/_ctr_pk.hex /tmp/_ctr_salt.hex; do [ -e \"$f\" ] && echo \"### $f\" && cat \"$f\"; echo; done; echo (end)"))

print("\n== [5] live code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

