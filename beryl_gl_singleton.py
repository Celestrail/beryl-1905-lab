"""Get gl-mesh to initialized:true: clean single-instance restart + confirm AMX backend libamx* resolve + i1905d wifi-ctrl object registered first.
[0] kill ALL gl-mesh + i1905d instances; verify zero
[1] ldd shipped amxb/usp modules with FULL island LD path (libamx* must resolve)
[2] find the AMX runtime/daemon + its config (what loads the amxb/usp modules, what provides wifi-controller object)
[3] hostapd ubus objects (the backend AMX wraps) - present?
[4] /etc/amx contents + i1905d's own ubus/AMX registration
[5] clean restart: i1905d (30s) THEN gl-mesh single (45s); watch X_PRPLWARE wifi-ctrl subscription + initialized
[6] crash guard (keep 195 blocked during stab) + health
READ-dominant + one clean restart; Beryl calm."""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

LDL = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)

print("== [0] kill ALL instances; verify zero ==")
print(run("pkill -9 -f 'boot_glmesh' 2>/dev/null; pkill -9 -f 'boot_i1905d' 2>/dev/null; "
          "pkill -9 -f 'mtkmesh/island/usr/sbin' 2>/dev/null; sleep 3; "
          "ps | grep -aE 'boot_gl|boot_i1905d|mtkmesh/island/usr/sbin' | grep -av grep | head -6 || echo ZERO-GLANCE", t=60)[:400])

print("\n== [1] ldd shipped AMX modules with FULL island LD (libamx* must resolve) ==")
print("amxb:", run("%s ldd /usr/bin/mods/amxb/05-mod-amxb-ubus.so 2>&1 | grep -aE 'libamx|not found' | head -8" % LDL, t=40)[:500] or "(all resolved)")
print("usp :", run("%s ldd /usr/bin/mods/usp/mod-amxb-usp.so 2>&1 | grep -aE 'libamx|not found' | head -8" % LDL, t=40)[:500] or "(all resolved)")
print("island libamx present:", run("ls %s/lib/ %s/usr/lib/ 2>/dev/null | grep -a 'libamx' | tr '\\n' ' ' | head -c 300" % (I, I), t=40)[:300] or "(check /usr/local/lib)")

print("\n== [2] AMX runtime/daemon + what provides the wifi-controller object ==")
print("amx procs now:", run("ps | grep -aiE 'amx|hostapd' | grep -av grep | head -8")[:500])
print("amx bins:", run("ls -la /usr/bin/*amx* /usr/sbin/*amx* 2>/dev/null; command -v amxrt amx-cli amx 2>/dev/null", t=40)[:400])
print("init.d amx/gl services:", run("ls /etc/init.d/ | grep -aiE 'amx|gl-mesh|i1905|prpl|hostapd' | tr '\\n' ' '; echo", t=40)[:300])
print("strings: who references X_PRPLWARE-COM_WiFiController:",
      run("strings " + I + "/usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | grep -ac 'X_PRPLWARE-COM_WiFiController'; "
          "grep -rn 'WiFiController' /etc/amx/ 2>/dev/null | head -5; "
          "find " + I + " -name '*.odl' 2>/dev/null | head -8", t=60)[:700])

print("\n== [3] hostapd ubus objects (AMX backend wraps these) ==")
print(run("ubus list 2>/dev/null | grep -ai hostapd | head; echo --ifaces--; for i in hostapd.ra0 hostapd.rax0 hostapd.rax3 hostapd.wlan0; do echo -n \"$i: \"; ubus call $i info >/dev/null 2>&1 && echo UP || echo down; done", t=60)[:600])

print("\n== [4] /etc/amx + i1905d registration ==")
print(run("ls -la /etc/amx/ 2>/dev/null; echo --odl--; for f in $(find /etc/amx -name '*.odl' 2>/dev/null | head -6); do echo \"# $f\"; head -6 $f; done", t=40)[:1000])
print("i1905d ubus objects:", run("ubus list 2>/dev/null | grep -ai 'i1905\\|1905' | head || echo none", t=40)[:200])

print("\n== [5] clean single-instance restart: i1905d THEN gl-mesh ==")
print(run("setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 30; "
          "echo --i19--; ps | grep -a 'boot_i1905d' | grep -av grep | head -2 || echo I19-DEAD; "
          "tail -6 /var/log/i1905d.log 2>/dev/null", t=150)[:900])
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
          "echo --gl-count--; ps | grep -a 'boot_glmesh' | grep -av grep | wc -l; "
          "echo --wifi-ctrl-sub--; grep -ac 'subscription activation failed' /var/log/gl-mesh; "
          "tail -15 /var/log/gl-mesh", t=180)[:2200])

print("\n== [6] init + topology + crash guard + health ==")
st = run("ubus call gl-mesh status 2>&1 | head -40", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
print("initialized:", ini.group(1) if ini else "?")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -20", t=60)[:700])
print("enable_wps:", run("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3", t=90)[:300])
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg:", now)
print("nft gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo NOT-BLOCKED", t=30)[:80])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-SINGLETON (initialized:true + get_topology live = 195 join window: unblock w/ guard + trigger_onbd_scan + PBC; or name the exact AMX wifi-ctrl gap)")

