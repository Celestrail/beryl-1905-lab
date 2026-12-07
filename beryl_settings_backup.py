"""Beryl FULL SETTINGS BACKUP:
1) size-check /etc/AdGuardHome (skip whole dir only if >150MB; else include)
2) tar on Beryl: /etc/config, /etc/AdGuardHome, /etc/init.d, /etc/rc.local, /etc/rc.d,
   /etc/hotplug.d, /etc/gl-switch.d, /etc/crontabs, /etc/DeviceInfo, /etc/dnsproxy,
   /etc/dnsmasq.d, /opt/prplmesh/config, /var/opkg/status, /root
   -> /tmp/beryl_backup_<ts>.tar.gz
3) sftp download to workspace
4) local verification: untar -t, count entries, show glfan + adguardhome + gl-mesh key files
5) also dump human-readable key configs (glfan, gl_fan, adguardhome uci, gl-mesh, prplmesh,
   rc.local, hotplug) to a .txt for quick review
Reversible/safe: read-only on Beryl (tar to /tmp)."""
import os, sys, time, tarfile, io, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

TS = time.strftime("%Y%m%d_%H%M%S")
TARBALL = "/tmp/beryl_backup_%s.tar.gz" % TS
LOCAL = os.path.join(os.getcwd(), "beryl_backup_%s.tar.gz" % TS)
LOCAL_TXT = os.path.join(os.getcwd(), "beryl_backup_%s_review.txt" % TS)

b = BerylSSH()

def run(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return (o or ""), (e or ""), rc

# 1) AdGuardHome size
out, _, _ = run("du -s /etc/AdGuardHome 2>/dev/null; du -s /etc 2>/dev/null; df -h /tmp | tail -1")
print("sizes:\n" + out.strip())
agh_kb = 0
for line in out.splitlines():
    m = re.match(r"\s*(\d+)", line)
    if m:
        agh_kb = int(m.group(1))
        break
include_agh = agh_kb <= 150 * 1024
print("AdGuardHome dir: %d KB -> include_whole: %s" % (agh_kb, include_agh))

# 2) build tar (include AdGuardHome if small)
aghspec = "/etc/AdGuardHome" if include_agh else "/etc/AdGuardHome/config.yaml"
files = ["/etc/config", aghspec, "/etc/init.d", "/etc/rc.local", "/etc/rc.d",
         "/etc/hotplug.d", "/etc/gl-switch.d", "/etc/crontabs", "/etc/DeviceInfo",
         "/etc/dnsproxy", "/etc/dnsmasq.d", "/opt/prplmesh/config",
         "/var/opkg/status", "/root"]
files = [f for f in files]  # tar tolerates missing paths
cmd = ("tar czf %s %s 2>/dev/null; ls -la %s" % (TARBALL, " ".join(files), TARBALL))
out, err, rc = run(cmd, t=120)
print("tar ->", out.strip(), err.strip()[:200])
if "No such file" in out and TARBALL not in out:
    print("tar FAILED")
    b.close()
    sys.exit(1)

# 3) sftp download
print("\n== download ==")
import paramiko
sftp = b.client.open_sftp()
remote = sftp.stat(TARBALL).st_size
sftp.get(TARBALL, LOCAL)
sftp.close()
print("downloaded: %s (%.1f KB)" % (LOCAL, os.path.getsize(LOCAL) / 1024.0))

# 4) verify locally
tf = tarfile.open(LOCAL)
names = tf.getnames()
n_cfg = len([n for n in names if "/etc/config/" in n and n.endswith(tuple(
    ["gl-mesh", "glfan", "adguardhome", "gl_dpi", "gl-cloud", "network", "wireless"]))])
print("tar entries: %d | key config hits: %d" % (len(names), n_cfg))
for probe in ["etc/config/glfan", "etc/config/gl-mesh", "etc/config/adguardhome",
              "etc/AdGuardHome/config.yaml", "etc/init.d/gl_fan", "var/opkg/status"]:
    print("  has %-32s: %s" % (probe, any(p in n for n in names)))

# 5) human-readable review dump
with open(LOCAL_TXT, "w", encoding="utf-8") as f:
    f.write("Beryl settings review dump %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
    for label, path in [
        ("GLFAN CONFIG (/etc/config/glfan)", "etc/config/glfan"),
        ("GL_FAN INIT (/etc/init.d/gl_fan)", "etc/init.d/gl_fan"),
        ("ADGUARDHOME UCI (/etc/config/adguardhome)", "etc/config/adguardhome"),
        ("ADGUARDHOME config.yaml (/etc/AdGuardHome/config.yaml)", "etc/AdGuardHome/config.yaml"),
        ("GL-MESH (/etc/config/gl-mesh)", "etc/config/gl-mesh"),
        ("PRPLMESH (/etc/config/prplmesh)", "etc/config/prplmesh"),
        ("RC.LOCAL", "etc/rc.local"),
        ("HOTPLUG.D", "etc/hotplug.d"),
        ("GL-SWITCH.D", "etc/gl-switch.d"),
        ("OPENPKG STATUS (installed packages)", "var/opkg/status"),
    ]:
        f.write("\n===== %s =====\n" % label)
        try:
            data = tf.extractfile(path).read().decode(errors="replace")
            f.write(data)
        except Exception as ex:
            # hotplug.d / gl-switch.d are dirs -> list their files
            if os.path.isdir(os.path.join(os.getcwd(), path)):
                f.write("(dir)")
            else:
                f.write("(missing: %s)\n" % str(ex)[:100])
                if path.endswith(".d"):
                    for n in names:
                        if n.startswith("etc/" + path):
                            f.write("\n--- %s ---\n" % n)
                            f.write(tf.extractfile(n).read().decode(errors="replace")[:4000])
b.close()
print("\nreview dump: %s (%.1f KB)" % (LOCAL_TXT, os.path.getsize(LOCAL_TXT) / 1024.0))
print("BACKUP COMPLETE: %s" % LOCAL)
print("DONE")
