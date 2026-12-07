"""Option-2 keypair grab, targeted: restart i1905d so the 0x0004 CNTR_PUBKEY burst
refires; capture on eth1+ra0+rax0+rax3 in parallel for ~25s; then parse the
CNTR_PUBKEY VIE on Beryl with its own module, cross-check vs the _p4.hex I already hold.
Read-only (capture + parse); no i1905 frames FIRED."""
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

def pull(path):
    try:
        c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(HOST, username="root", password=PW, timeout=20)
        _, so, _ = c.exec_command("cat %s" % path)
        data = b""
        while True:
            ck = so.read(131072)
            if not ck: break
            data += ck
        c.close(); return data
    except Exception as e:
        print("pull fail:", e); return b""

print("== [1] restart i1905d to refire the 0x0004 burst ==")
oldpid = bsh("pidof i1905d").split()[0] if bsh("pidof i1905d") else "?"
print("i1905d pid before:", oldpid)
# start parallel tcpdump on all 4 i1905 ifaces, THEN restart i1905d, capture ~25s
bsh("rm -f /tmp/_k_eth1.pcap /tmp/_k_ra0.pcap /tmp/_k_rax0.pcap /tmp/_k_rax3.pcap", t=20)
capture_cmd = (
    "for IF in eth1 ra0 rax0 rax3; do "
    "  ( timeout 25 tcpdump -i $IF -s 400 'ether proto 0x893a' -w /tmp/_k_$IF.pcap >/dev/null 2>&1 & ) ; "
    "done; "
    "sleep 2; "
    "kill %s 2>/dev/null; sleep 3; "   # kill old i1905d; procd respawns -> new burst
    "NEWPID=$(pidof i1905d); echo respawned_pid=$NEWPID; "
    "sleep 25; "
    "ls -la /tmp/_k_eth1.pcap /tmp/_k_ra0.pcap /tmp/_k_rax0.pcap /tmp/_k_rax3.pcap 2>/dev/null"
    % oldpid)
print(bsh(capture_cmd, t=60))
print("-- i1905d 0x0004 burst in this window --")
print(bsh("grep -a '0x0004' /var/log/i1905d.log | tail -4"))

print("\n== [2] pull each iface pcap, find a 0x0004 ==")
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np_ = r"C:\Program Files\Npcap\W64"
if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
from scapy.all import rdpcap
CTR = bytes.fromhex("9483c48fcbf7")
best4 = None; bestif = None
for ifn in ("eth1","ra0","rax0","rax3"):
    data = pull("/tmp/_k_%s.pcap" % ifn)
    if not data:
        print("  %s: no pcap" % ifn); continue
    open(r"e:\backup-j-drive-20261126\novel-writing\_k_%s.pcap"%ifn,"wb").write(data)
    try:
        pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\_k_%s.pcap"%ifn)
    except Exception as e:
        print("  %s: read fail %s" % (ifn, e)); continue
    types = {}; got = None
    for p in pkts:
        rb = bytes(p)
        if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
            t = int.from_bytes(rb[14:16], "big")
            types[t] = types.get(t,0)+1
            if t == 0x0004: got = rb[14:]
    print("  %s: bytes=%d i1905 types=%s" % (ifn, len(data),
          {("0x%04x"%k):v for k,v in sorted(types.items())} or "{none}"))
    if got:
        best4 = got; bestif = ifn
if best4:
    open(r"e:\backup-j-drive-20261126\novel-writing\_new4_l4.hex","w").write(best4.hex())
    bsh("cat > /tmp/_new4.hex <<'H'\n%s\nH\nwc -c /tmp/_new4.hex" % best4.hex(), t=30)
    print("  -> captured 0x0004 on %s, L4 len=%d" % (bestif, len(best4)))
else:
    print("  -> NO 0x0004 on any iface this window; will fall back to _p4.hex (already held)")

print("\n== [3] parse CNTR_PUBKEY from the freshest 0x0004 on Beryl (module) ==")
# Beryl already has _p4.hex; use _new4 if we got one, else _p4
src = "new4" if best4 else "p4"
LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local i1905 = require 'gl.mesh.i1905'
local function hexb(s) if type(s)~='string' then return 'NA' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x',s:byte(i)) end return table.concat(t) end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local which = 'SRC'
local fpath = which=='new4' and '/tmp/_new4.hex' or '/tmp/_p4.hex'
print('parsing ' .. fpath)
local fh = io.open(fpath,'r')
if fh == nil then print('  (missing)'); return end
local hx = (fh:read('*a') or ''):gsub('%s',''); fh:close()
local raw = hex2b(hx)
local ok, c = pcall(i1905.cmdu_from, raw)
if not ok or type(c) ~= 'table' then print('  cmdu_from failed: ' .. tostring(c)); return end
local v = c:get_tlv(11)
if type(v) ~= 'string' then print('  vendor tlv type=' .. type(v)); return end
print('  vendor TLV len=' .. #v)
print('  vendor full=' .. hexb(v))
-- The whole vendor value IS the CNTR_PUBKEY WLAN-EID element (dd 48 9483c4 01 01 ...pk... 02 40 ...salt...).
-- Try parse_single_pubkey_vie on progressively trimmed slices (it expects the single pubkey VIE).
local found = false
for start = 1, math.min(#v, 12) do
  local slice = v:sub(start)
  local o, pk, salt = pcall(onbd.parse_single_pubkey_vie, slice)
  if o and type(pk)=='string' and type(salt)=='string' then
    print(('HIT@%d CTR_PUBKEY=%s'):format(start, hexb(pk)))
    print(('       CTR_SALT  =%s'):format(hexb(salt)))
    io.open('/tmp/_ctr_pk.hex','w'):write(hexb(pk))
    io.open('/tmp/_ctr_salt.hex','w'):write(hexb(salt))
    print('saved /tmp/_ctr_pk.hex + /tmp/_ctr_salt.hex')
    found = true; break
  end
end
if not found then
  print('no slice hit; also trying the raw vendor value directly')
  local o,pk,salt = pcall(onbd.parse_single_pubkey_vie, v)
  print('  direct -> ok=' .. tostring(o) .. ' ' .. tostring(pk and hexb(pk) or pk) .. ' ' .. tostring(salt and hexb(salt) or salt))
end
"""
LUA = LUA.replace("'SRC'", "'%s'" % src)
print(bsh("cat > /tmp/_kp.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_kp.lua 2>&1; rm -f /tmp/_kp.lua" % LUA, t=60))
print("-- pull extracted keypair --")
pk = pull("/tmp/_ctr_pk.hex"); salt = pull("/tmp/_ctr_salt.hex")
print("CTR_PUBKEY :", (pk.decode().strip() if pk else "(none)"))
print("CTR_SALT   :", (salt.decode().strip() if salt else "(none)"))

print("\n== [4] live onbd_code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

