"""FINAL PRE-INJECTION ROUND: get everything the virtual-STA AGEN_AUTH injection
(option 2) needs, without more guessing.
[1] tcpdump rax3 25s -> Beryl's OWN AP beacon -> find dd88 9483c4 01 WLAN EID
    -> parse_single_pubkey_vie (calibrated: this is EXACTLY the dd88 form the
    parser's sentinel produced) -> CTR_PUBKEY + CTR_SALT
[2] bbss wiring: iw dev rax3/ra0 info (BSSID/SSID/ch) + uci wireless keys for bbss
[3] i1905d binary: does it publish X_PRPLWARE agent-info (AMX) for i1905 frames?
[4] live onbd_code
Read-only; no injections."""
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

print("== [1] rax3 beacon capture (25s) -> dd88 9483c4 01 EID ==")
print(bsh("( timeout 25 tcpdump -i rax3 -s 512 -c 400 -w /tmp/_bc.pcap >/dev/null 2>&1 ); "
          "ls -la /tmp/_bc.pcap 2>/dev/null; grep -ac '0x0004' /var/log/i1905d.log", t=60))
data = pull("/tmp/_bc.pcap")
print("pcap bytes:", len(data))
beacon_eid = None
if data:
    open(r"e:\backup-j-drive-20261126\novel-writing\beryl_beacon.pcap","wb").write(data)
    os.environ.setdefault("ProgramFiles", r"C:\Program Files")
    np_ = r"C:\Program Files\Npcap\W64"
    if np_ not in os.environ.get("PATH",""): os.environ["PATH"] = np_ + ";" + os.environ.get("PATH","")
    from scapy.all import rdpcap
    pkts = rdpcap(r"e:\backup-j-drive-20261126\novel-writing\beryl_beacon.pcap")
    nb = 0
    for p in pkts:
        rb = bytes(p)
        if len(rb) < 22 or rb[12:14] != b"\xff\x88":   # management frames
            continue
        nb += 1
        # find dd88 9483c4 01 in the payload (beacon: type=0x80, action=0)
        if rb[15:17] in (b"\x00\x00", b"\x01\x00"):   # beacon or probe response
            idx = rb.find(bytes.fromhex("dd889483c401"))
            if idx < 0:
                idx = rb.find(bytes.fromhex("dd88"))
            if idx >= 0:
                eid = rb[idx:idx+9]
                if eid[0:1] == b"\xdd" and rb[idx+2:idx+5] == bytes.fromhex("9483c4") and rb[idx+5:idx+6] == b"\x01":
                    beacon_eid = rb[idx:idx+2+eid[1]]   # full dd LEN ... element
                    print("dd88 9483c4 01 EID found at byte %d, element len=%d" % (idx, eid[1]))
                    print("EID hex:", beacon_eid.hex())
                    break
    print("mgmt frames seen:", nb, "| EID captured:", beacon_eid is not None)

print("\n== [2] bbss wiring ==")
print(bsh("iw dev rax3 info 2>/dev/null | head -8; echo ---; iw dev ra0 info 2>/dev/null | head -8"))
print("-- bbss SSID/keys from wireless config --")
print(bsh("uci show wireless 2>/dev/null | grep -aiE 'ssid|encryption|key|ifname' | grep -aviE 'guest|iot' | head -20"))

print("\n== [3] i1905d AMX agent-info emission? ==")
print(bsh("strings /usr/sbin/i1905d 2>/dev/null | grep -aiE 'X_PRPLWARE|agent.info|amx|publish|ubus' | sort -u | head -12"))
print("-- gl-mesh: where cntr_handle_probe_event gets its events (ubus method names) --")
print(bsh("strings /usr/sbin/gl-mesh 2>/dev/null | grep -aiE 'X_PRPLWARE|Agent\\.Info|probe' | sort -u | head -12"))

print("\n== [4] parse EID on Beryl (module parser, dd88 form = calibrated) ==")
if beacon_eid:
    bsh("cat > /tmp/_eid.hex <<'H'\n%s\nH\nwc -c /tmp/_eid.hex" % beacon_eid.hex(), t=30)
LUA = r"""
package.path = '/usr/local/lib/lua/5.4/?.lua;' .. package.path
package.cpath = '/usr/local/lib/lua/5.4/?.so;' .. package.cpath
local onbd = require 'gl.mesh.onbd'
local function hexb(s) if type(s)~='string' then return 'NA('..tostring(s)..')' end
  local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
local function hex2b(h) return (h:gsub('%x%x', function(c) return string.char(tonumber(c,16)) end)) end
local fh = io.open('/tmp/_eid.hex','r')
local hx = (fh and fh:read('*a') or ''):gsub('%s','')
if fh then fh:close() end
if hx == '' then print('no EID captured this round'); return end
local eid = hex2b(hx)
print('EID bytes=' .. #eid .. ' head=' .. hexb(eid):sub(1,24))
-- slide parse_single_pubkey_vie over dd88 element offsets
local found = false
for off = 1, math.min(#eid - 40, 20) do
  local o, a1, a2 = pcall(onbd.parse_single_pubkey_vie, eid:sub(off))
  if o and type(a1)=='string' and #a1==32 and type(a2)=='string' and #a2==32 then
    print('HIT@' .. (off-1) .. ' CTR_PUBKEY=' .. hexb(a1))
    print('CTR_SALT=' .. hexb(a2))
    io.open('/tmp/_ctr_pk.hex','w'):write(hexb(a1))
    io.open('/tmp/_ctr_salt.hex','w'):write(hexb(a2))
    found = true; break
  end
end
if not found then
  print('no hit; EID full = ' .. hexb(eid))
end
"""
print(bsh("cat > /tmp/_pe.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_pe.lua 2>&1; rm -f /tmp/_pe.lua" % LUA, t=60))
pk = bsh("cat /tmp/_ctr_pk.hex 2>/dev/null").strip()
salt = bsh("cat /tmp/_ctr_salt.hex 2>/dev/null").strip()
print("CTR_PUB :", pk or "(none)")
print("CTR_SALT:", salt or "(none)")
if pk and salt:
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_pk.hex","w").write(pk)
    open(r"e:\backup-j-drive-20261126\novel-writing\_ctr_salt.hex","w").write(salt)
    print("keypair saved to PC")

print("\n== live code ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain' | head -3"))
b.close()
print("\nDONE")

