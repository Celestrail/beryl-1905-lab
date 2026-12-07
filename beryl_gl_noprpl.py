"""Start NATIVE open-base GL prplmesh (beerocks_controller+agent) -> register X_PRPLWARE-COM objects -> gl-mesh initialized.
Firmware-native path (route-required-to-existing). 195 stays L2-blocked; crash-guard re-blocks on bad-arg growth.
[0] snapshot: gl-mesh proc + bad-arg + 195-block + native prplmesh ODL/config layout
[1] native prplmesh: how it's enabled (uci) + its ODL source (who registers X_PRPLWARE-COM)
[2] start /etc/init.d/prplmesh (native); 25s: procs (controller/agent) alive? X_PRPLWARE-COM on ubus now?
[3] if COM objects appear: restart gl-mesh single; 45s; WiFiController sub-err FROZEN? initialized? get_topology? onbd_code?
[4] crash guard: bad-arg delta -> RE-BLOCK 195 + stop prplmesh if loop
[5] health + honest state
Beryl calm: short observes, no radio reload, one native service start."""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")
I = "/opt/mtkmesh/island"

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

def reblock():
    return run("/usr/sbin/nft.real add table inet gl_195block 2>/dev/null; /usr/sbin/nft.real add chain inet gl_195block filter_input 2>/dev/null; "
               "/usr/sbin/nft.real add chain inet gl_195block filter_fwd 2>/dev/null; "
               "/usr/sbin/nft.real add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
               "/usr/sbin/nft.real add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
               "echo RE-BLOCKED", t=60)

base_bad = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("== [0] snapshot ==")
print("gl-mesh procs:", run("ps | grep -a 'boot_glmesh' | grep -av grep | wc -l", t=30)[:20],
      "| i1905d:", run("ps | grep -a 'boot_i1905d' | grep -av grep | wc -l", t=30)[:20])
print("bad-arg base:", base_bad, "| 195:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo NOT-BLOCKED", t=30)[:50])
if "NOT-BLOCKED" in run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo NOT-BLOCKED", t=30):
    print("ensuring 195 L2-blocked first:", reblock())

print("\n== [1] native prplmesh: enable + ODL source ==")
print("uci prplmesh enable/mode:", run("uci get prplmesh.config.enabled 2>/dev/null; echo mode=$(uci get prplmesh.config.mode 2>/dev/null); "
      "ls /opt/prplmesh/ 2>/dev/null; echo --odl--; ls /opt/prplmesh/config/ 2>/dev/null | head", t=40)[:600])
print("who defines X_PRPLWARE-COM on open base:", run("grep -rla 'X_PRPLWARE-COM' /opt/prplmesh/ 2>/dev/null | head -8; "
      "echo --amx-com--; find /opt/prplmesh -name '*.odl' 2>/dev/null | head -8; "
      "echo --service--; grep -aiE 'register_process|odl|amx|COM' /etc/init.d/prplmesh 2>/dev/null | head -15", t=60)[:1400])

print("\n== [2] start native prplmesh; 25s; X_PRPLWARE-COM? ==")
print("native prplmesh already running?", run("ps | grep -aE 'beerocks_controller|beerocks_agent' | grep -av grep | head -4 || echo NOT-RUNNING", t=30)[:300])
print(run("uci set prplmesh.config.enabled=1 2>/dev/null; uci commit prplmesh 2>/dev/null; "
          "/etc/init.d/prplmesh start 2>&1 | head -8; sleep 25; "
          "echo --procs--; ps | grep -aE 'beerocks_controller|beerocks_agent|beerocks_fronthaul' | grep -av grep | head -6 || echo NO-PRPLMESH-PROC; "
          "echo --logs--; tail -15 /var/log/prplmesh* 2>/dev/null; tail -8 /tmp/beerocks/logs/*.log 2>/dev/null | head -20; "
          "echo --COM--; n=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'); echo COM-objects=$n; "
          "ubus list 2>/dev/null | grep -aiE 'X_PRPLWARE-COM' | head -8", t=150)[:2600])
com_now = int((run("ubus list 2>/dev/null | grep -ac 'X_PRPLWARE-COM'", t=30) or "0"))
print("X_PRPLWARE-COM objects now:", com_now)

print("\n== [3] if COM objects present -> restart gl-mesh, check init ==")
if com_now > 0:
    print(run("for p in $(ps | grep -a 'boot_glmesh' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
              "setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
              "echo --ps--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo GL-DEAD; "
              "echo --sub-growth--; c=$(tail -300 /var/log/gl-mesh | grep -ac 'subscription activation failed'); echo last300-subcount=$c; "
              "tail -12 /var/log/gl-mesh", t=180)[:2200])
    st = run("ubus call gl-mesh status 2>&1 | head -50", t=60)
    ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
    cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
    print("initialized:", ini.group(1) if ini else "(?)", "| onbd:", cod.group(1) if cod else "(none)")
    print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -25", t=60)[:800])
    print("get_wpslist:", run("ubus call gl-mesh get_wpslist 2>&1 | head -12", t=40)[:400])
else:
    print("COM objects still 0 -> native prplmesh did NOT register them; log tail:")
    print(run("tail -25 /var/log/prplmesh* 2>/dev/null; tail -12 /tmp/beerocks/logs/*.log 2>/dev/null; "
              "ps | grep -aE 'beerocks' | grep -av grep | head -4", t=40)[:1400])

print("\n== [4] crash guard ==")
now_bad = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg: %s -> %s" % (base_bad, now_bad))
if now_bad > base_bad:
    print("CRASH GROWTH -> re-block 195:", reblock())
    print("consider: /etc/init.d/prplmesh stop" , "-> leaving prplmesh state as-is for inspection")
print("195 block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo NOT-BLOCKED", t=30)[:50])

print("\n== [5] health + honest state ==")
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56; echo gl=$(ps|grep -ac boot_glmesh) i19=$(ps|grep -ac boot_i1905d) prpl=$(ps|grep -ac beerocks)", t=30)[:260])
print("\nDONE-NATIVE-PRPLMESH (X_PRPLWARE-COM registered + gl-mesh initialized:true + get_topology = UNBLOCK-195 window; else native prplmesh log names why it didn't publish)")


