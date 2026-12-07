"""Retry: sftp-pull the existing on-device tarball (created earlier), verify + review dump."""
import os, sys, time, tarfile, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

TS = "20261206_234612"
TARBALL = "/tmp/beryl_backup_%s.tar.gz" % TS
LOCAL = os.path.join(os.getcwd(), "beryl_backup_%s.tar.gz" % TS)
LOCAL_TXT = os.path.join(os.getcwd(), "beryl_backup_%s_review.txt" % TS)

# confirm still on device, else find the newest
b = BerylSSH()
rc, o, e = b.run("ls -la /tmp/beryl_backup_*.tar.gz 2>/dev/null")
print("on-device:", o.strip() or "(none - re-tar needed)")
cands = re.findall(r"/tmp/(\S+\.tar\.gz)", o)
if not cands:
    rc, o, e = b.run("tar czf %s /etc/config /etc/AdGuardHome /etc/init.d /etc/rc.local /etc/rc.d /etc/hotplug.d /etc/gl-switch.d /etc/crontabs /etc/DeviceInfo /etc/dnsproxy /etc/dnsmasq.d /opt/prplmesh/config /var/opkg/status /root 2>/dev/null; ls -la /tmp/beryl_backup_*.tar.gz" % TS, timeout=120)
    print("re-tarred:", o.strip())
    cands = re.findall(r"/tmp/(\S+\.tar\.gz)", o)
if not cands:
    print("NO TARBALL - abort"); b.close(); sys.exit(1)
pick = "/tmp/" + cands[0]
print("pulling:", pick)

# sftp with retry (fresh connect per attempt)
ok = False
for i in range(5):
    sb = BerylSSH()
    try:
        sb.connect(timeout=15)
        sftp = sb.client.open_sftp()
        sftp.get(pick, LOCAL)
        sftp.close()
        sb.close()
        ok = True
        print("sftp pull OK on attempt %d" % (i + 1))
        break
    except Exception as ex:
        print("attempt %d sftp failed: %s" % (i + 1, str(ex)[:90]))
        try: sb.close()
        except Exception: pass
        time.sleep(3)
if not ok:
    print("SFTP FAILED 5x - trying dd+base64 over exec as fallback")
    import base64
    b.connect(timeout=15)
    rc, o, e = b.run("wc -c %s" % pick, timeout=30)
    m = re.search(r"\d+", o)
    total = int(m.group(0)) if m else 0
    print("tarball %d bytes" % total)
    BLK = 1024          # dd block size (busybox dd uses blocks, not byte offsets)
    NCH = 512          # cap 512 blocks = 512KB per chunk
    buf = b""
    blk = 0
    while total and blk * BLK < total:
        remaining = total - blk * BLK
        cnt = min(NCH, (remaining + BLK - 1) // BLK)   # ceil blocks, capped per chunk
        rc, o, e = b.run("dd if=%s bs=%d skip=%d count=%d 2>/dev/null | base64" % (pick, BLK, blk, cnt), timeout=120)
        if rc != 0 or not o:
            print("chunk blk=%d failed rc=%d" % (blk, rc)); break
        data = base64.b64decode(o)
        buf += data
        blk += cnt
        print("  byte %d / %d" % (len(buf), total))
    if total and len(buf) >= total:
        with open(LOCAL, "wb") as f:
            f.write(buf[:total])
        ok = True
        print("dd/base64 fallback wrote %d bytes" % total)
    else:
        print("fallback incomplete: got %d of %d" % (len(buf), total))
if not ok:
    try: b.close()
    except Exception: pass
    print("DOWNLOAD FAILED"); sys.exit(1)
try: b.close()
except Exception: pass
print("downloaded: %s (%.1f KB)" % (LOCAL, os.path.getsize(LOCAL) / 1024.0))

# verify
tf = tarfile.open(LOCAL)
names = tf.getnames()
print("tar entries:", len(names))
for probe in ["etc/config/glfan", "etc/config/gl-mesh", "etc/config/adguardhome",
              "etc/AdGuardHome/config.yaml", "etc/init.d/gl_fan", "var/opkg/status",
              "etc/rc.local", "etc/config/gl-cloud", "etc/config/gl_dpi", "etc/config/network",
              "etc/config/wireless", "etc/DeviceInfo"]:
    print("  has %-32s: %s" % (probe, any(n.rstrip("/").endswith(probe.replace("etc/", "etc/", 0)) or probe.split("/")[-1] in n.split("/")[-1] for n in names)))

# review dump
def dump(path, cap=0):
    try:
        d = tf.extractfile(path)
        if d is None:
            return "(dir or missing)"
        t = d.read().decode(errors="replace")
        return t[:cap] if cap else t
    except Exception as ex:
        return "(err: %s)" % str(ex)[:60]

with open(LOCAL_TXT, "w", encoding="utf-8") as f:
    f.write("Beryl settings review dump %s\nsource: %s\n\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), pick))
    for label, path, cap in [
        ("GLFAN CONFIG", "etc/config/glfan", 0),
        ("GL_FAN INIT", "etc/init.d/gl_fan", 0),
        ("ADGUARDHOME UCI", "etc/config/adguardhome", 0),
        ("ADGUARDHOME config.yaml", "etc/AdGuardHome/config.yaml", 8000),
        ("GL-MESH UCI", "etc/config/gl-mesh", 0),
        ("PRPLMESH UCI", "etc/config/prplmesh", 0),
        ("GL-CLOUD UCI", "etc/config/gl-cloud", 0),
        ("GL-DPI UCI", "etc/config/gl_dpi", 0),
        ("RC.LOCAL", "etc/rc.local", 0),
        ("OPENPKG STATUS", "var/opkg/status", 0),
    ]:
        f.write("\n\n===== %s =====\n" % label)
        f.write(dump(path, cap))
    f.write("\n\n===== HOTPLUG.D FILES =====\n")
    for n in names:
        if n.startswith("etc/hotplug.d/") and n.count("/") == 2:
            f.write("\n--- %s ---\n" % n); f.write(dump(n, 3000))
    f.write("\n\n===== GL-SWITCH.D FILES =====\n")
    for n in names:
        if n.startswith("etc/gl-switch.d/") and n.count("/") == 2:
            f.write("\n--- %s ---\n" % n); f.write(dump(n, 2000))
print("review dump: %s (%.1f KB)" % (LOCAL_TXT, os.path.getsize(LOCAL_TXT) / 1024.0))
print("\nBACKUP COMPLETE: %s" % LOCAL)
print("DONE")
