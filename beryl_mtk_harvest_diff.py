"""STAGE-1b: filter the MTK harvest to ONLY packages missing from Beryl's open line.
[1] Beryl: apk info -L (installed + file lists) -> which closure pkgs already exist
[2] PC: rebuild transplant tarball with only the missing pkgs' files (+ their unique .so deps)
Result: small diff-set that can be overlaid onto Beryl without clobbering system libs."""
import os, sys, time, re, tarfile, hashlib, shutil, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
STAGE_ALL = os.path.join(ROOT, "mtk_transplant")
FS = os.path.join(ROOT, "mtk4113_fs")
O = os.path.join(FS, "usr", "lib", "opkg", "info")
manifest = json.load(open(os.path.join(STAGE_ALL, "manifest.json")))
closure_all = manifest["pkgs"]
print("closure (all): %d pkgs" % len(closure_all))

def q(c, t=60, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(6)

print("== [1] Beryl installed apk inventory ==")
inv = q("apk info -n 2>/dev/null | tr '\\n' '\\t'")
if inv.startswith("CONNFAIL"):
    time.sleep(10); inv = q("apk info -n 2>/dev/null | tr '\\n' '\\t'")
installed = set(inv.split("\t")) if inv and not inv.startswith("CONNFAIL") else set()
print("installed pkgs: %d | sample: %s" % (len(installed), sorted(installed)[:10]))
open(os.path.join(ROOT, "beryl_apk_installed.txt"), "w").write("\n".join(sorted(installed)))

# normalize: a closure pkg 'libc' present if any installed pkg name starts with it
def has(p):
    base = p
    return any(base == i or i.startswith(base + "-") for i in installed) or \
           any(i.split("[")[0].split("_")[0] == base for i in installed)

missing = [p for p in closure_all if not has(p)]
present = [p for p in closure_all if p in closure_all and has(p)]
print("\nMISSING on open line (%d):" % len(missing))
for p in missing: print("  +", p)
print("\nalready present (will SKIP, keep system versions): %d" % len(present))

# files belonging to missing pkgs only
pkgs_missing_set = set(missing)
files = set()
for p in sorted(pkgs_missing_set):
    l = os.path.join(O, p + ".list")
    if os.path.exists(l):
        files.update(x.strip().lstrip("/") for x in open(l, encoding="utf-8", errors="replace") if x.strip())
files = sorted(f for f in files if f and os.path.isfile(os.path.join(FS, f)))
print("\nfiltered harvest files: %d" % len(files))

# ELF NEEDED closure ONLY among the missing pkgs' shared libs
def needed(path):
    import struct
    try:
        d = open(path, "rb").read()
    except Exception: return []
    if d[:4] != b"\x7fELF" or d[4] != 2: return []
    off, = struct.unpack_from("<I", d, 28); shnum, = struct.unpack_from("<H", d, 60)
    shstrndx, = struct.unpack_from("<H", d, 62); shoff, = struct.unpack_from("<Q", d, 32)
    secs = []
    for i in range(shnum):
        sh = d[shoff+i*64: shoff+i*64+64]
        if len(sh) < 64: break
        secs.append(sh)
    names = None; dynstr = None; dyn = []
    for i, sh in enumerate(secs):
        off2, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
        s = d[off2:off2+sz]
        if i == shstrndx: names = s.split(b"\0")
        def nm(sh):
            if names is None: return ""
            o2, = struct.unpack_from("<I", sh, 16); sz2, = struct.unpack_from("<I", sh, 24)
            return d[o2:o2+sz2].split(b"\0", 1)[0].decode(errors="replace")
        if nm(sh) == ".dynstr": dynstr = d[off2:off2+sz]
        if nm(sh) == ".dynamic": dyn = (off2, sz)
    if dynstr is None or dyn is None: return []
    o2, sz2 = dyn; out = []; p2 = o2
    while p2 + 16 <= o2 + sz2:
        tag, val = struct.unpack_from("<qq", d, p2)
        if tag == 0: break
        if tag == 1:
            s = b""; idx = val
            while True:
                c = dynstr[idx:idx+1]
                if not c or c == b"\0": break
                s += c; idx += 1
            out.append(s.decode())
        p2 += 16
    return out

avail = set()
for libdir in ("usr/lib", "usr/local/lib"):
    dp = os.path.join(FS, libdir)
    if os.path.isdir(dp): avail.update("usr/" + "local/lib/" if False else libdir.split("/",1)[0] + "/" + f for f in os.listdir(dp) if f.endswith(".so") or ".so." in f)
avail = set(os.path.join(F, f).replace("\\", "/") for F in ("usr/lib","usr/local/lib","lib") if os.path.isdir(os.path.join(FS, F)) for f in os.listdir(os.path.join(FS, F)) if f.endswith(".so") or ".so." in f)

missing_libs = set()
frontier = [f for f in files if f.endswith(".so") or ".so." in f or f.split("/")[0] in ("usr","opt") and f.count("/") < 3]
seen = set(frontier)
while frontier:
    f = frontier.pop()
    for lib in needed(os.path.join(FS, f)):
        cands = [a for a in avail if os.path.basename(a) == lib or a.endswith("/" + lib)]
        for c in cands:
            if c not in seen:
                seen.add(c); missing_libs.add(c)
                if c.endswith(".so") or ".so." in c: frontier.append(c)
print("lib-closure extra files: %d" % len(missing_libs))

final_files = sorted(set(files) | missing_libs)
STAGE2 = os.path.join(ROOT, "mtk_transplant_diff")
if os.path.isdir(STAGE2): shutil.rmtree(STAGE2)
tot = 0; mm = []
for f in final_files:
    src = os.path.join(FS, f)
    if not os.path.isfile(src): continue
    dst = os.path.join(STAGE2, "files", f)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst); tot += os.path.getsize(src)
    mm.append({"file": f, "size": os.path.getsize(src),
               "sha256": hashlib.sha256(open(src,"rb").read()).hexdigest()[:16]})
json.dump({"pkgs_missing": missing, "files": mm, "total_bytes": tot},
          open(os.path.join(STAGE2, "manifest.json"), "w"), indent=1)
TGZ = os.path.join(ROOT, "mtk4113_mesh_diff.tar.gz")
with tarfile.open(TGZ, "w:gz") as t:
    t.add(STAGE2, arcname="diff")
print("\nDIFF tarball: %s  %.1f MB (%d files)" % (os.path.basename(TGZ), os.path.getsize(TGZ)/1e6, len(mm)))
print("DONE-DIFF")
