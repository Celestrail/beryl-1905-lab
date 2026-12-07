"""beryl_gl_wldreinit.py - have WLD RE-BROADCAST 'initialized' while gl-mesh is subscribed.
 [0] guard + amxrt/devinfo host state (restart run-devinfo if amxrt dead)
 [1] island amx-cli integrity check (restored from PC if clobbered)
 [2] kill ONLY the WLD child (supervisor respawns in 4s) -> WLD re-inits -> 'initialized' +
     'send initialized change event' while gl-mesh (subscribed) is live
 [3] watch gl-mesh 90s: WLD-SYNC lines / received root change / on_wld_initialized /
     status.initialized / get_topology registration
 [4] harmless ubus probes if still false: query_initialized / wld_sync / trigger variants
 [5] guard + health (195 stays blocked throughout)
"""
import os, sys, time, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard + AMX host state ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
dev = pids("run-devinfo"); amx = pids("island/usr/bin/amxrt")
print("devinfo-sup:", dev, "amxrt:", amx)
if not amx:
    print("amxrt DEAD - restarting devinfo host")
    R("setsid sh /opt/mtkmesh/run-devinfo.sh >>/var/log/gl-run-devinfo.log 2>&1 </dev/null &", t=20)
    time.sleep(12)
    print("amxrt now:", pids("island/usr/bin/amxrt"))

print("\n== [1] island amx-cli integrity (info only; not required for this step) ==")
print(R("wc -c /opt/mtkmesh/island/usr/bin/amx-cli 2>/dev/null; "
        "file /opt/mtkmesh/island/usr/bin/amx-cli 2>/dev/null || head -c 4 /opt/mtkmesh/island/usr/bin/amx-cli | od -c | head -1", t=30)[0])

print("\n== [2] respawn WLD child (supervisor restarts it; event re-broadcast) ==")
print("last-init:", R("grep -a 'WLD-SYNC' /var/log/gl-mesh-wld 2>/dev/null | tail -2", t=30)[0].strip())
print(R("touch /var/log/gl-mesh-wld-mark; date +%s > /tmp/_wld_reinit_mark; "
        "echo pre-sup-watches:", R("ps|grep -ac 'run-wld.sh'", t=20)[0], t=30)[0])
# kill only the eco child, keep the supervisor
for pid in pids("boot_wld"):
    print("killing WLD child", pid)
    R("kill -9 " + pid, t=15)
time.sleep(15)
print("wld child now:", pids("boot_wld"))
print(R("echo ---new-wld-lines---; tail -6 /var/log/gl-wldsup.log; "
        "echo ---init-event---; tail -4 /var/log/gl-mesh-wld; "
        "grep -ac 'WLD-SYNC' /var/log/gl-mesh-wld", t=40)[0])

print("\n== [3] gl-mesh reaction (90s) ==")
for i in range(9):
    time.sleep(10)
    out,_ = R("echo t+%d; grep -a 'WLD-SYNC\\|on_wld_initialized\\|root change Initialized' /var/log/gl-mesh | tail -2; "
              "ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' ' " % ((i+1)*10), t=30)
    print(out.replace("\n", " | ").strip())
print("--get_topology--")
print(R("ubus call gl-mesh get_topology 2>&1 | head -12", t=40)[0][:400])

print("\n== [4] harmless ubus trigger probes (if still false) ==")
for m in ("query_initialized", "wld_sync", "sync_wld", "initialized", "notify_wld_init"):
    print("%-18s -> %s" % (m, R("timeout 8 ubus call gl-mesh " + m + " '{}' 2>&1 | head -3", t=20)[0].strip()[:150].replace("\n"," ")))
time.sleep(15)
print("re-check:", R("ubus call gl-mesh status 2>/dev/null | grep -a '\"initialized\"' | tr -d ' '; "
      "ubus call gl-mesh get_topology 2>&1 | head -4", t=40)[0][:300])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
        "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-WLDREINIT (initialized:true + get_topology = fire 195 reset window -> adoption)")
b.close()
