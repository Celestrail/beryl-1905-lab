"""Diagnose + fix i1905d so gl-mesh clears its 'wait i1905d ready' (871) and initializes.
READ-heavy first; only patch if a specific safe fix is identified. Beryl stays calm.
[0] ground truth: head/size/linecount of i1905d + gl-mesh entry, boot files, where the real i1905d source lives
[1] i1905d source: find the nft-broute 'set 1' + the fatal error() around it; is it skippable/tolerated?
[2] nft broute hook: does 'type broute' exist under any spelling? ingress? (scratch table, cleaned up)
[3] gl-mesh wait-871 loop: what does it actually check (i1905d ubus? file? UDS)? so we know the true ready signal
[4] health
=> next: minimal patch (skip/tolerate the broute nft add in i1905d source) OR provide the nft chain; then restart i1905d, watch gl-mesh initialize."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

print("== [0] ground truth: entry + boot files ==")
files = I + "/usr/sbin/i1905d " + I + "/usr/sbin/gl-mesh /opt/mtkmesh/boot_i1905d.lua /opt/mtkmesh/boot_glmesh.lua"
cmd = ("for f in " + files + "; do "
       "echo \"--- $f : $(wc -c < $f 2>/dev/null || echo MISSING) bytes ---\"; head -c 160 $f | tr '\\n' ' '; echo; done")
print(run(cmd, t=40)[:1800])
print("boot_i1905d full (should be small prelude+dofile):", run("cat /opt/mtkmesh/boot_i1905d.lua 2>/dev/null; echo <<END>>", t=30)[:1200])

print("\n== [1] locate i1905d REAL source + the broute nft code ==")
print("i1905d-related lua files:", run("find %s -iname '*i1905*' 2>/dev/null | head -20" % I, t=60)[:900])
print("grep broute/ieee1905/nft in i1905 sources:",
      run("grep -rniE 'broute|ieee1905|nft add|meta broute|known_al_macs|35130' %s/usr/local/lib/lua 2>/dev/null | head -30" % I, t=60)[:2200])
print("grep in island files/ tree (if any):",
      run("grep -rniE 'broute|meta broute|ieee1905 nft' %s/files 2>/dev/null | head -20" % I, t=60)[:1200] or "(no /files)")

print("\n== [2] nft broute hook existence (all plausible spellings) ==")
probe = ("for spec in 'type broute hook broute priority 0' 'type ingress hook ingress priority 0' 'type filter hook prerouting priority 0' 'type broute hook broute'; do "
         "echo \"--- $spec ---\"; nft add table bridge _p 2>/dev/null; nft add chain bridge _p c \"{ $spec; policy accept; }\" 2>&1 | head -1; "
         "nft add rule bridge _p c 'meta broute set 1' 2>&1 | head -1; nft delete table bridge _p 2>/dev/null; done")
print(run(probe, t=60)[:1500])

print("\n== [3] what gl-mesh wait-871 actually polls (the ready signal) ==")
print("mesh_core.lua around 871:",
      run("grep -n 'wait i1905d' %s/usr/local/lib/lua/5.4/gl/mesh/mesh_core.lua 2>/dev/null; "
          "awk 'NR>=860 && NR<=895' %s/usr/local/lib/lua/5.4/gl/mesh/mesh_core.lua 2>/dev/null | head -40" % I, t=40)[:2200])
print("i1905 'ready'/'register'/'ubus' markers in i1905 source:",
      run("grep -rniE 'ready|register|ubus|uds_broker|i1905d_ready|signal' %s/usr/local/lib/lua/5.4/gl/mesh/i1905.lua 2>/dev/null | head -20" % I, t=40)[:1500])

print("\n== [4] procs + health ==")
print("i1905d:", run("ps | grep -a 'i1905d' | grep -av grep | head -2 || echo DEAD", t=30)[:150])
print("gl-mesh:", run("ps | grep -aE 'boot_glmesh' | grep -av grep | head -2 || echo DEAD", t=30)[:150])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-I19DIAG (names the exact i1905d broute-fail code + gl-mesh ready-signal -> targeted patch, then relaunch i1905d)")
