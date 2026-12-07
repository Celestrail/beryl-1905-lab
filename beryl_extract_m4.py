"""Extract CTR keypair from the ALREADY-captured /tmp/_m4.pcap (post-20:56-restart 0x0004).
[1] pull _m4.pcap (90s filtered eth1 capture from last round)
[2] find 0x0004 L4, push to Beryl, run sliding-offset module parser
[3] if /tmp/_m4 had none, fallback: capture on RAX3 (radio) 60s during idle re-broadcast
Read-only except the optional radio capture."""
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
        c.close()
        return data
    except Exception as e:
        print("pull fail:", e); return b""

os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np_ = r"C:\Program Files\Npcap\W64"
if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
from scapy.all import rdpcap

new4 = None
for cand in ("/tmp/_m4.pcap",):
    pass
# it's on Beryl; pull it
print("== [1] pull _m4.pcap ==")
data = pull("/tmp/_m4.pcap")
print("pcap bytes:", len(data))
if data:
    open(r"e:\backup-j-drive-20261126\novel-writing\beryl_m4_pull.pcap","wb").write(data)
    pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_m4_pull.pcap")
    CTR = bytes.fromhex("9483c48fcbf7")
    types = {}
    for p in pkts:
        rb = bytes(p)
        if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
            t = int.from_bytes(rb[14:16], "big")
            types[t] = types.get(t, 0) + 1
            if t == 0x0004: new4 = rb[14:]
    print("i1905 by type:", {("0x%04x"%k): v for k,v in sorted(types.items())})
    if new4:
        print("FOUND 0x0004 in _m4.pcap, L4 len=%d" % len(new4))
        bsh("cat > /tmp/_new4.hex <<'H'\n%s\nH\nwc -c /tmp/_new4.hex" % new4.hex(), t=30)
    else:
        print("no 0x0004 in _m4.pcap -> radio capture fallback")
        # capture on rax3 (the backhaul 5g radio, up on ch149)
        print(bsh("( timeout 60 tcpdump -i rax3 -s 400 'ether proto 0x893a' -w /tmp/_rx4.pcap >/dev/null 2>&1 ); "
                  "ls -la /tmp/_rx4.pcap 2>/dev/null", t=80), "| radio rax3 60s")
        data2 = pull("/tmp/_rx4.pcap")
        print("rax3 pcap bytes:", len(data2))
        if data2:
            open(r"e:\backup-j-drive-20261126\novel-writing\beryl_rx4.pcap","wb").write(data2)
            pkts2 = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_rx4.pcap")
            for p in pkts2:
                rb = bytes(p)
                if len(rb) > 16 and rb[12:14] == b"\x89\x3a" and rb[6:12] == CTR:
                    t = int.from_bytes(rb[14:16], "big")
                    types[t] = types.get(t, 0) + 1
                    if t == 0x0004: new4 = rb[14:]
            print("rax3 i1905 by type:", {("0x%04x"%k): v for k,v in sorted(types.items())})
            if new4:
                print("FOUND 0x0004 on rax3, L4 len=%d" % len(new4))
                bsh("cat > /tmp/_new4.hex <<'H'\n%s\nH\nwc -c /tmp/_new4.hex" % new4.hex(), t=30)

print("\n== [2] module-parser oracle over _new4 ==")
if new4:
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
        print('SAVED keypair files')
        found = true
        break
      end
    end
    if not found then
      print('no sliding hit; full vendor value for offline decode:')
      print(hexb(v))
    end
    """
    print(bsh("cat > /tmp/_exm.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_exm.lua 2>&1; rm -f /tmp/_exm.lua" % LUA, t=60))
    pk = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
    salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
    print("CTR_PUB :", pk or "(none)")
    print("CTR_SALT:", salt or "(none)")
    if pk and salt:
        open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_pk.hex","w").write(pk)
        open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_salt.hex","w").write(salt)
        print("keypair saved to PC workspace")

print("\n== [3] live code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

