"""Post-WLD: gl-mesh restart with WiFi DM objects now published; read the NEW error class (or success).
[0] WLD alive + object inventory (WiFi.*, X_PRPLWARE literal, Device)
[1] gl-mesh single restart; 60s: sub-errors stopped? new error text? wait-i1905d cleared?
[2] gl-mesh status initialized/get_topology/onbd; trigger_onbd_scan + onbd_code
[3] if still failing: grep wld ODLs for the COM object gl-mesh wants (which ODL exposes X_PRPLWARE-COM_*)
[4] i1905d alive + RX; crash guard (195 stays blocked); health
No wifi reload (on Beryl uplink); 195 L2-blocked throughout."""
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
            time.sleep(6)

print("== [0] WLD objects inventory ==")
print("wld alive:", run("ps | grep -a 'boot_wld' | grep -av grep | head -1 || echo WLD-DEAD", t=30)[:150])
print("object counts:", run("echo wifi=$(ubus list 2>/dev/null | grep -ac '^WiFi'); echo xprpl=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE'); "
      "echo device=$(ubus list 2>/dev/null | grep -ac '^Device'); echo total=$(ubus list 2>/dev/null | wc -l)", t=40)[:300])
print("X_PRPLWARE-ish names:", run("ubus list 2>/dev/null | grep -aiE 'X_PRPLWARE|COM_WiFi|COM_Agent' | head -10 || echo none-literal", t=40)[:400])
print("WiFi.Network present?", run("ubus list 2>/dev/null | grep -aiE '^WiFi\\.' | tr '\\n' ' ' | head -c 400", t=40)[:400])

print("\n== [1] gl-mesh single restart; 60s watch ==")
print("baseline sub-errs tail500:", int((run("tail -500 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0")))
print(run("for p in $(ps | grep -a 'boot_glmesh' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; sleep 2; "
          "setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 60; "
          "echo --ps--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo GL-DEAD; "
          "echo --new-window--; tail -250 /var/log/gl-mesh | grep -av 'subscription activation failed' | grep -aiE 'err|info|warn' | head -20; "
          "echo --sub-growth--; c1=$(tail -500 /var/log/gl-mesh | grep -ac 'subscription activation failed'); echo last250-window-subcount=$c1", t=200)[:2600])

print("\n== [2] gl-mesh state ==")
st = run("ubus call gl-mesh status 2>&1", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:900])
print("get_wpslist:", run("ubus call gl-mesh get_wpslist 2>&1 | head -10", t=60)[:400])
print("enable_wps pbc:", run("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -4", t=120)[:300])

print("\n== [3] if still failing: which ODL exposes the COM object gl-mesh wants ==")
print("ODL COM strings:", run("grep -arl 'COM_WiFiController' /etc/amx/ /opt/prplmesh 2>/dev/null | head; "
      "strings %s/usr/local/lib/lua/5.4/gl/mesh/amx.lua 2>/dev/null | grep -aoE 'X_PRPLWARE-[A-Za-z._]+' | sort -u | head -15" % I, t=40)[:700])

print("\n== [4] i1905d + crash guard + health ==")
print("i1905d:", run("ps | grep -a 'boot_i1905d' | grep -av grep | head -1 || echo DEAD", t=30)[:120],
      "| RX-195:", run("grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null || echo 0", t=20)[:10])
ba = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", ba, "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-POSTWLD (gl-mesh sub-success + initialized:true + get_topology = UNBLOCK 195 w/ guard + PBC/onbd scan -> add-nodes; else the ODL gap named)")

