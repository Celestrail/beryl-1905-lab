"""Chain v2: launch i1905d then gl-mesh persistently via setsid (no nohup on busybox), GL ubus readout + crash guard.
[1] launcher sanity + setsid availability
[2] start i1905d, 15s: alive? ubus i1905d object? log tail
[3] start gl-mesh, 60s: alive? did 'wait i1905d ready' clear? log tails
[4] GL ubus: status (onbd_code!), get_topology, get_wpslist
[5] crash guard (bad-arg delta -> re-block 195) + nft table state
[6] health"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

print("== [0] baseline + cleanup ==")
print("bad-arg baseline:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0")
print("nft gl_195block:", run("nft list tables 2>/dev/null | grep -a gl_195block || echo NOT-BLOCKED", t=40)[:100])
print("cleanup:", run("pkill -f 'run_i1905d.sh' 2>/dev/null; pkill -f 'run_glmesh.sh' 2>/dev/null; pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; sleep 1; echo done", t=40))

print("\n== [1] setsid check + launcher contents ==")
print("setsid:", run("command -v setsid || echo NO-SETSID", t=30)[:60])
print("run_i1905d.sh:", run("cat /opt/mtkmesh/run_i1905d.sh", t=30)[:400])
print("run_glmesh.sh:", run("cat /opt/mtkmesh/run_glmesh.sh", t=30)[:400])

print("\n== [2] start i1905d (setsid, detached) ==")
print(run("setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 15; "
          "echo --procs--; ps | grep -aE 'i1905d|run_i1905d' | grep -av grep | head -4; "
          "echo --ubus--; ubus list | grep -ai 'i1905' || echo no-i1905-ubus; "
          "echo --log--; tail -25 /var/log/gl-i1905d.log", t=90)[:1800])

print("\n== [3] start gl-mesh (setsid, detached) ==")
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >>/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 60; "
          "echo --procs--; ps | grep -aE 'run_glmesh|mtkmesh/island/usr/sbin' | grep -av grep | head -4; "
          "echo --meshlog--; tail -30 /var/log/gl-mesh; "
          "echo --i19log--; tail -12 /var/log/gl-i1905d.log", t=180)[:2800])

print("\n== [4] GL ubus readout ==")
st = run("ubus call gl-mesh status 2>&1 | head -80", t=60)
print("status:", st[:2400] if st else "(empty)")
print("topology:", run("ubus call gl-mesh get_topology 2>&1 | head -40", t=60)[:1000])
print("wpslist:", run("ubus call gl-mesh get_wpslist 2>&1 | head -20", t=40)[:400])
m = re.search(r'"code"\s*:\s*(\d+)', st or "")
print("ONBD CODE:", m.group(1) if m else "(not yet in status)")

print("\n== [5] crash guard ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg now:", now)
if now > 0:
    print("CRASH LINES PRESENT -> re-block 195:")
    print(run("nft add table inet gl_195block; nft add chain inet gl_195block filter_input; "
              "nft add chain inet gl_195block filter_fwd; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; "
              "nft list tables | grep -a gl_195block", t=60)[:400])
else:
    print("no crashes; 195 state unchanged")

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; echo eco-count=$(ps | grep -ac eco)", t=30)[:240])
print("\nDONE-CHAIN2 (status JSON w/ onbd_code + topology + alive procs = adoption window: unblock 195 w/ guard, wait SEARCH/WSC, watch add-nodes)")

