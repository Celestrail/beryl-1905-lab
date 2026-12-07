"""beryl_gl_verify2.py - wait for Beryl SSH to recover, then verify 195 join (NO reset re-fire).
 [0] reconnect probe (retry x6, 20s apart) until Beryl reachable
 [1] guard: blocked/badarg/COM/procs
 [2] RX from 195 + what it sent (0x0007 search? WSC?) + i1905d tail
 [3] gl-mesh adoption + get_topology + web node
 [4] open-controller agents
 [5] 195 web @8.195 workMode now?
 [6] decision: adopted->keep open / not->re-block (dump). health.
"""
import os, sys, time, subprocess
sys.path.insert(0, os.getcwd())
DUMP = "/tmp/gl_195block.nft"

def ssh_run(cmd, t=60, retries=6, wait=20):
    """reconnect-safe; on first batch, keep retrying so Beryl has time to recover."""
    from beryl_ssh import BerylSSH
    s = BerylSSH()
    for a in range(retries):
        try:
            rc, o, e = s.run(cmd, timeout=t)
            return o + (("|ERR:" + e) if e.strip() else ""), rc
        except Exception as ex:
            sys.stderr.write("\n[ssh retry %d/%d] %s\n" % (a+1, retries, str(ex)[:90]))
            try: s.client = None
            except: pass
            time.sleep(wait)
    return "SSH-FAIL: " + str(ex)[:120], 1

print("== [0] reconnect to Beryl (retries) ==")
out, rc = ssh_run("echo UP=$(cut -d' ' -f1 /proc/uptime) blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
                  "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh) COM=$(ubus list 2>/dev/null|grep -ac X_PRPLWARE-COM) "
                  "gl=$(ps|grep -ac boot_glmesh) i19=$(ps|grep -ac boot_i1905d) wld=$(ps|grep -ac boot_wld)", t=40)
print(out)
if out.startswith("SSH-FAIL"):
    print("Beryl still unreachable after retries - dropbear likely still churning; re-run this script in a bit.")
    sys.exit(0)

print("\n== [2] RX from 195 ==")
print("rx count:", ssh_run("grep -ac 'e0:1f:2b' /var/log/i1905d.log", t=30)[0].strip())
print(ssh_run("grep -a 'e0:1f:2b' /var/log/i1905d.log | tail -12", t=40)[0])

print("\n== [3] gl-mesh adoption ==")
print(ssh_run("grep -aE 'add_node|add nodes|onboard|Agent|notify|initialized|topology' /var/log/gl-mesh | tail -14", t=40)[0])
topo = ssh_run("ubus call gl-mesh get_topology 2>&1", t=40)[0]
print("get_topology:", topo[:500])

print("\n== [4] open-controller ==")
print("agents:", ssh_run("grep -ac 'Agents connected' /tmp/beerocks/logs/beerocks_controller.log", t=30)[0].strip())

print("\n== [5] 195 web @8.195 ==")
back = None
for cand in ("192.168.8.195", "192.168.18.1"):
    p = subprocess.run("ping -n 1 -w 1500 " + cand, shell=True, capture_output=True, text=True, timeout=25)
    if "TTL" in p.stdout:
        back = cand; break
print("195 at:", back or "NONE")
if back:
    try:
        from nokia_beacon2 import Beacon2
        w = Beacon2(back, "admin", "__PSK_CANDIDATE__")
        if w.login():
            r = w.s.get(w.base + "/whw_beacon_mode_app_status_web_app.cgi?getWorkMode", timeout=15)
            print("workMode:", r.text.split("\r\n\r\n",1)[-1][:100])
            r = w.s.get(w.base + "/whw_meshstatus_app.cgi", timeout=15)
            print("root_info:", [l for l in r.text.split("\r\n\r\n",1)[-1].splitlines() if "RootMac" in l or "OnboardStatus" in l][:3])
    except Exception as ex:
        print("195 read failed:", str(ex)[:90])

print("\n== [6] decision ==")
adopted = "e0:1f:2b" in topo and "Command failed" not in topo
ba = ssh_run("grep -ac 'bad argument #2' /var/log/gl-mesh", t=30)[0].strip()
crashed = ba not in ("0",)
if not adopted:
    time.sleep(60)
    topo = ssh_run("ubus call gl-mesh get_topology 2>&1", t=40)[0]
    adopted = "e0:1f:2b" in topo and "Command failed" not in topo
if adopted:
    print("ADOPTED - keeping 195 unblocked; verify >5min stability next")
else:
    print("not adopted (crashed=%s) - re-blocking" % crashed)
    print(ssh_run("nft -f " + DUMP + "; echo now-blocked=$(nft list tables|grep -ac gl_195block)", t=40)[0])
print("\n== health ==")
print(ssh_run("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) "
              "badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=30)[0])
print("\nDONE-VERIFY2 (topo-has-195+initialized = joined; else re-blocked + 195 state named)")

