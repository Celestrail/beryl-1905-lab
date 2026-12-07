"""beryl_gl_amxbridge.py - close the DM bridge: amxrt (mod-dmproxy host) was dead on EACCES.
 [0] guard
 [1] exec bits on ALL island usr/bin + usr/sbin; verify amxrt runnable
 [2] restore island amx-cli (9-byte clobbered stub) from PC mtk4113_fs
 [3] supervised run-amxrt (already up, spinning rc=126) self-heals post-chmod; verify
     amxrt alive + DeviceInfo ubus object; pwhm_usp.sock both ends
 [4] gl-mesh restart ONCE; watch 90s: WLD-SYNC completed / initialized / get_topology
 [5] guard + health
"""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

AMXCLI_PC = r"E:\backup-j-drive-20261126\novel-writing\mtk4113_fs\usr\bin\amx-cli"
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] exec bits on island binaries ==")
print(R("find /opt/mtkmesh/island/usr/bin /opt/mtkmesh/island/usr/sbin -type f 2>/dev/null | "
        "while read -r f; do chmod 755 \"$f\"; done; "
        "echo amxrt-mode=$(ls -la /opt/mtkmesh/island/usr/bin/amxrt | awk '{print $1}'); "
        "echo amxrt-size=$(wc -c < /opt/mtkmesh/island/usr/bin/amxrt); "
        "timeout 3 /opt/mtkmesh/island/usr/bin/amxrt 2>&1 | head -2; echo exec-test-rc=$?", t=60)[0])

print("\n== [2] restore island amx-cli from PC ==")
sz = os.path.getsize(AMXCLI_PC) if os.path.exists(AMXCLI_PC) else 0
if sz:
    data = open(AMXCLI_PC, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    print("amx-cli PC bytes=%d sha=%s" % (sz, sha[:16]))
    c = b.client if b.client else b.connect()
    s, o, e = c.exec_command("cat > /opt/mtkmesh/island/usr/bin/amx-cli", timeout=40)
    s.write(data); s.flush(); s.channel.shutdown_write()
    print("write rc=", o.channel.recv_exit_status())
    print(R("chmod 755 /opt/mtkmesh/island/usr/bin/amx-cli; "
            "echo got-sha=$(sha256sum /opt/mtkmesh/island/usr/bin/amx-cli | cut -d' ' -f1)", t=30)[0])
else:
    print("no PC amx-cli at", AMXCLI_PC)

print("\n== [3] amxrt self-heal + DeviceInfo object ==")
time.sleep(8)
print("amxrt:", pids("island/usr/bin/amxrt"), "| sup:", pids("run-amxrt"))
print(R("tail -3 /var/log/gl-amxrt-sup.log 2>/dev/null; echo ---devinfo-obj---; "
        "ubus list 2>/dev/null | grep -aiE 'deviceinfo|device-info' | head -4", t=40)[0])
print("usp-sock:", R("ls -la /var/run/pwhm_usp.sock 2>/dev/null; pidw=$(ps|grep -a 'boot_wld'|grep -av grep|awk '{print $1}'|head -1); "
      "echo wld=$pidw; ls -l /proc/$pidw/fd 2>/dev/null | grep -ac 'pwhm_usp'", t=30)[0])

print("\n== [4] gl-mesh restart ONCE; watch 90s ==")
for pid in pids("boot_glmesh"):
    R("kill -9 " + pid, t=15)
R("pkill -9 -f 'opt/mtkmesh/run-glmesh.sh' 2>/dev/null", t=20)
time.sleep(3)
R("setsid sh /opt/mtkmesh/run-glmesh.sh >>/var/log/gl-run-glmesh.log 2>&1 </dev/null &", t=20)
for i in range(9):
    time.sleep(10)
    out,_ = R("echo t+%d; grep -a 'query initialized state\\|on_wld_initialized\\|mesh initialized\\|WLD-SYNC' /var/log/gl-mesh | tail -1; "
              "ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '" % ((i+1)*10), t=30)
    print(out.replace("\n"," | ").strip())
print("--topo--")
print(R("ubus call gl-mesh get_topology 2>&1 | head -12", t=40)[0][:400])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-AMXBRIDGE (amxrt alive + DM bridge + initialized:true + get_topology = fire 195 reset window)")
b.close()
