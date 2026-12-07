"""beryl_gl_confirm.py - reconnect-safe: confirm 195 join after reset (RX just went 0->4).
 [0] Beryl reachable now? guard/badarg/COM/procs
 [1] the 4 RX lines from 195 (what did it send: 0x0007 search? 0x0009 WSC?)
 [2] gl-mesh: any add_node/onboard/topology lines; get_topology; web topology
 [3] open-controller agents
 [4] 195 web @8.195 back? workMode (is it now Beacon/joiner)?
 [5] decide: adopted (topo has e0:1f:2b) -> keep open; else re-block (dump). crash-guard both ways.
"""
import os, sys, time, subprocess
sys.path.insert(0, os.getcwd())
DUMP = "/tmp/gl_195block.nft"

def ssh_run(cmd, t=60):
    from beryl_ssh import BerylSSH
    s = BerylSSH()
    for a in range(4):
        try:
            rc, o, e = s.run(cmd, timeout=t)
            return o + (("|ERR:" + e) if e.strip() else ""), rc
        except Exception:
            s.client = None; s.connect()
    return "SSH-FAIL", 1

print("== [0] guard ==")
print(ssh_run("echo up=$(cut -d' ' -f1 /proc/uptime) blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
              "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh) COM=$(ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM) "
              "gl=$(ps|grep -ac boot_glmesh) i19=$(ps|grep -ac boot_i1905d)", t=60)[0])

print("\n== [1] the RX lines from 195 ==")
print(ssh_run("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -14", t=40)[0])

print("\n== [2] gl-mesh adoption ==")
print(ssh_run("grep -aE 'add_node|add nodes|onboard|Agent|topology|notify|initialized' /var/log/gl-mesh | tail -14", t=40)[0])
topo = ssh_run("ubus call gl-mesh get_topology 2>&1", t=40)[0]
print("get_topology:", topo[:500])

print("\n== [3] open-controller ==")
print("agents:", ssh_run("grep -ac 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log", t=30)[0].strip())
print(ssh_run("grep -a 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log | tail -3", t=30)[0])

print("\n== [4] 195 web back? ==")
back = None
for cand in ("192.168.8.195", "192.168.18.1"):
    p = subprocess.run("ping -n 1 -w 1500 " + cand, shell=True, capture_output=True, text=True, timeout=25)
    if "TTL" in p.stdout:
        back = cand
        break
print("195 at:", back or "NONE")
if back:
    try:
        from nokia_beacon2 import Beacon2
        w = Beacon2(back, "admin", "__PSK_CANDIDATE__")
        if w.login():
            r = w.s.get(w.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=15)
            print("workMode:", r.text.split("\r\n\r\n",1)[-1][:100])
            r = w.s.get(w.base + "/login_app.cgi?chk", timeout=15)
            print("chk:", [l for l in r.text.split("\r\n\r\n",1)[-1].splitlines() if "onboard" in l or "gw" in l][:4])
    except Exception as ex:
        print("195 read failed:", str(ex)[:90])

print("\n== [5] decide ==")
adopted = "e0:1f:2b" in topo and "Command failed" not in topo
ba0 = "0"
crashed = ssh_run("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip() not in ("0",)
if not adopted and crashed:
    print("re-blocking (crash):")
    print(ssh_run("nft -f " + DUMP + "; echo now-blocked=$(nft list tables|grep -ac gl_195block)", t=40)[0])
elif not adopted:
    # give one more 60s settle, then re-block
    time.sleep(60)
    topo2 = ssh_run("ubus call gl-mesh get_topology 2>&1", t=40)[0]
    adopted = "e0:1f:2b" in topo2 and "Command failed" not in topo2
    if adopted:
        print("adopted on settle - keeping open")
    else:
        print("not adopted - re-blocking")
        print(ssh_run("nft -f " + DUMP + "; echo now-blocked=$(nft list tables|grep -ac gl_195block)", t=40)[0])
else:
    print("ADOPTED - keeping open")
print("\n== [6] health ==")
print(ssh_run("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
              "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=30)[0])
print("\nDONE-CONFIRM (topo-has-195 + initialized = 195 joined; else RX content named + re-blocked)")

