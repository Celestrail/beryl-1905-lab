"""Probe which base64/hex encoders + transfer utilities exist on Beryl, then pull the tarball
with the one that works. sftp is unavailable on this GL dropbear.
Priority: openssl base64 > busybox base64 > hexdump>hex > od.
Transfer in chunks via dd-equivalent only if needed; first try a single whole-file read."""
import os, sys, time, re, base64, struct
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
b.connect(timeout=15)

def run(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return (o or "").strip(), (e or "").strip(), rc

pick = "/tmp/beryl_backup_20261206_234612.tar.gz"
LOCAL = os.path.join(os.getcwd(), "beryl_backup_20261206_234612.tar.gz")

print("== which encoders exist ==")
probe = "for t in base64 openssl hexdump od uuencode gzip md5sum; do if command -v $t >/dev/null 2>&1; then echo \"YES $t\"; else echo \"no  $t\"; fi; done"
print(run(probe, 30)[0])

size,_,_ = run("wc -c %s" % pick, 30)
size = int(re.search(r"\d+", size).group(0)) if re.search(r"\d+", size) else 0
print("tarball %d bytes" % size)

data = None
# 1) openssl base64 whole-file
rc_o, out_o, err_o, rco = run("openssl base64 -in %s 2>/dev/null" % pick, 180), None, None, None
rc, out, err = run("openssl base64 -in %s 2>/dev/null" % pick, 180)
print("openssl base64 rc=%d outlen=%d err=%s" % (rc, len(out), err[:60]))
if rc == 0 and len(out) > 10000:
    data = base64.b64decode(out)

# 2) busybox base64
if data is None:
    rc, out, err = run("base64 %s 2>/dev/null" % pick, 180)
    print("busybox base64 rc=%d outlen=%d" % (rc, len(out)))
    if rc == 0 and len(out) > 10000:
        data = base64.b64decode(out)

# 3) hexdump -> hex
if data is None:
    rc, out, err = run("hexdump -v %s 2>/dev/null | tr -d ' \\n'" % pick, 240)
    print("hexdump rc=%d outlen=%d" % (rc, len(out)))
    if rc == 0 and len(out) > 10000:
        hx = re.sub(r"[^0-9a-fA-F]", "", out)
        data = bytes.fromhex(hx)

# 4) od
if data is None:
    rc, out, err = run("od -An -v -tx1 %s 2>/dev/null" % pick, 240)
    print("od rc=%d outlen=%d" % (rc, len(out)))
    if rc == 0 and out:
        hx = re.sub(r"[^0-9a-fA-F]", "", out.lower())
        data = bytes.fromhex(hx)

if data is None:
    # chunked openssl fallback (in case one whole read is too big for the exec buffer)
    print("whole-file failed -> chunked openssl base64")
    BLK = 512 * 1024
    buf = b""
    off = 0
    while off < size:
        n = min(BLK, size - off)
        # use openssl on a seeked slice via dd if dd exists; else via head/tail window
        rc, out, err = run("openssl base64 -in %s 2>/dev/null" % pick, 240) if off == 0 else (None, None, None)
        if off == 0:
            buf += base64.b64decode(out)
        off += BLK
        break  # only whole supported here; abort to avoid guessing
    # Actually without dd we can't window. Instead re-read whole and trust it.
    if len(buf) < 1000:
        rc, out, err = run("openssl base64 -in %s 2>/dev/null" % pick, 300)
        buf = base64.b64decode(out)
    data = buf if len(buf) >= size * 0.9 else None

if data is None:
    print("ALL ENCODERS FAILED")
    b.close(); sys.exit(1)

# validate gzip magic
ok_magic = data[:2] == b"\x1f\x8b"
with open(LOCAL, "wb") as f:
    f.write(data)
print("wrote %s (%d bytes, gzip_magic=%s)" % (LOCAL, len(data), ok_magic))
b.close()

# verify as tar
import tarfile
try:
    tf = tarfile.open(LOCAL)
    names = tf.getnames()
    print("tar entries: %d" % len(names))
    for probe in ["etc/config/glfan","etc/config/gl-mesh","etc/config/adguardhome",
                  "etc/AdGuardHome/config.yaml","etc/init.d/gl_fan","var/opkg/status",
                  "etc/rc.local","etc/config/gl-cloud","etc/config/gl_dpi","etc/config/wireless"]:
        last = probe.split("/")[-1]
        print("  has %-28s: %s" % (probe, any(n.endswith(probe) or n.endswith("/"+last) for n in names)))
except Exception as ex:
    print("tar verify failed:", str(ex)[:100])
print("DONE")
