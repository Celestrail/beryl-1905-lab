"""DECISIVE PASS (last shot before firmware pivot):
A) i1905d in-box trace attempt (set_log+trace -> does it dump cntr_vies?)
B) tcpdump -w pcap on eth1 (during a scan) + raw-pull bytes over SSH + scapy parse
C) Beryl-side oracle: walk live 0x0004 vendor value with module parser (no guessing)
D) live onbd_code
If CNTR keypair found -> next pass builds+fires AGEN_AUTH. If not -> firmware."""
import sys, os, time, json
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH

HOST, PW = "192.168.8.1", os.environ.get("GLPW", "__GLPW__")
b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [A] i1905d trace dump attempt ==")
bsh("ubus call i1905d set_log '{\"path\":\"/tmp/_i1905d_tr.log\",\"level\":\"debug\"}' 2>&1 | head -2", t=20)
time.sleep(1)
bsh("ubus call i1905d trace 2>&1 | head -c 800", t=20)
time.sleep(2)
tr = bsh("head -c 2000 /tmp/_i1905d_tr.log 2>/dev/null", t=20)
print(tr if tr else "(no trace file)")
print("-- trace key-material hits --")
print(bsh("grep -aoiE '(cntr_vies|pubkey|salt|x25519|9483c4 01)[^,]{0,120}' /tmp/_i1905d_tr.log 2>/dev/null | head -10", t=20))

print("\n== [B] tcpdump pcap on eth1 (15s, during scan) ==")
bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1", t=20)
capstat = bsh("( timeout 15 tcpdump -i eth1 -c 400 -s 400 -w /tmp/_cap.pcap >/dev/null 2>/tmp/_td3.err ); "
               "echo exit=$?; ls -la /tmp/_cap.pcap 2>/dev/null; head -3 /tmp/_td3.err", t=30)
print(capstat)

# raw-pull pcap bytes over a fresh paramiko exec channel
try:
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=PW, timeout=20)
    _, stdout, _ = c.exec_command("cat /tmp/_cap.pcap")
    data = b""
    while True:
        chunk = stdout.read(131072)
        if not chunk: break
        data += chunk
    c.close()
except Exception as e:
    data = b""
    print("pcap pull FAILED:", e)
print("pcap bytes pulled:", len(data))

L4s = []
if data:
    open(r"e:\backup-j-drive-20261126\novel-writing\beryl_cap.pcap", "wb").write(data)
    os.environ.setdefault("ProgramFiles", r"C:\Program Files")
    np_ = r"C:\Program Files\Npcap\W64"
    if np_ not in os.environ.get("PATH", ""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
    from scapy.all import rdpcap
    pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_cap.pcap")
    CTR = bytes.fromhex("9483c48fcbf7")
    for p in pkts:
        rb = bytes(p)
        if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
            l4 = rb[14:]
            t = int.from_bytes(l4[:2], "big")
            L4s.append((t, l4))
    print("i1905 frames from Beryl in pcap:", len(L4s), "| by type:",
          {("0x%04x" % t): sum(1 for x,_ in L4s if x==t) for t,_ in set((t,None) for t,_ in L4s)})
    v4 = [l4 for t, l4 in L4s if t == 0x0004]
    if v4:
        open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex", "w").write(v4[-1].hex())
        print("NEWEST 0x0004 L4 len=%d saved _live4_l4.hex" % len(v4[-1]))
    else:
        print("no 0x0004 in capture")
else:
    print("(no capture data)")

print("\n== [C] Beryl-side oracle: parse live 0x0004 with module parser ==")
live4hex = ""
if os.path.exists(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex"):
    live4hex = open(r"e:\backup-j-drive-20261126\novel-writing\_live4_l4.hex").read().strip()
if live4hex:
    bsh("cat > /tmp/_live4b.hex <<'H'\n%s\nH\nwc -c /tmp/_live4b.hex" % live4hex, t=30)
LUA = r"""
package.path  = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd  = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local hexb = function(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local hex2b = function(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local fh = io.open('/tmp/_live4b.hex','r'); local hx = fh and (fh:read('*a') or ''):gsub('%s','') or ''; fh and fh:close()
if hx=='' then print('no live 0x0004 available'); return end
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok then print('cmdu_from failed: '..tostring(c)); return end
local v = c:get_tlv(11)
if type(v)~='string' then print('vendor tlv type='..type(v)); return end
print('vendor value len='..#v..' full='..hexb(v))
-- oracle: try every VIE candidate slice (all layouts) through the module parser
local cand = {}
-- L1 i1905 std: OUI(3)+TYPE(1)+LEN(2BE)+DATA
do local p=1
   while p+6<=#v do
     local ty=v:byte(p); local ln=v:byte(p+1)*256+v:byte(p+2)
     cand[#cand+1] = {tag='L1 ty='..ty..' ln='..ln, slice=v:sub(p, p+5+ln)}
     p = p + 3 + ln
   end end
-- L2 WLAN EID: dd LEN OUI(3) TYPE DATA
do local p=1
   while p+6<=#v do
     if v:byte(p)==0xdd then
       local ln=v:byte(p+1)
       cand[#cand+1] = {tag='L2 ln='..ln, slice=v:sub(p, p+2+ln)}
       p = p + 2 + ln
     else p = p + 1 end
   end end
-- L3 OUI+TYPE+LEN1
do local p=1
   while p+5<=#v do
     local ty=v:byte(p+3); local ln=v:byte(p+4)
     cand[#cand+1] = {tag='L3 ty='..ty..' ln='..ln, slice=v:sub(p, p+5+ln)}
     p = p + 5 + ln
   end end
-- also the whole vendor value itself
cand[#cand+1] = {tag='WHOLE', slice=v}
local hit = false
for i, cd in ipairs(cand) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, cd.slice)
  if o and type(a1)=='string' and type(a2)=='string' then
    print(('HIT[%s] pk=%s salt=%s'):format(cd.tag, hexb(a1), hexb(a2)))
    hit = true
  end
end
if not hit then print('no parse_single_pubkey_vie hit on any candidate slice') end
"""
print(bsh("cat > /tmp/_orc.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_orc.lua 2>&1; rm -f /tmp/_orc.lua" % LUA, t=60))

print("\n== [D] live onbd_code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))

b.close()
print("\nDONE")

