"""Chain4: create missing 'bridge ieee1905' nft table+broute chain (+rule), restart i1905d, watch gl-mesh clear its wait.
[1] nft: table bridge ieee1905, chain broute (policy accept), add i1905 broute rule
[2] restart i1905d (setsid) -> 20s -> logs: server started + any NEW errors
[3] gl-mesh log: did 'wait i1905d ready' clear? what next?
[4] ubus gl-mesh status / topology; i1905d process alive?
[5] crash guard + health"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

print("== [1] create bridge ieee1905 nftables (missing table/chain) ==")
print(run("nft add table bridge ieee1905; nft add chain bridge ieee1905 broute '{ type broute; hook broute priority 0; policy accept; }'; "
          "nft add rule bridge ieee1905 broute ether daddr MAC_03 ether type 35130 counter meta broute set 1 accept; "
          "nft list table bridge ieee1905", t=60)[:800])

print("\n== [2] restart i1905d persistent ==")
print(run("pkill -f 'boot_i1905d' 2>/dev/null; pkill -f 'island/usr/sbin/i1905d' 2>/dev/null; sleep 2; "
          "setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 20; "
          "echo --stdout--; cat /var/log/gl-i1905d.log | tail -12; "
          "echo --logger-log--; grep -a 'i1905d' /var/log/messages 2>/dev/null | tail -8; "
          "echo --where-does-i1905-log--; ls /var/log/ | grep -ai '1905'; "
          "tail -15 /var/log/i1905d.log 2>/dev/null || tail -15 /var/log/i1905d 2>/dev/null || true", t=120)[:2400])

print("\n== [3] gl-mesh: did the wait clear? ==")
print(run("tail -30 /var/log/gl-mesh; echo --procs--; ps | grep -aE 'boot_glmesh|boot_i1905d' | grep -av grep | head -4", t=60)[:1800])

print("\n== [4] GL ubus ==")
st = run("ubus call gl-mesh status 2>&1 | head -80", t=60)
print("status:", (st or "(empty)")[:1800])
m = re.search(r'"code"\s*:\s*(\d+)', st or "")
print("ONBD CODE:", m.group(1) if m else "(none)")
print("topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:800])

print("\n== [5] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg:", now)
if now > 0:
    print(run("nft add table inet gl_195block; nft add chain inet gl_195block filter_input; nft add chain inet gl_195block filter_fwd; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; echo RE-BLOCKED", t=60))
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-CHAIN4 (i1905d alive past nft + gl-mesh past wait-871 + status JSON w/ onbd_code = unblock 195 + PBC/SEARCH -> add nodes)")

