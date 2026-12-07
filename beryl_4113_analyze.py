"""Analyze the 4.11.3_release2 MTK closed-source tar: extract root squashfs, locate gl-sdk5-mesh
+ onboarding lua modules, compare against Beryl's running version (git-2026.322.14844).
Pure read-only local extraction + read-only Beryl version check. No router state change.
Goal: determine if a clean gl-sdk5-mesh opkg-replace (from 4.11.3) fixes foreign-joiner onboarding
better than a bytecode/overlay patch."""
import os, sys, tarfile, subprocess, io
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

TAR = "mt3000-4.11.3_release2-1226-1127-1795751148.tar"
WORK = "mt3003_411_3_extract"
os.makedirs(WORK, exist_ok=True)

print("== extract 4.11.3 sysupgrade tar ==")
with tarfile.open(TAR, "r:") as tf:
    names = tf.getnames()
    print("tar top entries:", [n for n in names if n.count('/')<=1][:10])
    # extract CONTROL, kernel, root
    tf.extract("sysupgrade-glinet_gl-mt3000/CONTROL", WORK)
    print("CONTROL:", open(os.path.join(WORK,"sysupgrade-glinet_gl-mt3000","CONTROL")).read()[:400])
    # root is a squashfs
    rootf = os.path.join(WORK,"sysupgrade-glinet_gl-mt3000","root")
    with tf.extractfile("sysupgrade-glinet_gl-mt3000/root") as f:
        open(rootf,"wb").write(f.read())
    print("root squashfs size: %.1f MB" % (os.path.getsize(rootf)/1e6))

print("\n== unpack root squashfs (unsquashfs or busybox) ==")
outdir = os.path.join(WORK,"rootfs")
os.makedirs(outdir, exist_ok=True)
# try unsquashfs (may not be installed); fallback to reading the squashfs via Python is hard - use unsquashfs if present
import shutil
unsq = shutil.which("unsquashfs")
if unsq:
    subprocess.run([unsq,"-f","-d",outdir,rootf], check=False, capture_output=True)
    print("unsquashfs ->", outdir)
else:
    print("no unsquashfs on host; will read gl-sdk5-mesh from Beryl + try to locate pkg another way")

def list_files(root):
    res=[]
    for dp,_,fs in os.walk(root):
        for fn in fs: res.append(os.path.join(dp,fn))
    return res

if os.path.isdir(outdir) and os.listdir(outdir):
    allf = list_files(outdir)
    print("rootfs files: %d" % len(allf))
    # gl-sdk5-mesh control + version
    for f in allf:
        if "gl-sdk5-mesh" in f and f.endswith(".control"):
            print("\n-- 4.11.3 gl-sdk5-mesh.control --\n", open(f, errors='replace').read()[:400])
    mesh_lua = [f for f in allf if "gl/mesh/" in f and f.endswith(".lua")]
    print("4.11.3 gl/mesh lua modules: %d" % len(mesh_lua))
    print("has preconfig.lua:", any("preconfig.lua" in f for f in mesh_lua))
    for f in mesh_lua:
        if any(x in f for x in ["onbd_controller","topology","preconfig"]):
            print("  ", f.split('rootfs/')[-1])
    # onbd module version marker
    onbdctl = [f for f in mesh_lua if "onbd_controller" in f]
    if onbdctl:
        print("\n4.11.3 onbd_controller head strings:")
        subprocess.run([subprocess.list2cmdline if False else "strings", onbdctl[0]], capture_output=True)
        data=open(onbdctl[0],'rb').read()
        # print readable ascii runs mentioning preconfig/candidate
        import re
        runs = re.findall(rb'[\x20-\x7e]{6,}', data)
        kw=[r.decode() for r in runs if any(k in r.decode() for k in ("preconfig","direct_candidate","PRECONFIG","allowlist","whitelist","Nokia","nokia","OUI"))]
        print("  keyword runs:", kw[:30])
else:
    print("rootfs not unpacked locally; falling back to Beryl-side comparison only")

print("\n== Beryl CURRENT versions (read-only) ==")
b=BerylSSH()
def q(c,t=60):
    rc,o,e=b.run(c,timeout=t); return (o or "").strip()
print("openwrt:", q("grep -aE 'RELEASE|REVISION' /etc/openwrt_release 2>/dev/null"))
print("gl version:", q("cat /etc/glinet/version 2>/dev/null; cat /usr/share/glinet/version 2>/dev/null; echo end"))
print("gl-sdk5-mesh:", q("grep -aiE 'Package|^Version|^Source' /usr/lib/opkg/info/gl-sdk5-mesh.control 2>/dev/null"))
print("preconfig on beryl:", q("ls /usr/local/lib/lua/5.4/gl/mesh/preconfig.lua 2>&1 | head -1"))
b.close()
print("\n== VERDICT ==")
print("if 4.11.3 gl-sdk5-mesh version > Beryl's AND ships a preconfig/onboarding fix -> clean opkg-replace (keeps overlay+luxuries).")
print("else -> overlay preconfig.lua patch (option 1) remains the path.")
print("DONE-4113")
