"""Pull the Beryl tarball via RAW exec 'cat' (no sftp, no dd/base64/openssl needed).
Reads undecoded bytes off the paramiko exec channel straight to the local file."""
import os, sys, re, time, tarfile
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, PW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22
PICK = "/tmp/beryl_backup_20261206_234612.tar.gz"
LOCAL = os.path.join(os.getcwd(), os.path.basename(PICK))

# expected size (get on-device first over exec, which works)
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PW, port=PORT, timeout=20,
          allow_agent=False, look_for_keys=False)
_, so, _ = c.exec_command("wc -c %s" % PICK, timeout=30)
exp = int(so.read().decode().split()[0])
print("expected bytes:", exp)
c.close()

# raw cat
data = b""
for attempt in range(4):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25,
              allow_agent=False, look_for_keys=False)
    transport = c.get_transport()
    chan = transport.open_session()
    chan.exec_command("cat %s" % PICK)
    buf = b""
    while not chan.exit_status_ready() or chan.recv(1 << 20):
        chunk = chan.recv(1 << 20)
        if chunk:
            buf += chunk
        else:
            if chan.exit_status_ready() and chan.recv_exit_status() != 0:
                break
    rc = chan.recv_exit_status()
    print("attempt %d: read %d bytes rc=%d" % (attempt + 1, len(buf), rc))
    if rc == 0 and len(buf) == exp:
        data = buf
        break
    if len(buf) > len(data):
        data = buf
    c.close()
    time.sleep(3)

c.close()
ok = len(data) == exp
print("got %d / %d bytes  match=%s" % (len(data), exp, ok))
if ok:
    with open(LOCAL, "wb") as f:
        f.write(data)
    print("wrote %s" % LOCAL)
    print("gzip magic ok:", data[:2] == b"\x1f\x8b")
    tf = tarfile.open(LOCAL)
    names = tf.getnames()
    print("tar entries: %d" % len(names))
    for probe in ["etc/config/glfan", "etc/config/gl-mesh", "etc/config/adguardhome",
                  "etc/AdGuardHome/config.yaml", "etc/init.d/gl_fan", "var/opkg/status",
                  "etc/rc.local", "etc/config/gl-cloud", "etc/config/gl_dpi",
                  "etc/config/wireless", "etc/config/network", "etc/DeviceInfo"]:
        print("  has %-30s: %s" % (probe, any(n == probe for n in names)))
else:
    print("TRANSFER INCOMPLETE - need another approach")
print("DONE")

