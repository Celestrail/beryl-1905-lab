"""PC-side: download 7-Zip, silent-install to C:\Tools\7zip, extract MTK squashfs root.
No Beryl, no large network transfers (only ~1MB tool)."""
import os, sys, subprocess, time, urllib.request, ssl, stat
ROOT = os.getcwd()
TOOL = "C:\\Tools\\7zip"
SEVENZ = os.path.join(TOOL, "7z.exe")
URL = "https://www.7-zip.org/a/7z2409-x64.exe"

print("== [1] 7-Zip present? ==")
if not os.path.exists(SEVENZ):
    print("downloading 7z2409-x64.exe ...")
    ctx = ssl.create_default_context()
    exe = os.path.join(ROOT, "7z2409-x64.exe")
    if not os.path.exists(exe) or os.path.getsize(exe) < 100000:
        urllib.request.urlretrieve(URL, exe)
    print("installer:", os.path.getsize(exe), "bytes")
    r = subprocess.run([exe, "/S", "/D=" + TOOL], capture_output=True, text=True, timeout=120)
    time.sleep(3)
    print("installer rc:", r.returncode, "| 7z.exe:", os.path.exists(SEVENZ))
if not os.path.exists(SEVENZ):
    print("TOOL FAILED - abort"); sys.exit(1)
subprocess.run([SEVENZ, "help"], capture_output=True, timeout=20)
print("7z version:", subprocess.run([SEVENZ, "i"], capture_output=True, text=True, timeout=20).stdout.splitlines()[0:2])

print("\n== [2] extract MTK squashfs root ==")
root_img = os.path.join(ROOT, "mtk4113_root", "sysupgrade-glinet_gl-mt3000", "root")
fsdir = os.path.join(ROOT, "mtk4113_fs")
r = subprocess.run([SEVENZ, "x", "-y", "-o" + fsdir, "-aoa", root_img],
                   capture_output=True, text=True, timeout=600)
print("extract rc:", r.returncode, "| tail:", (r.stdout or "").strip().splitlines()[-2:] if r.stdout else "")
if os.path.isdir(os.path.join(fsdir, "usr")):
    print("fs tree OK: /usr present")
    print("top:", sorted(os.listdir(fsdir))[:14])
    print("opkg info dir:", os.path.isdir(os.path.join(fsdir, "usr", "lib", "opkg", "info")),
          "| i1905d:", os.path.exists(os.path.join(fsdir, "usr", "sbin", "i1905d")),
          "| gl-mesh:", os.path.exists(os.path.join(fsdir, "usr", "sbin", "gl-mesh")),
          "| /opt/prplmesh:", os.path.isdir(os.path.join(fsdir, "opt", "prplmesh")))
else:
    print("EXTRACT INCOMPLETE:", (r.stdout or "")[-300:])
print("\nDONE-TOOL")
