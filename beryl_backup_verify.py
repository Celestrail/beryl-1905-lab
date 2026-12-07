"""Verify the two 'False' entries under their real names + build the review dump."""
import os, tarfile, re, time
LOCAL = "beryl_backup_20261206_234612.tar.gz"
TXT = "beryl_backup_20261206_review.txt"
tf = tarfile.open(LOCAL)
names = tf.getnames()

print("== opkg status / DeviceInfo / AdGuardHome real entries ==")
for kw in ["opkg", "DeviceInfo", "AdGuardHome"]:
    hits = [n for n in names if kw in n]
    print("%-10s: %d hits -> %s" % (kw, len(hits), ", ".join(h[:3] for h in hits[:3]) + (" ..." if len(hits) > 3 else "")))

def read(path, cap=0):
    try:
        m = tf.extractfile(path)
        if m is None:
            return None
        t = m.read().decode(errors="replace")
        return t[:cap] if cap else t
    except Exception as ex:
        return "(err %s)" % str(ex)[:40]

with open(TXT, "w", encoding="utf-8") as f:
    f.write("BERYL FULL SETTINGS BACKUP - REVIEW DUMP\n")
    f.write("source tarball: %s   (%d entries, pulled %s)\n" % (LOCAL, len(names), time.strftime("%Y-%m-%d %H:%M:%S")))
    f.write("=" * 60 + "\n")
    sections = [
        ("GLFAN (/etc/config/glfan)", "etc/config/glfan", 0),
        ("GL_FAN INIT (/etc/init.d/gl_fan)", "etc/init.d/gl_fan", 0),
        ("ADGUARDHOME UCI (/etc/config/adguardhome)", "etc/config/adguardhome", 0),
        ("ADGUARDHOME config.yaml (/etc/AdGuardHome/config.yaml)", "etc/AdGuardHome/config.yaml", 12000),
        ("GL-MESH UCI (/etc/config/gl-mesh)", "etc/config/gl-mesh", 0),
        ("PRPLMESH UCI (/etc/config/prplmesh)", "etc/config/prplmesh", 0),
        ("GL-CLOUD UCI (/etc/config/gl-cloud)", "etc/config/gl-cloud", 0),
        ("GL-DPI UCI (/etc/config/gl_dpi)", "etc/config/gl_dpi", 0),
        ("NETWORK (/etc/config/network)", "etc/config/network", 0),
        ("WIRELESS (/etc/config/wireless)", "etc/config/wireless", 0),
        ("FIREWALL (/etc/config/firewall)", "etc/config/firewall", 0),
        ("RC.LOCAL (/etc/rc.local)", "etc/rc.local", 0),
        ("OPENPKG STATUS (/var/opkg/status)", "var/opkg/status", 0),
        ("DEVICEINFO (dir)", "etc/DeviceInfo", 0),
    ]
    for label, path, cap in sections:
        f.write("\n\n===== %s =====\n" % label)
        t = read(path, cap)
        if t is None:
            # maybe it's a directory (DeviceInfo) -> list children
            children = [n for n in names if n.startswith(path + "/")]
            if children:
                f.write("(directory, %d files)\n" % len(children))
                for ch in children[:40]:
                    f.write("\n--- %s ---\n" % ch)
                    ct = read(ch, 4000)
                    if ct:
                        f.write(ct)
            else:
                f.write("(NOT FOUND in tarball - path may differ)")
        else:
            f.write(t)
    f.write("\n\n===== HOTPLUG.D =====\n")
    for n in names:
        if n.startswith("etc/hotplug.d/") and n.count("/") == 2:
            f.write("\n--- %s ---\n" % n)
            t = read(n, 3000)
            if t:
                f.write(t)
    f.write("\n\n===== GL-SWITCH.D =====\n")
    for n in names:
        if n.startswith("etc/gl-switch.d/") and n.count("/") == 2:
            f.write("\n--- %s ---\n" % n)
            t = read(n, 2500)
            if t:
                f.write(t)
    f.write("\n\n===== ALL /etc/config FILES (names) =====\n")
    f.write("\n".join(sorted(n for n in names if n.startswith("etc/config/") and n.count("/") == 2)))
    f.write("\n\n===== FULL /etc/init.d LIST =====\n")
    f.write("\n".join(sorted(n for n in names if n.startswith("etc/init.d/") and n.count("/") == 2)))

print("review dump: %s (%.1f KB)" % (TXT, os.path.getsize(TXT) / 1024.0))
# show the two most important: glfan + adguardhome uci inline
print("\n----- /etc/config/glfan -----")
print(read("etc/config/glfan") or "(none)")
print("\n----- /etc/config/adguardhome -----")
print((read("etc/config/adguardhome") or "(none)")[:800])
print("\nDONE")
