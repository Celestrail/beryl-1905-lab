"""Continue after the SSH-drop abort: 195 was re-reset ~2 min ago (fresh OOB, still L2-blocked).
[A] unblock 195 on Beryl (nft delete table inet gl_195block)
[B] re-arm registrar (trigger_onbd_scan + enable_wps pbc dst=all; confirm wps field active/idle->active)
[C] 4-min watch: fresh 195 i1905 activity, WSC 0x0009/0x000c, gl-mesh crash lines
    ('bad argument #2' delta = the TRUE crash signal), 'add nodes success'/on_pairing
[D] GL topology + 195 OOB mesh_status (root_info should list Beryl if joined)"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    last = ""
    for k in range(4):
        try:
            rc, out, err = b.run(cmd, timeout=t)
            last = (out or "").strip()
            return last
        except Exception:
            time.sleep(3)
    return "(ssh drops x4)"

def badarg_count():
    return bsh("grep -ac \"bad argument #2\" /var/log/gl-mesh 2>/dev/null") or "0"

print("== [A] unblock 195 ==")
print(bsh("nft delete table inet gl_195block 2>&1; nft list tables 2>/dev/null | grep -ac gl_195block; echo unblocked"))
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
time.sleep(12)
fresh = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'" % mk_i)
print("195 frames flowing since unblock:", fresh)

print("\n== [B] re-arm registrar ==")
print("trigger_onbd_scan ->", bsh("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -3"))
r = bsh("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -4", t=20)
print("enable_wps pbc@all ->", r or "(empty=ok)")
time.sleep(3)
print("wps field:", bsh("ubus call gl-mesh status 2>/dev/null | grep -aA8 '\"wps\"' | grep -a '\"status\"\\|\"iface\"\\|f8\\|f9' | head -4"))
ba0 = int(badarg_count())
print("baseline bad-arg crash lines:", ba0)

print("\n== [C] watch 4 min ==")
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
mk_p = int(bsh("wc -l < /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null") or 0)
success = False
crashed = False
for i in range(24):
    time.sleep(10)
    wsc = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|0x000c' | tail -3" % mk_i, t=14)
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'" % mk_i, t=14)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|on_pairing|PRECONFIG-CANDIDATE|SUCCESS' | tail -3" % mk_g, t=14)
    ban = int(bsh("grep -ac \"bad argument #2\" /var/log/gl-mesh 2>/dev/null") or 0)
    line = "[%2ds] RX195=%s" % (10 * (i + 1), rx)
    if wsc:
        line += " WSC: " + wsc.replace("\n", " ")[:180]
    if gl:
        line += " GL: " + gl.replace("\n", " ")[:160]
    if ban > ba0:
        line += "  !! gl-mesh CRASH +(%d)" % (ban - ba0)
        crashed = True
    print(line)
    if ban > ba0:
        ba0 = ban
    if "add nodes success" in gl:
        success = True
        break
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
if crashed:
    print(">>> gl-mesh CRASH-LOOP RE-TRIGGERED by 195 -> re-blocking, firmware decision point")
    print(bsh("nft add table inet gl_195block 2>/dev/null; "
              "nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
              "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
              "nft list ruleset inet gl_195block 2>/dev/null | head -8; echo re-blocked"))
else:
    print("\n== [D] final state ==")
    print("GL topology:", bsh("ubus call gl-mesh get_topology 2>/dev/null | head -c 700"))
    print("-- 195 OOB view --")
    try:
        import requests, urllib3
        urllib3.disable_warnings()
        r = requests.get("https://192.168.18.1/login_app.cgi?chk", verify=False, timeout=8,
                         headers={"User-Agent": "Dalvik/2.1.0"})
        j = r.json()
        print("chk: onboard=%s gwstatus=%s" % (j.get("onboard"), j.get("gwstatus")))
        s = requests.Session(); s.verify = False
        s.headers.update({"User-Agent": "Dalvik/2.1.0"})
        try:
            r2 = s.post("https://192.168.18.1/login_app.cgi", data="name=admin&pswd=%s&srip=" % os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__"), timeout=12)
            ms = s.get("https://192.168.18.1/mesh_status_web_app.cgi", timeout=12).json()
            print("195 root_info:", json.dumps(ms.get("root_info"))[:260])
        except Exception as e:
            print("195 mesh_status: (web session lost, %s)" % str(e)[:60])
    except Exception as e:
        print("18.1 unreachable:", str(e)[:60])
    print("GL add-nodes success seen:", success)
b.close()
print("\nDONE")


