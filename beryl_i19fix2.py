"""i1905d bring-up v2: boot-file launchers + exact-phrase nft wrapper + AMX scan dirs.
[0] wrapper v2 (key: exact 'meta broute' phrase -> no-op; all else passthrough incl. firewall meta matches)
[1] launchers -> boot files (COMBO prelude) + PATH; verify contents
[2] mkdir -p /usr/bin/mods/{amxb,usp} (create-if-missing); island mods recon
[3] launch i1905d; 30s: alive? logger new lines? nft fatal gone? table state
[4] gl-mesh: wait-871 cleared? status initialized? onbd_code? get_topology?
[5] crash guard + health + trim ledger"""
import os, sys, time, re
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

def cat_push(path, content, extra=[]):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    rcs = []
    for p in [path] + extra:
        std, out, err = c.exec_command("cat > %s" % p, timeout=40)
        std.write(content.encode()); std.flush(); std.channel.shutdown_write()
        rcs.append(out.channel.recv_exit_status())
    c.close()
    return rcs

W2 = """#!/bin/sh
# GL i1905d nft compat wrapper: this kernel lacks bridge 'meta broute' rule support.
# No-op ONLY statements containing the exact phrase 'meta broute' (i1905d multicast steering).
# Every other nft call (fw3, i1905d table/chain/set, iptables-nft interop) passes through unchanged.
case "$*" in
  *"meta broute"*) exit 0 ;;
esac
exec /usr/sbin/nft.real "$@"
"""

GLUA = I + "/usr/local/lib/lua/5.4"; NAT = "/usr/local/lib/lua/5.4"
LD = "export LD_LIBRARY_PATH=" + I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"
PRE = ('package.cpath="%s/?.so;%s/?/init.so;%s/?.so;%s/?/init.so;"..package.cpath; '
       'package.path="%s/?.lua;%s/?/init.lua;"..package.path; ' % (GLUA, GLUA, NAT, NAT, GLUA, NAT))
BOOT_I19 = PRE + '''local ok,e = pcall(dofile,"%s/usr/sbin/i1905d")
if ok then print("BOOT-I19 main returned") else print("BOOT-I19 ERR:", tostring(e):sub(1,400)) end
''' % I
BOOT_GL = PRE + '''local ok,e = pcall(dofile,"%s/usr/sbin/gl-mesh")
if ok then print("BOOT-GL main returned") else print("BOOT-GL ERR:", tostring(e):sub(1,400)) end
''' % I
LA_I19 = "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n" + LD + "\nexec /usr/bin/eco /opt/mtkmesh/boot_i1905d.lua\n"
LA_GL  = "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n" + LD + "\nexec /usr/bin/eco /opt/mtkmesh/boot_glmesh.lua\n"

print("== [0] wrapper v2 (exact 'meta broute' phrase) -> both wrapper locations ==")
rcs = cat_push("/usr/sbin/nft", W2, extra=["/opt/mtkmesh/bin/nft"])
print("cat rc:", rcs)
print(run("chmod 755 /usr/sbin/nft /opt/mtkmesh/bin/nft; head -5 /usr/sbin/nft", t=30)[:300])
print("TEST-A (i1905d rule, expect no-op exit0):", run("nft add rule bridge ieee1905 broute ether daddr MAC_03 ether type 35130 counter meta broute set 1 accept; echo A=$?", t=40)[:200])
print("TEST-B (firewall-style meta match must PASSTHROUGH -> real nft):", run("nft add rule inet fw4 input meta l4proto tcp 2>/dev/null; echo B=$? (expect nonzero real-nft error, NOT silent 0); nft delete rule inet fw4 input meta l4proto tcp 2>/dev/null; echo cleaned", t=40)[:300])

print("\n== [1] launchers -> boot files + PATH; verify ==")
rcs = cat_push("/opt/mtkmesh/boot_i1905d.lua", BOOT_I19)
rcs2 = cat_push("/opt/mtkmesh/boot_glmesh.lua", BOOT_GL)
rcs3 = cat_push("/opt/mtkmesh/run_i1905d.sh", LA_I19)
rcs4 = cat_push("/opt/mtkmesh/run_glmesh.sh", LA_GL)
print("rcs:", rcs, rcs2, rcs3, rcs4)
print(run("chmod 755 /opt/mtkmesh/run_i1905d.sh /opt/mtkmesh/run_glmesh.sh; cat /opt/mtkmesh/run_i1905d.sh", t=30)[:400])

print("\n== [2] AMX scan dirs + island mods recon ==")
print(run("mkdir -p /usr/bin/mods/amxb /usr/bin/mods/usp; ls -la /usr/bin/mods/; echo --island-mods--; find /opt/mtkmesh/island -maxdepth 4 -type d -name 'mods' 2>/dev/null; ls /opt/mtkmesh/island/bin 2>/dev/null | tr '\\n' ' ' | head -c 300", t=40)[:600])

print("\n== [3] launch i1905d (boot form) ==")
print(run("pkill -f 'boot_i1905d' 2>/dev/null; pkill -f 'island/usr/sbin/i1905d' 2>/dev/null; sleep 2; "
          "setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 30; "
          "echo --stdout--; tail -8 /var/log/gl-i1905d.log; "
          "echo --logger--; tail -14 /var/log/i1905d.log 2>/dev/null; "
          "echo --alive--; ps | grep -a 'i1905d' | grep -av grep | head -3 || echo I19-DEAD; "
          "echo --nft-table--; /usr/sbin/nft.real list table bridge ieee1905 2>/dev/null | head -20", t=150)[:2600])

print("\n== [4] gl-mesh resolution check ==")
print(run("tail -25 /var/log/gl-mesh; echo --alive--; ps | grep -aE 'boot_glmesh' | grep -av grep | head -2", t=60)[:1800])
st = run("ubus call gl-mesh status 2>&1 | head -60", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -25", t=60)[:800])

print("\n== [5] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg:", now)
if now > 0:
    print(run("/usr/sbin/nft.real add table inet gl_195block; /usr/sbin/nft.real add chain inet gl_195block filter_input; "
              "/usr/sbin/nft.real add chain inet gl_195block filter_fwd; "
              "/usr/sbin/nft.real add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "/usr/sbin/nft.real add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo '/usr/sbin/nft.real delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; echo RE-BLOCKED", t=60))
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nTRIM-LEDGER: island entries(2, MTK originals) | island gl/mesh lua tree | native iwpriv.so | /usr/sbin/nft wrapper + nft.real | /usr/bin/mods/{amxb,usp} dirs | /opt/mtkmesh/{boot,run}_*.lua+.sh | island lib links")
print("\nDONE-I19V2 (i1905d alive + no nft fatal + gl-mesh initialized:true = unblock 195 + adoption window)")


