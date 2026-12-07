"""Get Beryl's CNTR keypair deterministically.
[1] Is it PERSISTED on disk? (config/uci/odl/state files) - no timing race
[2] If not: trigger scan + 130s i1905-filtered in-box capture on eth1 (no -c cap) -> 0x0004
[3] Module-parser oracle over the captured 0x0004 vendor value
[4] Live onbd_code
Read-only except trigger + capture; no frames fired."""
import sys, os, time
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH

HOST, PW = "192.168.8.1", os.environ.get("GLPW", "__GLPW__")
b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] persisted keypair? ==")
print(bsh("cat /etc/config/gl-mesh 2>/dev/null | grep -aiE 'pub|key|salt|code' | head -10"))
print(bsh("ls -la /tmp/ 2>/dev/null | grep -aiE 'gl-|mesh|onbd|key' | head -12"))
print(bsh("for f in /tmp/gl-mesh* /tmp/_meshls.txt /tmp/_mn; do [ -e \"$f\" ] && echo \"### $f\" && head -c 500 \"$f\" 2>/dev/null; echo; done"))
print("-- any 64-hex x25519 blob in gl-mesh state/odl --")
print(bsh("grep -raohE '[0-9a-f]{64}' /etc/amx /etc/config/gl-mesh* /var/state 2>/dev/null | sort -u | head -6"))

print("\n== [2] trigger + 130s i1905-filtered capture on eth1 ==")
bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1", t=20)
t0 = time.time()
print(bsh("( timeout 130 tcpdump -i eth1 -s 400 'ether proto 0x893a' -w /tmp/_s4.pcap >/dev/null 2>&1 ); ls -la /tmp/_s4.pcap", t=150), "| %.0fs elapsed" % (time.time()-t0))
print("-- i1905d 0x0004 lines during window --")
print(bsh("grep -a '0x0004' /var/log/i1905d.log | tail -4"))

data = b""
try:
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=PW, timeout=20)
    _, so, _ = c.exec_command("cat /tmp/_s4.pcap")
    while True:
        ck = so.read(131072)
        if not ck: break
        data += ck
    c.close()
except Exception as e:
    print("pull failed:", e)
print("pcap bytes:", len(data))

live4 = None; types = {}
if data:
    open(r"e:\backup-j-drive-20261126\novel-writing\beryl_s4.pcap","wb").write(data)
    os.environ.setdefault("ProgramFiles", r"C:\Program Files")
    np_ = r"C:\Program Files\Npcap\W64"
    if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
    from scapy.all import rdpcap
    pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_s4.pcap")
    CTR = bytes.fromhex("9483c48fcbf7")
    for p in pkts:
        rb = bytes(p)
        if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
            t = int.from_bytes(rb[14:16], "big")
            types[t] = types.get(t, 0) + 1
            if t == 0x0004: live4 = rb[14:]
    print("Beryl i1905 by type:", {("0x%04x"%k): v for k,v in sorted(types.items())})
    if live4:
        open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex","w").write(live4.hex())
        print("CAPTURED 0x0004, L4 len=%d" % len(live4))
    else:
        print("STILL no 0x0004 on eth1 in 130s")

print("\n== [3] oracle over captured 0x0004 ==")
if live4:
    bsh("cat > /tmp/_live4b.hex <<'H'\n%s\nH\nwc -c /tmp/_live4b.hex" % live4.hex(), t=30)
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local hex2b = function(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local fh = io.open('/tmp/_live4b.hex','r')
local hx = (fh and fh:read('*a') or ''):gsub('%s','')
if fh then fh:close() end
if hx == '' then print('no 0x0004 to parse'); return end
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok then print('cmdu_from failed: '..tostring(c)); return end
local v = c:get_tlv(11)
if type(v) ~= 'string' then print('vendor tlv type='..type(v)); return end
print('vendor len='..#v)
-- candidate slices across every plausible VIE layout, incl. nested WLAN-EID (dd) bodies
local cand = {}
do local p=1 while p+6<=#v do  -- OUI(3)+TYPE(1)+LEN(2BE)+DATA
  local ty=v:byte(p); local ln=v:byte(p+1)*256+v:byte(p+2)
  cand[#cand+1]={tag='L1@'..(p-1)..' ty='..ty, s=v:sub(p,p+5+ln)}; p=p+3+ln
end end
do local p=1 while p+5<=#v do  -- OUI(3)+TYPE(1)+LEN(1)+DATA
  local ty=v:byte(p+3); local ln=v:byte(p+4)
  cand[#cand+1]={tag='L3@'..(p-1)..' ty='..ty, s=v:sub(p,p+5+ln)}; p=p+5+ln
end end
do local p=1 while p+2<=#v do  -- dd LEN ... (scan for EID)
  if v:byte(p)==0xdd then local ln=v:byte(p+1); cand[#cand+1]={tag='L2@'..(p-1), s=v:sub(p,p+2+ln)}; p=p+2+ln else p=p+1 end
end end
do local p=1 while p+2<=#v do  -- TYPE(1)+LEN(2BE)+DATA (OUI shared once)
  local ty=v:byte(p); local ln=v:byte(p+1)*256+v:byte(p+2)
  cand[#cand+1]={tag='L4@'..(p-1)..' ty='..ty, s=v:sub(p,p+3+ln)}; p=p+3+ln
end end
cand[#cand+1]={tag='WHOLE', s=v}
local hit=false
for _,cd in ipairs(cand) do
  local o,a1,a2 = pcall(onbd.parse_single_pubkey_vie, cd.s)
  if o and type(a1)=='string' and #a1==32 and type(a2)=='string' and #a2==32 then
    print(('HIT[%s] CTR_PUB=%s'):format(cd.tag, hexb(a1)))
    print(('      CTR_SALT=%s'):format(hexb(a2)))
    hit=true
  end
end
if not hit then print('NO 32+32 parser hit on any candidate slice') end
print('vendor head='..hexb(v):sub(1,120))
"""
print(bsh("cat > /tmp/_orc4.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_orc4.lua 2>&1; rm -f /tmp/_orc4.lua" % LUA, t=60))

print("\n== [4] live onbd_code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

