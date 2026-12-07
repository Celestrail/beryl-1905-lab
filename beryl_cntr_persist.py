"""Step 1: find Beryl's CNTR x25519 keypair (persisted?) + read live onbd_code.
Bounded commands only; no scan trigger, no frames."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] where does gl-mesh persist cntr_vies? ==")
print(bsh("ls -la /tmp/gl-mesh* /tmp/_mesh* /var/state/gl-mesh* /var/lib/gl-mesh* 2>/dev/null | head -15"))
print(bsh("find /tmp /var/state /var/lib -maxdepth 2 -newer /etc/config -iname '*mesh*' 2>/dev/null | head -15"))
print("-- grep any 64-hex (x25519) blob in gl-mesh-ish files --")
print(bsh("for f in /tmp/_meshls.txt /tmp/gl-mesh.* /var/state/gl-mesh* /etc/amx/*; do [ -e \"$f\" ] && echo \"### $f\" && grep -aoE '[0-9a-f]{64}' \"$f\" 2>/dev/null | head -4; done"))

print("\n== [2] gl-mesh ubus config: any key material / bbss ifname ==")
print(bsh("ubus call gl-mesh config 2>&1 | grep -aiE 'pub|priv|key|salt|bbss|backhaul|code' | head -12"))

print("\n== [3] live onbd_code + scan state now ==")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aE '\"code\"|remain|onbd_scan|node_add' | head -6"))

print("\n== [4] gl-mesh log: any 'probe:' / auth lines ever (whole log) ==")
print(bsh("grep -an 'probe' /var/log/gl-mesh | tail -10; echo --; grep -ac 'PRECONFIG-CANDIDATE' /var/log/gl-mesh"))

b.close()
print("\nDONE")
