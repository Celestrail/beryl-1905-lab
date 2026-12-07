"""Find Beryl's controller x25519 keypair ON DISK (skip all wire capture).
If the keypair is persisted, I read it directly -> no 0x0004 extraction needed.
Also: does gl-mesh/i1905d write any key file at init? Watch /var /tmp /etc writes.
Read-only + a restart to watch new writes."""
import sys, os, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] full-disk search: files that look like a controller keypair ==")
print("-- any file whose name mentions key/pub/priv/cert/x25519 under gl/amx/mesh --")
print(bsh("find /etc /var /usr/share /rom -type f 2>/dev/null | grep -aiE 'key|pub|priv|x25519|cert|device' | grep -aviE 'wireguard|ssl|ca-cert|\\.so|\\.lua|modem|esim|usb' | head -30"))
print("-- gl-mesh / i1905d specific key stores --")
print(bsh("ls -la /etc/gl-mesh* /var/lib/gl-mesh* /tmp/gl-mesh* /var/state/gl-mesh* /etc/amx/* 2>/dev/null | head -30"))
print("-- /etc/amx/device-info/device-info.odl: does it hold a key blob? (dump all) --")
print(bsh("wc -c /etc/amx/device-info/device-info.odl 2>/dev/null; echo ---; cat /etc/amx/device-info/device-info.odl 2>/dev/null | tail -c 1200"))

print("\n== [2] where does gl-mesh write at init? (find recently-modified after restart) ==")
before = bsh("find /tmp /var /etc -type f -newermt '2026-12-06 20:50' 2>/dev/null | sort > /tmp/_before.txt; wc -l /tmp/_before.txt")
print("before-restart new files:", before)
bsh("/etc/init.d/gl-mesh restart >/dev/null 2>&1", t=90)
time.sleep(20)
after = bsh("find /tmp /var /etc -type f -newermt '2026-12-06 20:50' 2>/dev/null | sort > /tmp/_after.txt; "
            "comm -13 /tmp/_before.txt /tmp/_after.txt 2>/dev/null | head -25")
print("NEW files created by the gl-mesh restart (keypair persistence?):")
print(after if after else "(none new -> keypair is memory-only, NOT persisted to disk)")
print("-- any of those new files contain 64-hex (x25519) blobs? --")
print(bsh("while read f; do [ -e \"$f\" ] && h=$(grep -aoE '[0-9a-f]{64}' \"$f\" 2>/dev/null | head -2); [ -n \"$h\" ] && echo \"$f: $h\"; done < /tmp/_after.txt 2>/dev/null | head -15; echo (end)"))

print("\n== [3] i1905d/gcom key stores (GL uses /var/gcom or /etc/gcom for some) ==")
print(bsh("find / -maxdepth 4 -type d -iname '*gcom*' 2>/dev/null | head; ls -la /var/gcom 2>/dev/null | head; ls -la /etc/gcom 2>/dev/null | head"))
print(bsh("find / -maxdepth 5 -type f -newermt '2026-12-05 00:00' 2>/dev/null | xargs grep -l 'x25519\\|mesh_key\\|cntr_key\\|pubkey' 2>/dev/null | grep -aviE '\\.log|\\.lua|\\.so' | head -10"))

b.close()
print("\nDONE")
