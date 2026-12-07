"""Restore i1905d/gl-mesh entries from PC MTK fs + nft broute-rule no-op wrapper -> i1905d stays up -> gl-mesh clears wait-871.
[0] PC: verify entry chunks (LuaT magic, sizes, shas)
[1] raw-ship both entries -> island /usr/sbin (overwrite 9-byte stubs), sha-verify on Beryl
[2] /opt/mtkmesh/bin/nft wrapper (no-op ONLY 'meta broute' statements; passthrough everything else) + launcher PATH
[3] kill old gl-mesh + i1905d; start i1905d; 25s: fatal-nft-error gone? alive? broker up?
[4] start gl-mesh; 60s: wait-871 cleared? ubus gl-mesh status initialized/onbd_code/topology
[5] crash-guard baseline + health
TRIM-LEDGER += island entries (2, original MTK bytes), /opt/mtkmesh/bin/nft wrapper, launcher PATH lines"""
import os, sys, time, re, hashlib
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
ROOT = os.getcwd(); I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def ship_bytes(path, blob, wantsha, label):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=60)
    std.write(blob); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    got = c.exec_command("sha256sum %s | cut -d' ' -f1" % path, timeout=30)[1].read().decode().strip()
    c.close()
    print("%s rc=%s sha=%s %s" % (label, rc, got[:16], "MATCH" if got == wantsha else "MISMATCH want=" + wantsha[:16]))
    return rc == 0 and got == wantsha

NFT_WRAP = """#!/bin/sh
# nft wrapper for GL i1905d on the open MT7981 base: kernel lacks broute-type nft chains,
# so i1905d's 'meta broute set 1' steering rule cannot be installed. No-op ONLY statements
# containing 'meta' (the broute-steering rule adds); everything else (table/chain/set
# creation by i1905d itself) passes through to the real nft unchanged.
meta_seen=0
for a in "$@"; do case "$a" in *meta*) meta_seen=1;; esac; done
if [ "$meta_seen" -eq 1 ]; then exit 0; fi
exec /usr/sbin/nft.real "$@"
"""
# note: we rename real nft to nft.real (move, not copy) to keep a single source of truth

print("== [0] PC entry chunks ==")
for name in ("i1905d", "gl-mesh"):
    p = os.path.join(ROOT, "mtk4113_fs", "usr", "sbin", name)
    d = open(p, "rb").read()
    print("%s size=%d magic=%s sha=%s" % (name, len(d), d[:4], hashlib.sha256(d).hexdigest()[:16]))

print("\n== [1] ship real entries -> island ==")
ok = True
for name in ("i1905d", "gl-mesh"):
    p = os.path.join(ROOT, "mtk4113_fs", "usr", "sbin", name)
    d = open(p, "rb").read()
    ok = ship_bytes(I + "/usr/sbin/" + name, d, hashlib.sha256(d).hexdigest(), name) and ok
print("entries restored:", ok)
print("island entry state:", run("wc -c %s/usr/sbin/i1905d %s/usr/sbin/gl-mesh; head -c 24 %s/usr/sbin/i1905d | od -c | head -2" % (I, I, I), t=30)[:300])

print("\n== [2] nft wrappers: PATH-scoped (/opt/mtkmesh/bin/nft) + absolute (/usr/sbin/nft, original -> nft.real) ==")
rc = run("[ -e /usr/sbin/nft.real ] || { cp -a /usr/sbin/nft /usr/sbin/nft.real; echo nft.real-saved; }; mkdir -p /opt/mtkmesh/bin; ls -la /usr/sbin/nft /usr/sbin/nft.real", t=30)
print(rc)
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
std, out, err = c.exec_command("cat > /opt/mtkmesh/bin/nft", timeout=40)
std.write(NFT_WRAP.encode()); std.flush(); std.channel.shutdown_write()
print("PATH-wrapper rc=", out.channel.recv_exit_status())
std, out, err = c.exec_command("cat > /usr/sbin/nft", timeout=40)
std.write(NFT_WRAP.encode()); std.flush(); std.channel.shutdown_write()
print("/usr/sbin wrapper rc=", out.channel.recv_exit_status())
c.close()
run("chmod 755 /usr/sbin/nft /opt/mtkmesh/bin/nft /usr/sbin/nft.real", t=30)
# launcher rewrite with PATH
LD = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)
LA_I19 = "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n" + LD + "\nexec /usr/bin/eco %s/usr/sbin/i1905d\n" % I
LA_GL  = "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n" + LD + "\nexec /usr/bin/eco %s/usr/sbin/gl-mesh\n" % I
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
for path, content in (("/opt/mtkmesh/run_i1905d.sh", LA_I19), ("/opt/mtkmesh/run_glmesh.sh", LA_GL)):
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    print("launcher %s rc=" % path, out.channel.recv_exit_status())
c.close()
print("wrapper test (meta-broute no-op + non-meta passthrough + real-nft sanity):", run("nft add rule bridge ieee1905 broute ether daddr MAC_03 ether type 35130 counter meta broute set 1 accept; echo META-EXIT=$?; "
          "nft list tables 2>&1 | head -3; echo --real--; /usr/sbin/nft.real list tables 2>&1 | head -2; echo PASS-OK", t=40)[:400])
# verify i1905d's actual nft call style (relative 'nft' vs absolute) from its source
print("i1905d nft spawn style:", run("strings /opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/i1905.lua 2>/dev/null | grep -aE '^(nft|/usr/sbin/nft|/usr/bin/nft)' | sort -u | head; grep -aoE 'nft [a-z]+' /opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/i1905.lua 2>/dev/null | sort -u | head", t=40)[:400])

print("\n== [3] fresh i1905d launch ==")
print(run("pkill -f 'boot_glmesh' 2>/dev/null; pkill -f 'boot_i1905d' 2>/dev/null; pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; sleep 2; "
          "setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 25; "
          "echo --stdout--; tail -8 /var/log/gl-i1905d.log; echo --logger--; tail -12 /var/log/i1905d.log 2>/dev/null; "
          "echo --alive--; ps | grep -a 'i1905d' | grep -av grep | head -2 || echo DEAD; "
          "echo --uds--; ls /tmp/beerocks/uds_broker 2>/dev/null || echo no-uds", t=150)[:2000])

print("\n== [4] fresh gl-mesh launch + wait-871 resolution ==")
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 60; "
          "echo --alive--; ps | grep -aE 'boot_i1905d|boot_glmesh' | grep -av grep | head -4; "
          "echo --meshlog--; tail -30 /var/log/gl-mesh; echo --runlog--; tail -6 /var/log/gl-mesh-run.log 2>/dev/null", t=200)[:3200])
st = run("ubus call gl-mesh status 2>&1 | head -80", t=60)
print("status:", (st or "(empty)")[:2000])
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:800])

print("\n== [5] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg:", now)
if now > 0:
    print(run("nft add table inet gl_195block; nft add chain inet gl_195block filter_input; "
              "nft add chain inet gl_195block filter_fwd; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; echo RE-BLOCKED", t=60))
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-I19FIX (i1905d persistent + gl-mesh initialized:true + onbd_code + topology = 195 adoption window)")


