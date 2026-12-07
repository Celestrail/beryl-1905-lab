"""AMX backend lib fix: island/lib (GL versioned libs: libubox.so.20210516, libubus.so.20251202, libblobmsg_json)
on the devinfo/wld launcher LD path; clean restart; verify X_PRPLWARE objects + gl-mesh init.
[1] patch run-devinfo.sh + run-wld.sh: LD_LIBRARY_PATH += island/lib (in-place sed, keep PATH/boots)
[2] ldd sanity of amxb module with FULL path
[3] kill devinfo+wld; restart devinfo (12s) then wld (30s); logs + amx-cli status (env-prefix fixed)
[4] ubus X_PRPLWARE objects; restart gl-mesh; wifi-ctrl subs stopped? initialized? get_topology? onbd_scan?
[5] crash guard + health + ledger
TRIM-LEDGER unchanged (this fixes launchers only)."""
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

FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"
print("== [1] patch devinfo/wld launchers: island/lib onto LD path ==")
print(run("grep -c 'island/lib:' /opt/mtkmesh/run-devinfo.sh /opt/mtkmesh/run-wld.sh 2>/dev/null; "
          "sed -i 's|LD_LIBRARY_PATH=%s/|LD_LIBRARY_PATH=%s/lib:%s/|g' /opt/mtkmesh/run-devinfo.sh /opt/mtkmesh/run-wld.sh 2>/dev/null; "
          # fallback: rewrite from scratch (idempotent, safe)
          "grep -aq 'island/lib:' /opt/mtkmesh/run-devinfo.sh || cat > /opt/mtkmesh/run-devinfo.sh <<'EOF'\n"
          "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\nexport LD_LIBRARY_PATH=%s\nexec %s/usr/bin/amxrt /etc/amx/device-info/device-info.odl\nEOF\n"
          "grep -aq 'island/lib:' /opt/mtkmesh/run-wld.sh || cat > /opt/mtkmesh/run-wld.sh <<'EOF'\n"
          "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\nexport LD_LIBRARY_PATH=%s\nexec %s/usr/bin/amxrt /etc/amx/wld/wld.odl\nEOF\n"
          "echo --devinfo--; cat /opt/mtkmesh/run-devinfo.sh; echo --wld--; cat /opt/mtkmesh/run-wld.sh"
          % (I, I, I, FULLLD, I, FULLLD, I), t=60)[:1600])
print(run("chmod 755 /opt/mtkmesh/run-devinfo.sh /opt/mtkmesh/run-wld.sh", t=30)[:100])

print("\n== [2] ldd amxb module with FULL path ==")
print("amxb:", run("LD_LIBRARY_PATH=%s ldd /usr/bin/mods/amxb/05-mod-amxb-ubus.so 2>&1 | grep -aE 'not found' | head -6 || echo ALL-RESOLVED" % FULLLD, t=40)[:300])
print("usp :", run("LD_LIBRARY_PATH=%s ldd /usr/bin/mods/usp/mod-amxb-usp.so 2>&1 | grep -aE 'not found' | head -6 || echo ALL-RESOLVED" % FULLLD, t=40)[:300])

print("\n== [3] clean restart devinfo -> wld ==")
print(run("for p in $(ps | grep -aE 'run-devinfo|run-wld' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; "
          "for p in $(ps | grep -aE 'amxrt' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 12; "
          "echo --devinfo--; ps | grep -aE 'device-info' | grep -av grep | head -2 || echo DEAD; tail -6 /var/log/gl-devinfo.log", t=90)[:900])
print(run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 30; "
          "echo --wld--; ps | grep -aE 'wld' | grep -av grep | head -3 || echo DEAD; tail -15 /var/log/gl-wld.log", t=120)[:1500])
print("amx-cli status:", run("env LD_LIBRARY_PATH=%s %s/usr/bin/amx-cli -s status 2>&1 | head -25" % (FULLLD, I), t=60)[:1200])

print("\n== [4] AMX objects + gl-mesh resolution ==")
print("ubus X_PRPLWARE:", run("ubus list 2>/dev/null | grep -aiE 'prplware|X_PRPL' | tr '\\n' ' '; echo; ubus list 2>/dev/null | grep -aice 'prplware'", t=40)[:400])
sub = int((run("tail -200 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print("wifi-ctrl errors last 200 lines (OLD gl-mesh):", sub)
print(run("for p in $(ps | grep -aE 'boot_glmesh' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
          "echo --new-gl--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo DEAD; "
          "echo --sub-errs--; grep -ac 'subscription activation failed' /var/log/gl-mesh; tail -200 /var/log/gl-mesh | grep -ac 'subscription activation failed' || echo 0-new-window; "
          "tail -15 /var/log/gl-mesh", t=200)[:2400])
st = run("ubus call gl-mesh status 2>&1 | head -60", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:900])
print("onbd_scan_status:", run("ubus call gl-mesh onbd_scan_status 2>&1 | head -10", t=60)[:400])

print("\n== [5] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", now, "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:80])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-WLD2 (X_PRPLWARE objects + new gl-mesh subs clean + initialized:true + get_topology = JOIN WINDOW: unblock 195 w/ crash guard + onbd_scan + PBC + watch add-nodes)")

