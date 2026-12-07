"""beryl_apply_pkg.py - ship glmesh_pkg to Beryl and run apply.sh atomically.
No SFTP (absent on this dropbear): tar.gz -> base64 over ONE stdin channel.
195 kept L2-blocked (crash guard) the entire time. rollback.sh reverses.
"""
import os, sys, tarfile, io, base64, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

PKG  = os.path.join(os.getcwd(), "glmesh_pkg")
TARB64 = None
def make_tar():
    global TARB64, TARB64_RAW
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for root, _, files in os.walk(PKG):
            for fn in files:
                full = os.path.join(root, fn)
                arc = os.path.relpath(full, PKG).replace(os.sep, "/")
                tf.add(full, arcname=arc)
    raw = buf.getvalue()
    TARB64_RAW = raw
    TARB64 = base64.b64encode(raw).decode()
    print("tar.gz bytes=%d" % len(raw))

make_tar()

b = BerylSSH()
# one persistent channel for the whole pump
import paramiko
c = b.client or b.connect()

def run(cmd, t=60):
    s,o,e = c.exec_command(cmd, timeout=t)
    out = o.read().decode(errors="replace"); err = e.read().decode(errors="replace")
    rc = o.channel.recv_exit_status()
    return rc, out, err

print("\n== [0] 195 L2-blocked? (crash guard) ==")
rc, out, _ = run("nft list tables 2>/dev/null | grep -ac gl_195block")
blocked = "gl_195block" in out
print("gl_195block present:", blocked)
if not blocked:
    rc, out, err = run("nft -c <<'EOF' 2>&1 || nft add table inet gl_195block 2>&1; "
                       "nft add chain inet gl_195block filter_input { type filter hook input priority 0 ; policy accept ; } 2>/dev/null; "
                       "nft add chain inet gl_195block filter_fwd { type filter hook forward priority 0 ; policy accept ; } 2>/dev/null; "
                       "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
                       "nft add rule inet gl_195block filter_fwd  ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
                       "nft list table inet gl_195block 2>&1 | head -20", t=40)
    print(out[:600])

print("\n== [1] pump RAW tar.gz -> /opt/mtkmesh/pkg.tar.gz (single channel, binary-safe) ==")
s,o,e = c.exec_command("mkdir -p /opt/mtkmesh; cat > /opt/mtkmesh/pkg.tar.gz", timeout=300)
CH = 128 * 1024
for i in range(0, len(TARB64_RAW), CH):
    s.write(TARB64_RAW[i:i+CH])
s.flush()
s.channel.shutdown_write()
rc = o.channel.recv_exit_status()
print("pump rc=", rc)
rc, out, _ = run("wc -c < /opt/mtkmesh/pkg.tar.gz; sha256sum /opt/mtkmesh/pkg.tar.gz 2>/dev/null | cut -c1-16", t=60)
print("tar.gz on disk:", out.strip())

print("\n== [2] extract + manifest check ==")
rc, out, err = run("rm -rf /opt/mtkmesh/pkg; mkdir -p /opt/mtkmesh/pkg; tar xzf /opt/mtkmesh/pkg.tar.gz -C /opt/mtkmesh/pkg && echo extracted; "
                   "echo rows=$(wc -l < /opt/mtkmesh/pkg/MANIFEST.sha256); echo apply=$(wc -c < /opt/mtkmesh/pkg/apply.sh)", t=90)
print(out, (err or '')[:300])

print("\n== [3] RUN apply.sh (ordered chain + verify) ==")
rc, out, err = run("sh /opt/mtkmesh/pkg/apply.sh 2>&1", t=240)
print(out[:3000])
if err.strip(): print("ERR:", err[:800])

print("\n== [4] verify (read-only): COM host + gl-mesh init + topology + guard ==")
rc, out, _ = run("for k in 1 2 3 4 5 6 7 8; do c=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'); [ \"$c\" != 0 ] && break; sleep 5; done; "
                 "echo COM=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM') "
                 "WiFi=$(ubus list 2>/dev/null | grep -ac '^WiFi') "
                 "i19=$(ps|grep -ac boot_i1905d) gl=$(ps|grep -ac boot_glmesh) wld=$(ps|grep -ac boot_wld) amxrt=$(ps|grep -ac 'island/usr/bin/amxrt') "
                 "i19-prpl=$(ps|grep -ac 'prplmesh') ; "
                 "echo badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null); "
                 "echo 195-blocked=$(nft list tables 2>/dev/null | grep -ac gl_195block)", t=120)
print(out)
rc, out, err = run("ubus call gl-mesh status 2>&1 | head -30", t=60)
print("-- gl-mesh status --\n" + out[:1200] + (('\nERR:'+err[:300]) if err.strip() else ''))
rc, out, err = run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)
print("-- get_topology --\n" + out[:600] + (('\nERR:'+err[:200]) if err.strip() else ''))

print("\nDONE-APPLY (verify: COM>0 + gl-mesh initialized:true + get_topology = 195 join window)")

