"""PC-side: download squashfs tooling, then detect the MTK root filesystem type.
No Beryl, no large transfers. [1] pip tooling  [2] untar root  [3] magic detect + report."""
import os, sys, subprocess, tarfile
ROOT = os.getcwd()
PY = sys.executable

print("== [1] download tools (pip, PC-side) ==")
r = subprocess.run([PY, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "python-squashfs", "pyzstd", "lz4"], capture_output=True, text=True, timeout=180)
print("pip rc=%d | tail: %s" % (r.returncode, (r.stderr or r.stdout)[-150:].strip()))
for m in ["python_squashfs", "pysquashfs", "squashfs", "pysqfs", "pyzstd", "lz4"]:
    try:
        __import__(m); print("  import %-14s OK" % m)
    except Exception as e:
        print("  import %-14s -> %s" % (m, str(e)[:50]))

print("\n== [2] untar MTK root ==")
TAR = os.path.join(ROOT, "mt3000-4.11.3_release2-1226-1127-1795751148.tar")
WORK = os.path.join(ROOT, "mtk4113_root")
root_img = os.path.join(WORK, "sysupgrade-glinet_gl-mt3000", "root")
if not os.path.exists(root_img):
    os.makedirs(WORK, exist_ok=True)
    with tarfile.open(TAR) as tf:
        tf.extract(os.path.join("sysupgrade-glinet_gl-mt3000", "root"), WORK, filter="data")
print("root img:", root_img, "size:", os.path.getsize(root_img))

print("\n== [3] magic detection ==")
d = open(root_img, "rb").read(256)
print("first 16:", d[:16])
ubioff = d.find(b"UBI#")
sqoff = d.find(b"hsqs")
print("UBI# at:", ubioff, "| hsqs(squashfs) at:", sqoff)
if ubioff >= 0:
    # search further for squashfs / ext4 inside
    big = open(root_img, "rb").read()
    i = big.find(b"hsqs"); print("hsqs anywhere:", i)
    # ext4 superblock magic at 0x438 (0xEF53 LE)
    e4 = big[0x438:0x43a]
    print("ext4 sb magic at 0x438:", e4.hex(), "(ef53=ext4)" if e4 == b"\x53\xef" else "")
    print("f2fs magic at 0x40:", big[0x40:0x44].hex())
    print("total UBI volume headers:", big.count(b"UBI#"))
    # squashfs inside ubi?
    j = big.find(b"hsqs")
    if j >= 0:
        print("squashfs starts at offset %d; compression bytes@off24: %s ; data@128 magic: %s"
              % (j, big[j+24:j+28].hex(), big[j+128:j+132].hex()))
else:
    big = open(root_img, "rb").read(512)
    print("superblock fields:", "block_size=%d comp_id=%s data@128=%s"
          % (int.from_bytes(big[12:16], "little"), big[24:28], big[128:132].hex()))
    if big[128:132] == b"\xfd7zXZ": print(">> XZ-squashfs confirmed (python lzma multi-stream can do it)")
    if big[128:131] == b"\x5d\x00\x00": print(">> LZMA13 header plausible")
    if big[128:130] == b"\x1f\x8b": print(">> GZIP confirmed")
print("\nDONE-DETECT")
