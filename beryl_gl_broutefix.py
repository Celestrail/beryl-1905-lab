"""Fix i1905d's fatal nft error: retype the bridge ieee1905 'broute' chain to a real broute-type chain.
[A] i1905d/gl-mesh proc state + /usr/sbin symlink recheck (was blank last pass)
[B] kernel broute-hook support probe (SCRATCH table, CORRECT syntax: type broute hook broute priority 0;)
[C] if B ok: retype i1905d's 'broute' chain (filter/prerouting -> broute/broute), keep known_al_macs set
[D] restart i1905d (setsid) -> 20s -> i1905d log (did nft error vanish? alive?), i1905d nft after-state
[E] gl-mesh log: did wait-871 clear? ubus gl-mesh status initialized? onbd_code?
[F] crash guard + health
"""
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

I = "/opt/mtkmesh/island"

print("== [A] proc + symlink truth ==")
print("i1905d alive?", run("ps | grep -a 'i1905d' | grep -av grep | head -3 || echo DEAD", t=30)[:200])
print("gl-mesh alive?", run("ps | grep -aE 'boot_glmesh|run_glmesh' | grep -av grep | head -3 || echo DEAD", t=30)[:200])
cmd = ("for f in /usr/sbin/gl-mesh /usr/sbin/i1905d; do printf '%s: ' $f; "
       "if [ -L $f ]; then echo SYMLINK->$(readlink $f); elif [ -f $f ]; then echo REAL; fi; done")
print("symlinks:", run(cmd, t=30)[:300])
print("i1905d last log:", run("tail -6 /var/log/i1905d.log 2>/dev/null || tail -6 /var/log/gl-i1905d.log 2>/dev/null")[:600])

print("\n== [B] kernel broute-hook probe (scratch table, correct syntax) ==")
probe = ("nft add table bridge _brt_probe 2>/dev/null; "
         "nft add chain bridge _brt_probe c '{ type broute hook broute priority 0; policy accept; }' 2>&1; echo PROBEXIT=$?; "
         "nft add rule bridge _brt_probe c 'meta broute set 1' 2>&1 | head -2; echo RULEPROBEXIT=$?; "
         "nft delete table bridge _brt_probe 2>/dev/null; echo cleaned")
p = run(probe, t=40)
print(p[:700])
prob_ok = "PROBEXIT=0" in p and "RULEPROBEXIT=0" in p
print("=> kernel broute+meta-broute:", "SUPPORTED" if prob_ok else "NOT-CONFIRMED (see above)")

print("\n== [C] retype i1905d 'broute' chain to real broute (if probe ok) ==")
if prob_ok:
    print(run("nft -j list table bridge ieee1905 2>/dev/null | head -20; "
              "nft delete chain bridge ieee1905 broute 2>/dev/null; "
              "nft add chain bridge ieee1905 broute '{ type broute hook broute priority 0; policy accept; }' 2>&1; echo ADDCHAIN=$?; "
              "echo --after--; nft list table bridge ieee1905", t=40)[:900])
else:
    print("kernel broute NOT confirmed -> leaving table as-is; will need alternative")

print("\n== [D] restart i1905d persistent ==")
print(run("pkill -f 'boot_i1905d' 2>/dev/null; pkill -f 'island/usr/sbin/i1905d' 2>/dev/null; sleep 2; "
          "setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 20; "
          "echo --stdout--; cat /var/log/gl-i1905d.log | tail -10; "
          "echo --i19-logger--; tail -15 /var/log/i1905d.log 2>/dev/null; "
          "echo --alive--; ps | grep -a 'i1905d' | grep -av grep | head -2 || echo DEAD", t=120)[:2200])

print("\n== [E] gl-mesh: did the wait clear? ==")
print(run("tail -30 /var/log/gl-mesh; echo --procs--; ps | grep -aE 'boot_glmesh|run_glmesh' | grep -av grep | head -2 || echo DEAD", t=60)[:2000])
st = run("ubus call gl-mesh status 2>&1 | head -60", t=60)
m = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
c = re.search(r'"code"\s*:\s*"(\\?d+|d+)"', st or "")
print("initialized:", m.group(1) if m else "?", "| onbd code:", c.group(1) if c else "(scan status)")
print("topology:", run("ubus call gl-mesh get_topology 2>&1 | head -20", t=60)[:600])

print("\n== [F] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg:", now, "(0=clean)")
if now > 0:
    print(run("nft add table inet gl_195block; nft add chain inet gl_195block filter_input; "
              "nft add chain inet gl_195block filter_fwd; "
              "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; echo RE-BLOCKED", t=60))
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-BROUTE (i1905d alive + gl-mesh past 871 + initialized:true = unblock 195, watch add-nodes / onbd_code)")

