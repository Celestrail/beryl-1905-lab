"""DECISIVE pass. Answers: is code-join reachable, or do we flash?
[1] current gl-mesh PID age + its 'cntr has no pubkey' history (the blocker)
[2] trigger scan + 60s br-lan capture (bridge sees the TX multicast) + i1905d log correlation
[3] if 0x0004 captured -> Beryl module-parser oracle for CNTR_PUBKEY (no byte guessing)
[4] live onbd_code
Read-only except the tcpdump capture; no frames fired."""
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

print("== [1] current gl-mesh PID + its 'no pubkey' history ==")
pid = bsh("pidof gl-mesh").split()
pid = pid[0] if pid else "?"
print("current gl-mesh pid:", pid)
print("-- this pid: no-pubkey / cntr_init / broadcast lines --")
print(bsh("grep -a 'gl-mesh\\[%s\\]' /var/log/gl-mesh 2>/dev/null | grep -aiE 'no pubkey|cntr_init|skip auth|pubkey|broadcast' | tail -8" % pid))
print("-- this pid: last onboarding/scan lines --")
print(bsh("grep -a 'gl-mesh\\[%s\\]' /var/log/gl-mesh 2>/dev/null | grep -aiE 'onboard|scan|probe|agen_auth|candidate' | tail -8" % pid))

print("\n== [2] trigger + 60s br-lan capture ==")
bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1", t=20)
mi = bsh("wc -l < /var/log/i1905d.log").split()[0]
mg = bsh("wc -l < /var/log/gl-mesh").split()[0]
t0 = time.time()
print(bsh("( timeout 60 tcpdump -i br-lan -s 400 -c 3000 -w /tmp/_b4.pcap >/dev/null 2>&1 ); ls -la /tmp/_b4.pcap 2>/dev/null", t=80), "| %.0fs" % (time.time()-t0))

print("-- i1905d 0x0004 in window --")
print(bsh("tail -c +%s /var/log/i1905d.log | grep -ac '0x0004'; tail -c +%s /var/log/i1905d.log | grep -a '0x0004' | tail -4" % (int(mi)+1, int(mi)+1), t=20))
print("-- gl-mesh onboarding lines in window --")
print(bsh("tail -c +%s /var/log/gl-mesh | grep -aiE 'onboard|pubkey|probe|scan|candidate|agen_auth' | tail -6" % (int(mg)+1), t=20))

data = b""
try:
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=PW, timeout=20)
    _, so, _ = c.exec_command("cat /tmp/_b4.pcap")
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
    open(r"e:\backup-j-drive-20261126\novel-writing\beryl_br4.pcap","wb").write(data)
    os.environ.setdefault("ProgramFiles", r"C:\Program Files")
    np_ = r"C:\Program Files\Npcap\W64"
    if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
    from scapy.all import rdpcap
    pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_br4.pcap")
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
        print("CAPTURED 0x0004 len=%d" % len(live4))
    else:
        print("no 0x0004 on bridge in 60s")

print("\n== [3] module-parser oracle over captured 0x0004 ==")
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
if hx == '' then print('no 0x0004 data to parse'); return end
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok then print('cmdu_from failed: '..tostring(c)); return end
local v = c:get_tlv(11)
if type(v) ~= 'string' then print('vendor tlv type='..type(v)); return end
print('vendor len='..#v..' head='..hexb(v):sub(1,200))
local cand = {}
do local p=1 while p+6<=#v do
  local ty=v:byte(p); local ln=v:byte(p+1)*256+v:byte(p+2)
  cand[#cand+1]={tag='L1 ty='..ty..' ln='..ln, s=v:sub(p,p+5+ln)}; p=p+3+ln
end end
do local p=1 while p+2<=#v do
  if v:byte(p)==0xdd then local ln=v:byte(p+1); cand[#cand+1]={tag='L2@'..p, s=v:sub(p,p+2+ln)}; p=p+2+ln else p=p+1 end
end end
do local p=1 while p+5<=#v do
  local ty=v:byte(p+3); local ln=v:byte(p+4); cand[#cand+1]={tag='L3 ty='..ty..' ln='..ln, s=v:sub(p,p+5+ln)}; p=p+5+ln
end end
cand[#cand+1]={tag='WHOLE', s=v}
local hit=false
for _,cd in ipairs(cand) do
  local o,a1,a2 = pcall(onbd.parse_single_pubkey_vie, cd.s)
  if o and type(a1)=='string' and type(a2)=='string' then
    print(('HIT[%s] CTR_PUB=%s CTR_SALT=%s'):format(cd.tag, hexb(a1), hexb(a2))); hit=true
  end
end
if not hit then print('NO CNTR_PUBKEY hit -> controller has no usable keypair (confirms no-pubkey blocker)') end
"""
print(bsh("cat > /tmp/_orc3.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_orc3.lua 2>&1; rm -f /tmp/_orc3.lua" % LUA, t=60))

print("\n== [4] live onbd_code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

