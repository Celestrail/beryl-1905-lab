"""DEcisive: does Beryl's gl-mesh have a controller x25519 keypair NOW?
[1] current gl-mesh PID + age; recent 'cntr has no pubkey' vs success lines in current log
[2] i1905d: is a CNTR_PUBKEY VIE actually being broadcast? (its own log + a short
    triggered-scan capture filtered to 0x0004 only, on ALL live ifaces)
[3] query i1905d ubus for its keypair/cntr state if exposed
Read-only."""
import sys, os, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] current gl-mesh keypair state ==")
pid = bsh("pidof gl-mesh").split()
pid = pid[0] if pid else "(not running)"
print("gl-mesh pid:", pid)
print("-- current log: cntr_init / pubkey / skip-auth (last 15) --")
print(bsh("grep -aE 'cntr_init|pubkey|skip auth|no pubkey|gen_x25519' /var/log/gl-mesh 2>/dev/null | tail -15"))
print("-- current log: most recent 12 onboarding lines --")
print(bsh("tail -12 /var/log/gl-mesh 2>/dev/null | grep -avE 'dm:object|WLD-SYNC|AMX'"))

print("\n== [2] i1905d: CNTR_PUBKEY broadcast? ==")
print("-- recent 0x0004 in i1905d log --")
print(bsh("grep -a '0x0004' /var/log/i1905d.log 2>/dev/null | tail -4"))
print("-- i1905d log mtime (is it still writing?) --")
print(bsh("ls -la --time-style=+%H:%M:%S /var/log/i1905d.log 2>/dev/null; date +%H:%M:%S"))
# trigger a scan, then watch i1905d for a 0x0004 on the live ifaces
print("-- trigger scan + 20s, count 0x0004 on ra0/rax0/rax3/eth1 --")
bsh("ubus call gl-mesh trigger_onbd_scan >/dev/null 2>&1", t=20)
mark = bsh("wc -l < /var/log/i1905d.log").split()[0]
time.sleep(18)
new = bsh("tail -c +%s /var/log/i1905d.log | grep -ac '0x0004' % " % ((int(mark)+1)))
print("0x0004 lines in last 18s:", new)
print("sample:", bsh("tail -c +%s /var/log/i1905d.log | grep -a '0x0004' | tail -3" % (int(mark)+1)))

print("\n== [3] i1905d ubus keypair state ==")
print(bsh("ubus -v call i1905d trace 2>&1 | grep -aiE 'pubkey|cntr|key|vie' | head -10"))
print(bsh("ubus call i1905d ifaces 2>&1 | grep -aE 'ifname|up' | head -12"))

b.close()
print("\nDONE")
