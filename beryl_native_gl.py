"""Native GL mesh on open line: revert my island symlinks, use the open-base GL stack, start it.
[0] which of /usr/sbin/i1905d /usr/sbin/gl-mesh /usr/bin/eco /usr/bin/amxrt are MY symlinks vs open-base files
[1] revert island symlinks -> open-base originals (so GL stack is ABI-native to open line)
[2] GL mesh auto-start mechanism on open base: init scripts + apk packages + gl-cloud
[3] gl-mesh UCI + enable + start the NATIVE stack (amxrt->wld->i1905d->gl-mesh)
[4] verify: ubus gl-mesh object, i1905d proc, /var/log/gl-mesh, GL web UI, 195 ARP
[5] health. No MTK graft needed - open line is native."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=120, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

print("== [0] symlink audit (mine vs open-base) ==")
print(run("for p in /usr/sbin/i1905d /usr/sbin/gl-mesh /usr/sbin/gl-mesh-old-ip-guard "
          "/usr/bin/eco /usr/bin/amxrt /usr/bin/amx-cli /usr/lib/amx /usr/lib/amxrt "
          "/usr/share/model_images /usr/local/lib; do "
          "t=$(test -L $p && echo SYMLINK || test -e $p && echo FILE || echo ABSENT); "
          "echo \"$p = $t\"; done", t=40))
print("symlink targets:", run("for p in /usr/sbin/i1905d /usr/sbin/gl-mesh /usr/bin/amxrt; do "
          "[ -L $p ] && echo \"$p -> $(readlink $p)\"; done", t=40))

print("\n== [1] GL mesh apk packages on open base ==")
print(run("apk info 2>/dev/null | grep -aiE 'gl-sdk4-mesh|gl-sdk5-mesh|gl-mesh|gl-wld|i1905d|prplmesh|amx' | head -12", t=60) or "(none in apk db - check /lib/apk/packages)")
print(run("ls /lib/apk/packages/ 2>/dev/null | grep -aiE 'gl|mesh|i1905|amx|wld' | head -20" , t=40) or "(no gl/mesh apk packages)")
print("open-base gl/mesh lua:", run("ls /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | wc -l; ls /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | head -8 | tr '\\n' ' '", t=40)[:300] or "(open base has NO gl/mesh lua - only island does)")

print("\n== [2] GL mesh init scripts (open base) ==")
print(run("ls /etc/init.d/ | grep -aiE 'gl-|mesh|amx|i1905|wld|gl_'; echo ---; for f in $(ls /etc/init.d/ 2>/dev/null | grep -aiE 'gl-mesh|gl_wlan|gl_mesh'); do echo \"## $f\"; head -5 /etc/init.d/$f; done", t=40)[:500] or "(no gl-mesh init on open base - the add-on)")

print("\n== [3] gl-mesh UCI (already controller+onboard) ==")
print(run("uci get gl-mesh.@base[0].mode; uci get gl-mesh.@base[0].enabled; uci get gl-mesh.@base[0].onboard 2>&1", t=40))

# decision point: is the open base's GL mesh a full native install (has i1905d+gl-mesh+eco+amxrt+lua+libamx all as real files) or do we NEED the island?
print("\n== [4] does open base have the FULL GL stack natively (no island) ? ==")
print(run("echo i1905d:; file /usr/sbin/i1905d 2>/dev/null | head -1; "
          "echo gl-mesh:; file /usr/sbin/gl-mesh 2>/dev/null | head -1; "
          "echo eco:; file /usr/bin/eco 2>/dev/null | head -1; "
          "echo amxrt:; file /usr/bin/amxrt 2>/dev/null | head -1; "
          "echo libamx:; ls /usr/lib/libamxa.so /usr/lib/libamxb.so 2>/dev/null; "
          "echo glmeshlua:; ls /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null || echo 'NO gl/mesh/core.lua in open base'", t=40))

print("\n== [5] 195 presence (ARP) + health ==")
print(run("ip neigh | grep -aiE 'e0:1f:2b|ac:8f:a9' | head -4; echo ---; uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=40)[:300])
print("\nDONE-NATIVE (verdict: open-base-native GL stack vs must-keep-island)")
