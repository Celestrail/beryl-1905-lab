"""Why did the 20:40 VENDOR frames not even show as i1905d RX? Empirical re-test:
- nft broute chain counters before/after (are the frames hitting the bridge filter?)
- re-fire 30s with VENDOR frames only
- grep ALL i1905d logs for the new mids (0xc1..) + dedup/duplicate lines
- gl-mesh agent-scan/vie lines in the window
"""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from scapy.all import Ether, Raw, sendp

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out

print("== [1] nft counters BEFORE ==")
print(bsh("nft -s list chain bridge ieee1905 broute 2>/dev/null | head -30"))

# fire vendor frames only
f193 = bsh("cat /tmp/_fz_193_vs.hex 2>/dev/null").strip()
f195 = bsh("cat /tmp/_fz_195_vs.hex 2>/dev/null").strip()
print("fr bytes:", len(f193)//2, len(f195)//2)
import glob as _g
# no scapy iface guess needed; reuse the confirmed one
from scapy.all import conf
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
F193 = Ether(dst="MAC_03", src="MAC_17", type=0x893a) / Raw(load=bytes.fromhex(f193))
F195 = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(f195))

stop = {"run": True}
sent = 0
def pump(secs):
    global sent
    end = time.time()+secs
    while stop["run"] and time.time() < end:
        try:
            sendp(F193, iface=IF, loop=0, verbose=False); sendp(F195, iface=IF, loop=0, verbose=False); sent += 2
        except Exception as e:
            print("send err", str(e)[:50])
        time.sleep(2)
p = threading.Thread(target=pump, args=(30,), daemon=True); p.start()
print("firing 30s...")
time.sleep(30)
stop["run"] = False
p.join(timeout=5)
print("sent:", sent)

print("== [2] nft counters AFTER ==")
print(bsh("nft -s list chain bridge ieee1905 broute 2>/dev/null | head -30"))

print("== [3] i1905d: ANY RX from beacons in the last ~2 min (all log files) + dedup lines ==")
print(bsh("grep -ahE '2026/12/05 20:(4[4-9]|5[0-5])' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -a 'RX src' | grep -aE 'ac:8f:a9|e0:1f:2b' | tail -6; "
          "echo '--- dedup/duplicate/drop lines ---'; "
          "grep -ahE 'duplicate|dedup|drop|reject' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | grep -a '20:4' | tail -8; "
          "echo '--- last 3 lines of current i1905d log ---'; tail -3 /var/log/i1905d.log; "
          "echo '--- newest rotated file ---'; ls -1t /tmp/log/i1905d.log.0* 2>/dev/null | head -2"))

print("== [4] gl-mesh in that window ==")
print(bsh("grep -aE '2026/12/05 20:(4[4-9]|5[0-5])' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | grep -aiE 'vie|agent|candidat|vendor' | tail -10; "
          "echo '--- newest gl-mesh rotated ---'; ls -1t /tmp/log/gl-mesh.0* 2>/dev/null | head -1"))

print("== [5] is i1905d subscribed to VENDOR (0x04000000) still? (client state) ==")
print(bsh("grep -ah 'client subscribe' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | tail -4"))
b.close()
print("DONE")

