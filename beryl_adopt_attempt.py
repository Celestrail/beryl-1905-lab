"""Instrumented adopt attempt.
[1] mark log positions (gl-mesh + i1905d) on Beryl
[2] trigger onbd scan via ubus
[3] fire AP_AUTOCONFIGURATION_SEARCH frames (template method, Ethernet4) from both beacon MACs
[4] wait for scan end, read log delta -> did the onbd layer see ANY candidate?
"""
import os, sys, json, time, random, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sendp
from beryl_ssh import BerylSSH

d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
TEMPLATE = bytes.fromhex(d["i1905_mcast"][0][3])
assert int.from_bytes(TEMPLATE[12:14],"big")==0x893A
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("iface:", IF, "| template len:", len(TEMPLATE))

MCAST = bytes.fromhex("0180c2000013")
SEARCH = 0x0007
BEACONS = [("193","MAC_17"), ("195","MAC_24")]

def make_frame(mac):
    macb = bytes.fromhex(mac.replace(":",""))
    f = bytearray(TEMPLATE)
    f[0:6]  = MCAST
    f[6:12] = macb
    f[12:14] = (0x893a).to_bytes(2,"big")
    f[16:18] = SEARCH.to_bytes(2,"big")
    f[18:20] = random.randint(0,65535).to_bytes(2,"big")
    return bytes(f)

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("\n== [1] mark log positions ==")
m1 = bsh("wc -c < /var/log/gl-mesh 2>/dev/null").split()[0]
m2 = bsh("wc -c < /var/log/i1905d.log 2>/dev/null").split()[0]
print("gl-mesh mark:", m1, "| i1905d mark:", m2)

print("\n== [2] trigger onbd scan ==")
print(bsh("ubus call gl-mesh trigger_onbd_scan 2>&1"))
print("scan status:", bsh("ubus call gl-mesh onbd_scan_status 2>&1"))

print("\n== [3] fire frames during window (10 rounds x 2 MACs, 3s apart) ==")
t0 = time.time()
for rnd in range(10):
    for lbl, mac in BEACONS:
        try:
            sendp(make_frame(mac), iface=IF, loop=0, verbose=False)
        except Exception as e:
            print("send err:", str(e)[:60])
    print("  round %d fired (%.0fs)" % (rnd+1, time.time()-t0))
    time.sleep(3)

print("\n== [4] wait for scan end ==")
for i in range(16):
    time.sleep(8)
    st = bsh("ubus call gl-mesh onbd_scan_status 2>&1")
    print("  [%2ds] %s" % (i*8+8, st.replace("\n"," ")))
    if "idle" in st or "fail" in st or "success" in st:
        if i > 2:
            break

print("\n== [5] gl-mesh log delta (everything since mark) ==")
print(bsh("tail -c +%d /var/log/gl-mesh 2>/dev/null | head -c 8000" % (int(m1)+1)))

print("\n== [6] i1905d log delta ==")
print(bsh("tail -c +%d /var/log/i1905d.log 2>/dev/null | head -c 4000" % (int(m2)+1)))

b.close()
print("\nDONE")

