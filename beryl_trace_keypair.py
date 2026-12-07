"""Ask Beryl for its own CNTR keypair (no PC capture):
[1] ubus trace dumps from i1905d + gl-mesh -> cntr_vies / pubkey / 64-hex
[2] rotated gl-mesh logs: 'no pubkey' / cntr_init history
[3] tcpdump presence on Beryl (in-box capture fallback on eth1)"""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] i1905d trace ==")
t1 = bsh("ubus call i1905d trace 2>&1 | head -c 4000", t=30)
print(t1)
print("\n-- i1905d trace: pubkey-ish hits --")
print(bsh("ubus call i1905d trace 2>/dev/null | grep -aoiE '(pubkey|salt|vie|cntr_vies|9483c4)[^,]{0,160}' | head -15", t=30))

print("\n== gl-mesh trace ==")
print(bsh("ubus call gl-mesh trace 2>&1 | head -c 4000", t=30))
print("-- gl-mesh trace: key material hits --")
print(bsh("ubus call gl-mesh trace 2>/dev/null | grep -aoiE '(cntr_vies|pubkey|privkey|salt|x25519|9483c4)[^,]{0,160}' | head -15", t=30))

print("\n== [2] 'no pubkey' / cntr_init history (current + rotated logs) ==")
print(bsh("grep -aiE 'no pubkey|cntr_init|skip auth|gen_x25519' /var/log/gl-mesh | tail -8; for f in /tmp/log/gl-mesh.* ; do echo \"### $f\"; grep -aiE 'no pubkey|cntr_init|skip auth' \"$f\" 2>/dev/null | tail -3; done", t=60))

print("\n== [3] tcpdump available? ==")
print(bsh("which tcpdump 2>/dev/null; ls /usr/sbin/tcpdump /usr/bin/tcpdump 2>/dev/null; opkg list-installed 2>/dev/null | grep -aiE 'tcpdump|netx|nmap' | head -4"))

b.close()
print("\nDONE")
