"""Grab the missing /var/opkg/status + /etc/opkg.conf + /etc/config/opkg via raw exec cat,
append to the backup tarball (re-create it on-device with these added), and fold into review."""
import os, sys, time, tarfile
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, PW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22

def cat(path, expect=None):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25,
              allow_agent=False, look_for_keys=False)
    tr = c.get_transport(); ch = tr.open_session()
    ch.exec_command("cat %s" % path)
    buf = b""
    while True:
        d = ch.recv(1 << 20)
        if d:
            buf += d
        else:
            if ch.exit_status_ready():
                break
    rc = ch.recv_exit_status()
    c.close()
    return buf, rc

# 1) confirm /var/opkg/status exists + size
import subprocess, io
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25,
          allow_agent=False, look_for_keys=False)
_, so, _ = c.exec_command("wc -c /var/opkg/status /etc/opkg.conf 2>&1", timeout=30)
print(so.read().decode().strip())
c.close()

# 2) cat them locally
osrc_dir = "beryl_backup_extra"
os.makedirs(os.path.join(os.getcwd(), osrc_dir), exist_ok=True)
for p, dest in [
    ("/var/opkg/status", "var_opkg_status"),
    ("/etc/opkg.conf", "etc_opkg_conf"),
    ("/etc/config/opkg", "etc_config_opkg"),
]:
    data, rc = cat(p)
    if rc == 0 and data:
        with open(os.path.join(os.getcwd(), osrc_dir, dest), "wb") as f:
            f.write(data)
        print("%-22s -> %s (%d bytes)" % (p, dest, len(data)))
    else:
        print("%-22s -> rc=%d (%s) [maybe absent]" % (p, rc, "empty/none"))

# 3) re-tar on device INCLUDING opkg status, so the .tar.gz is self-contained
b = os.path.join(os.getcwd(), "beryl_backup_20261206_234612.tar.gz")
TS2 = time.strftime("%Y%m%d_%H%M%S")
NEWTB = "/tmp/beryl_backup_%s.tar.gz" % TS2
cmd = ("mkdir -p /tmp/bg/var/opkg /tmp/bg/etc 2>/dev/null; "
       "cp /var/opkg/status /tmp/bg/var/opkg/status 2>/dev/null; "
       "cp /etc/opkg.conf /tmp/bg/etc/opkg.conf 2>/dev/null; "
       "cd /tmp/bg && tar czf %s . 2>/dev/null; ls -la %s" % (NEWTB, NEWTB))
# first extract the existing tarball into /tmp/bg on-device, add opkg, re-tar
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25,
          allow_agent=False, look_for_keys=False)
steps = [
    "rm -rf /tmp/bg && mkdir -p /tmp/bg",
    "tar xzf /tmp/beryl_backup_20261206_234612.tar.gz -C /tmp/bg 2>/dev/null",
    "mkdir -p /tmp/bg/var/opkg && cp /var/opkg/status /tmp/bg/var/opkg/status 2>/dev/null",
    "mkdir -p /tmp/bg/etc && cp /etc/opkg.conf /tmp/bg/etc/opkg.conf 2>/dev/null; cp /etc/config/opkg /tmp/bg/etc/config/opkg 2>/dev/null",
    "cd /tmp/bg && tar czf %s . 2>/dev/null; ls -la %s" % (NEWTB, NEWTB),
]
for s in steps:
    _, so, se = c.exec_command(s, timeout=120)
    out = so.read().decode().strip()
    if out:
        print("  >", out[:160])
c.close()

# 4) pull the new self-contained tarball
d, rc = cat(NEWTB)
local2 = os.path.join(os.getcwd(), "beryl_backup_%s.tar.gz" % TS2)
if rc == 0 and d:
    with open(local2, "wb") as f:
        f.write(d)
    tf = tarfile.open(local2)
    names = tf.getnames()
    print("self-contained tarball: %s (%d entries)" % (local2, len(names)))
    for probe in ["var/opkg/status", "etc/opkg.conf", "etc/config/opkg",
                  "etc/config/glfan", "etc/config/adguardhome", "etc/AdGuardHome/config.yaml"]:
        print("  has %-28s: %s" % (probe, any(n.lstrip("./") == probe for n in names) or any(n == probe for n in names)))
else:
    print("re-tar pull rc=%d len=%d" % (rc, len(d)))
print("DONE")

