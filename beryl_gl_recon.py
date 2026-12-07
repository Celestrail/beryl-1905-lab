"""READ-ONLY RECON: map the GL-mesh requirement onto what Beryl actually has (native vs island).
No daemons launched; Beryl stays calm. Answers: where is gl/mesh/core.lua, iwpriv.so, the files/ tree,
which eco+gl-mesh are native vs island, and what each binary's embedded Lua/files root is."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=90, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I = "/opt/mtkmesh/island"

print("== [1] locate GL mesh Lua tree (gl/mesh/core.lua) EVERYWHERE on Beryl ==")
print(run("find / -path '*gl/mesh/core.lua' 2>/dev/null | head; echo --mesh_shared--; "
          "find / -path '*mesh_shared/utils_vendor/mtkwifi*' -name 'utils.lua' 2>/dev/null | head", t=90)[:900])

print("\n== [2] native vs island eco / gl-mesh / i1905d (which is a real file vs my symlink) ==")
cmd = ("for f in /usr/bin/eco /usr/sbin/gl-mesh /usr/sbin/i1905d; do "
       "printf '%s -> ' $f; if [ -L $f ]; then echo SYMLINK-TO $(readlink $f); "
       "elif [ -f $f ]; then echo REAL-FILE; fi; done; "
       "echo --island--; for f in " + I + "/usr/bin/eco " + I + "/usr/sbin/gl-mesh " + I + "/usr/sbin/i1905d; do "
       "printf '%s: ' $f; [ -f $f ] && echo island-real || echo missing; done")
print(run(cmd, t=40)[:800])

print("\n== [3] native /usr/local/lib/lua/5.4 : is there a gl/ tree? what's in it? ==")
print(run("ls -la /usr/local/lib/lua/5.4/ | head -40; echo --gl-tree--; "
          "find /usr/local/lib/lua/5.4/gl -maxdepth 2 2>/dev/null | head -40", t=60)[:1400])
print("island gl-tree vs native gl-tree (island mesh files present?):", run(
    "ls " + I + "/usr/local/lib/lua/5.4/gl/ | tr '\\n' ' '; echo; ls " + I + "/usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | head -20 | tr '\\n' ' '", t=40)[:700])

print("\n== [4] iwpriv.so anywhere? (native + island) ==")
print(run("find / -name 'iwpriv.so' 2>/dev/null; echo --iwpriv-bin--; find / -name 'iwpriv' 2>/dev/null | head; "
          "echo --native-iwpriv-ls--; ls -la /usr/local/lib/lua/5.4/iwpriv.so 2>/dev/null || echo 'no native iwpriv.so'", t=90)[:700])

print("\n== [5] what files/-root does the gl-mesh binary expect? (embedded strings) ==")
cmd = ("strings " + I + "/usr/sbin/gl-mesh 2>/dev/null | grep -aE 'files/|/usr/(local/)?lib/lua|package.(path|cpath)|/etc/amx|/proc/gl' | sort -u | head -30; "
       "echo --i1905d--; strings " + I + "/usr/sbin/i1905d 2>/dev/null | grep -aE 'files/|/usr/(local/)?lib/lua|package.(path|cpath)|/etc/amx' | sort -u | head -20")
print(run(cmd, t=60)[:1600])

print("\n== [6] does Beryl native gl-mesh have its OWN embedded lua (no external files needed)? ==")
print(run("strings /usr/sbin/gl-mesh 2>/dev/null | grep -ac 'gl.mesh'; echo native-gl-mesh-lines-above; "
          "ls -la /usr/sbin/gl-mesh /usr/sbin/i1905d 2>/dev/null; file /usr/sbin/gl-mesh 2>/dev/null | head -1", t=60)[:700])

print("\n== [7] opkg: is gl-mesh / gl-wifi (iwpriv) / prplmesh installed as packages? ==")
print(run("opkg list 2>/dev/null | grep -aiE 'gl-mesh|gl-wifi|prplmesh|gl-sdk|i1905|lua-uci|lua-cjson' | head -20", t=60)[:700] or "(none listed)")

print("\n== [8] the MTK deploy /files tree that gl-mesh loads — present on Beryl? ==")
cmd = ("ls -la /files 2>/dev/null | head; echo --etc-gl-mesh--; ls /etc/gl-mesh 2>/dev/null | head; "
       "echo --opt-prplmesh--; ls " + I + "/opt/prplmesh 2>/dev/null | head; "
       "find / -maxdepth 5 -name 'mesh_shared' -type d 2>/dev/null | head; "
       "echo --opkg-feed--; cat /etc/opkg.conf 2>/dev/null | head -4")
print(run(cmd, t=90)[:900])

print("\n== [9] health (confirm calm) ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; ps | grep -acE 'gl-mesh|i1905d'", t=30)[:220])
print("\nDONE-RECON (gives native-vs-island truth + exact missing files -> minimal additions only)")
