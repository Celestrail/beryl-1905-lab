"""Pin the WLD object-registration model + recover open-base truth. READ-heavy; 195 stays L2-blocked; Beryl calm.
[1] what's on disk now: /etc/init.d/gl-mesh + island launchers (no memory-assuming)
[2] hostapd control sockets state (WLD's likely guard: wl0-ap0/wl1-ap0 down -> wld exits)
[3] wld.lua arg/argv/help strings (is it a CLI that needs subcommands?)
[4] amxrt devinfo: what ODL objects does it publish (ubus list diff pre/post)
[5] wld under NATIVE eco + island cpath, 30s; then ubus list: X_PRPLWARE-COM_WiFiController? + gl-mesh log delta
[6] PC-side: open-base GL tarball / init.d gl-mesh original (recover the clobbered 35KB script)
[7] crash guard + health"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
NATECO = "/usr/bin/eco"; ISLECO = I + "/usr/bin/eco"
FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"
GLUA = I + "/usr/local/lib/lua/5.4"; NAT = "/usr/local/lib/lua/5.4"

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

def cat(path, content):
    import paramiko
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

print("== [1] on-disk truth: init.d/gl-mesh + launchers ==")
print("init.d/gl-mesh (cur 1038B):", run("cat /etc/init.d/gl-mesh | head -40", t=30)[:1200])
print("run-wld.sh current:", run("cat /opt/mtkmesh/run-wld.sh 2>/dev/null", t=30)[:400])
print("run-devinfo.sh current:", run("cat /opt/mtkmesh/run-devinfo.sh 2>/dev/null", t=30)[:300])

print("\n== [2] hostapd socket state (WLD guard candidate) ==")
print(run("ls -la /var/run/hostapd/ | head; echo --objs--; for o in hostapd hostapd.wlan0 hostapd.wlan1 hostapd.rax3; do echo -n \"$o: \"; ubus call $o info >/dev/null 2>&1 && echo UP || echo DOWN; done", t=40)[:500])
print("hostapd.conf VAP list:", run("grep -aiE 'interface|bss|ssid|disabled' /etc/config/wireless 2>/dev/null | head -20 || echo no-wireless-conf", t=30)[:700])

print("\n== [3] wld.lua arg/argv strings ==")
print(run("strings /etc/amx/wld/wld.lua 2>/dev/null | grep -aiE 'argv|arg\\[|help|usage|start|stop|init|daemon|register|--' | sort -u | head -25", t=40)[:1000])
print("ODL wld.lua references:", run("grep -aoE 'wld\\.lua[^\\x00]{0,60}' /etc/amx/wld/wld.odl 2>/dev/null | head -8; head -30 /etc/amx/wld/wld.odl", t=30)[:900])

print("\n== [4] amxrt devinfo: which ubus objects does it publish? ==")
print("ubus now:", run("ubus list 2>/dev/null | tr '\\n' ' ' | head -c 600", t=30)[:700])
print("devinfo ODL head:", run("grep -aE 'object|module|name' /etc/amx/device-info/device-info.odl 2>/dev/null | head -15", t=30)[:600])

print("\n== [5] wld under NATIVE eco (+island cpath); 30s; then ubus objects + gl-mesh delta ==")
PRE = ('package.path="%s/?.lua;%s/?/init.lua;"..package.path; '
       'package.cpath="%s/?.so;%s/?/init.so;"..package.cpath; ' % (GLUA, NAT, GLUA, NAT))
WBOOT = PRE + '''local ok,e = pcall(dofile, "/etc/amx/wld/wld.lua")
print("[WLD] dofile:", ok, (not ok and ("ERR:" .. tostring(e):sub(1,300))) or "")
'''
print("wboot rc=", cat("/opt/mtkmesh/boot_wld.lua", WBOOT))
LA_WLD = ("#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\nexport LD_LIBRARY_PATH=" + FULLLD + "\n"
          "export PRPLMESH_DIR=/opt/prplmesh\nexec " + NATECO + " /opt/mtkmesh/boot_wld.lua\n")
print("launcher rc=", cat("/opt/mtkmesh/run-wld.sh", LA_WLD))
run("chmod 755 /opt/mtkmesh/run-wld.sh", t=20)
# kill old wld attempts first
print(run("for p in $(ps | grep -a 'boot_wld\\|run-wld' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 1; echo wld-killed", t=30)[:100])
b1 = int((run("tail -500 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print("[5a] wld native-eco 30s:", run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 30; "
      "ps | grep -a 'boot_wld' | grep -av grep | head -2 || echo WLD-NOT-PERMANENT; "
      "echo --wlog--; tail -25 /var/log/gl-wld.log; echo --obj--; ubus list 2>/dev/null | grep -aiE 'prplware|X_PRPL|wifictl|wifi_controller' | head -6 || echo NO-PRPLWARE-OBJS", t=150)[:2200])
b2 = int((run("tail -500 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print("gl-mesh wifi-ctrl errors tail500: %s -> %s" % (b1, b2))
st = run("ubus call gl-mesh status 2>&1 | head -40", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
print("initialized:", ini.group(1) if ini else "?")

print("\n== [6] PC-side: open-base GL tarball with original init.d/gl-mesh ==")
print("(PC) find open-base GL images/backups:",
      """placeholder""")  # PC recon below in shell

print("\n== [7] crash guard + health ==")
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0",
      "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56; ps | grep -ac 'amx-cli'", t=30)[:220])
print("\nDONE-WLD-MODEL (hostapd-down guard? / wld-args / native-eco wld publishes objects? + PC recovery path for the clobbered 35KB native init)")

