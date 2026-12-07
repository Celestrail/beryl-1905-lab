"""beryl_gl_ammapi.py - READ-ONLY. Decide the minimal option-1 vessel patch.
 [1] gl-mesh AMX client: what URIs does it connect? (route_uri / connect_uri / its ODL/config %config)
 [2] WLD usp server: does it accept the gl-mesh usp client? (libusp/IMTP, auth socket expectations)
 [3] does a direct ubus DM-GET on the COM object return Initialized NOW? (value already served?)
 [4] gl-mesh amx.lua: exact URI list it loads (backend-dir + uris it configures)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] gl-mesh AMX client URI routing ==")
GLUA = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh"
print(R("strings " + GLUA + "/amx.lua | grep -aiE 'ubus:|usp:|pwhm_usp|route_uri|uris =|WLD_URI|uri =|default.*uri' | sort -u | head -20", t=40)[0])
print("-- gl-mesh ODL/config with uris/backend-dir (if any) --")
print(R("grep -asE 'uris|backend-dir|listen|usp:|ubus:|pwhm' /etc/amx/wld/wld.odl /opt/mtkmesh/island/etc/amx/wld/wld.odl 2>/dev/null | head; "
        "echo ---gl-mesh-uci---; uci show gl-mesh 2>/dev/null | grep -aiE 'amx|uri|backend|usp|listen' | head", t=40)[0])

print("\n== [2] WLD usp server: auth socket expectations ==")
print(R("ls -la /var/run/usp/sockets/authenticated/ 2>/dev/null; echo ---usp-dir---; ls -la /var/run/usp/ 2>/dev/null; "
        "echo ---libusp---; ls -la /usr/lib/libusp* /usr/lib/libuspi* 2>/dev/null", t=40)[0])
print(R("strings /usr/bin/mods/usp/mod-amxb-usp.so | grep -aiE 'authenticated|broker_agent|broker_controller|broker_agent_path|imtp' | sort -u | head -12", t=40)[0])

print("\n== [3] direct ubus DM-GET on the COM object NOW (value already served?) ==")
for obj in ("X_PRPLWARE-COM_WiFiController", "WiFi"):
    for m in ("get_dm", "get", "amxd_dm_get_root", "dm_get", "get_root", "status", "info", "describe"):
        out = R("timeout 6 ubus call %s %s '{}' 2>&1 | head -3" % (obj, m), t=20)[0]
        st = out.strip().replace("\n", " ")
        if st and not st.startswith("Command failed"):
            print("%s.%s => %s" % (obj, m, st[:160]))
print("(no non-failed line above = ubus proxy serves NO DM-GET method; values only via USP channel)")

print("\n== [4] WLD server: is its usp listener actually accepting? (strace-free: check /proc/net + accept) ==")
print(R("echo usp-listener-inodes:; grep -a pwhm_usp /proc/net/unix; echo ---wld-fd-on-pwhm---; "
        "pid=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|head -1); echo wld=$pid; "
        "ls -l /proc/$pid/fd 2>/dev/null | grep -ai '3035799\\|pwhm'; "
        "echo ---any-client-pids---; grep -a '0000000001.*3035799\\|3035799' /proc/net/unix | head", t=40)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-AMMAP (names the exact minimal patch: add usp uri to gl-mesh AMX config | WLD auth-socket missing | ubus DM-GET actually works = event-timing only)")
b.close()
