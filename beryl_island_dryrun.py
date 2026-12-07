"""Dry-run: which MTK paths exist on open base vs which island files to link (create-if-missing only).
[1] Beryl: check each MTK target (usr/bin/eco, amxrt, usr/sbin/i1905d, gl-mesh, gl-mesh-old-ip-guard,
    usr/local/lib, usr/lib/amx, etc/amx, etc/init.d/gl-mesh, usr/share/model_images, www)
[2] PC: island lib list (which .so basenames to link into /usr/lib if missing)
[3] open-base /usr/lib .so inventory (to know collisions -> skip)
No changes yet - just the exact link plan."""
import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=90, retry=2):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(8)
import time

print("== [1] MTK-path presence on open base ==")
print(run("for p in /usr/bin/eco /usr/bin/amxrt /usr/bin/amx-cli /usr/sbin/i1905d /usr/sbin/gl-mesh "
          "/usr/sbin/gl-mesh-old-ip-guard /usr/local/lib /usr/lib/amx /usr/lib/amxrt /etc/amx "
          "/etc/init.d/gl-mesh /usr/share/model_images /www /opt/mtkmesh/island; do "
          "if [ -e $p ]; then echo \"PRESENT: $p\"; else echo \"ABSENT:  $p\"; fi; done", t=60))
print("open-base /usr/bin/eco? :", run("ls -la /usr/bin/eco 2>/dev/null || echo absent", t=30))

print("\n== [2] island .so basenames to link (if absent) ==")
d = json.load(open(os.path.join(os.getcwd(), "mtk_island", "island_manifest.json")))
libs = sorted({os.path.basename(f["file"]) for f in d["files"] if f["file"].startswith("usr/lib/") and (f["file"].endswith(".so") or ".so." in f["file"])})
print("island usr/lib .so count:", len(libs))
print("\n".join(libs[:60]))
open("mtk_island/libs_to_link.txt", "w").write("\n".join(libs))

print("\n== [3] open-base /usr/lib .so inventory (collision check) ==")
have = set(l.strip() for l in run("ls /usr/lib/*.so* 2>/dev/null | xargs -n1 basename | sort -u", t=60).splitlines() if l.strip())
print("open-base .so count:", len(have))
must_link = [l for l in libs if l not in have]
skip = [l for l in libs if l in have]
print("will link (absent on base): %d -> %s" % (len(must_link), must_link[:25]))
print("skip (present on base): %d -> %s" % (len(skip), skip[:15]))
open("mtk_island/libs_must_link.txt", "w").write("\n".join(must_link))

print("\n== [4] open-base key lib sonames (lua/ssl/ubus/amx) ==")
print(run("ls /usr/lib/ | grep -aE 'liblua|libssl|libcrypto|libubus|libamx|libffi|libevent|libunwind|libnl|libyajl|libprotobuf' | tr '\\n' ' '")[:500])

print("\n== [5] island usr/lib subdirs (amx/amxrt/pcm-manager) ==")
print("\n".join(sorted({f["file"] for f in d["files"] if f["file"].startswith("usr/lib/amx")})[:8]))
print("\n== [6] www tree (mesh UI) sample ==")
print("\n".join(sorted({f["file"] for f in d["files"] if f["file"].startswith("www")})[:15]))
print("www file count:", sum(1 for f in d["files"] if f["file"].startswith("www")))

print("\n== [7] Beryl: /etc/amx copied earlier? ==")
print(run("ls /etc/amx 2>/dev/null | tr '\\n' ' '; echo; ls /etc/amx/wld 2>/dev/null | tr '\\n' ' '", t=40)[:300])
print("\nDONE-DRYRUN (next: beryl_island_link.py - create the links + vendor init + start)")
