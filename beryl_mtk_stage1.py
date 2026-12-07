"""STAGE 1 (PC-only, read-only on devices): build the MTK->open-line transplant manifest.
[1] untar MTK 4.11.3 sysupgrade -> root squashfs; unsquashfs -> fs/
[2] opkg world scan: mesh-related packages (prplmesh/i1905d/beerocks/gl-sdk5-mesh/libprplware/amx...)
    + Depends: closure (from .control files)
[3] file lists (from .list files) -> exact files to harvest
[4] ELF NEEDED resolution on the harvested binaries -> transitive .so.* closure from MTK root
[5] stage everything into stage/ (path-preserved) + mtk4113_mesh_transplant.tar.gz + manifest.json
Output: compact report (pkg counts, top-level file groups, total size)."""
import os, sys, json, tarfile, struct, hashlib, subprocess, shutil

ROOT = os.getcwd()
TAR = os.path.join(ROOT, "mtk4113_root")
FS  = os.path.join(TAR, "fs")
STAGE = os.path.join(ROOT, "mtk_transplant_stage")

print("== [1] extract ==")
if not os.path.isdir(FS):
    os.makedirs(TAR, exist_ok=True)
    inner = os.path.join(TAR, "sysupgrade-glinet_gl-mt3000")
    if not os.path.exists(os.path.join(inner, "root")):
        with tarfile.open(os.path.join(ROOT, "mt3000-4.11.3_release2-1226-1127-1795751148.tar")) as tf:
            tf.extractall(TAR, filter="data")
            print("untarred")
    root_img = os.path.join(inner, "root")
    print("unsquashfs ...")
    r = subprocess.run(["unsquashfs", "-d", FS, root_img], capture_output=True, text=True)
    print("unsquashfs rc=%d tail=%s" % (r.returncode, (r.stdout or r.stderr or "").strip().splitlines()[-1][:80] if (r.stdout or r.stderr) else "?"))
print("fs top:", sorted(os.listdir(FS))[:20])

OINFO = os.path.join(FS, "usr", "lib", "opkg", "info")
print("\n== [2] mesh-related packages + dep closure ==")
pkgs = sorted(set(f[:-6] for f in os.listdir(OINFO) if f.endswith(".list")))
print("total opkg packages in MTK root:", len(pkgs))
KEY = ("prpl", "beerock", "i1905", "onf", "gl-sdk5-mesh", "amxrt", "amx-cli", "libamx", "libprplware", "amxb")
seed = [p for p in pkgs if any(k in p for k in KEY)]
print("seed pkgs:", seed)

def depsof(p):
    c = os.path.join(OINFO, p + ".control")
    if not os.path.exists(c): return []
    txt = open(c, encoding="utf-8", errors="replace").read()
    m = [l for l in txt.splitlines() if l.startswith("Depends:")]
    if not m: return []
    items = [x.strip() for x in m[0][8:].split(",")]
    out = []
    for it in items:
        nm = it.split("(")[0].strip()
        if nm and nm in pkgs: out.append(nm)
    return out

closure = set(seed); frontier = list(seed)
while frontier:
    p = frontier.pop()
    for d in depsof(p):
        if d not in closure: closure.add(d); frontier.append(d)
print("dep closure size:", len(closure))

print("\n== [3] file lists -> harvest set ==")
files = set()
for p in sorted(closure):
    lst = os.path.join(OINFO, p + ".list")
    if os.path.exists(lst):
        files.update(l.strip() for l in open(lst, encoding="utf-8", errors="replace") if l.strip())
    else:
        c = os.path.join(OINFO, p + ".control")
        if os.path.exists(c):  # no .list -> at least record name
            files.add("/")
files = {f for f in files if f != "/" and f.lstrip("/")}
# keep only real files that exist in fs (dirs are created on install)
real = [f for f in files if os.path.exists(os.path.join(FS, f)) and os.path.isfile(os.path.join(FS, f))]
print("harvest files:", len(real), "| groups:",
      {g: sum(1 for f in real if f.startswith(g)) for g in
       ("/usr/sbin/", "/usr/bin/", "/opt/prplmesh/", "/etc/config/", "/etc/amx/", "/usr/lib/", "/usr/local/")})

print("\n== [4] ELF NEEDED closure ==")
def needed(path):
    try:
        d = open(path, "rb").read(256)
    except Exception: return []
    if d[:4] != b"\x7fELF" or d[4] != 2: return []
    off, = struct.unpack_from("<I", d, 28)
    shnum, = struct.unpack_from("<H", d, 60)
    shstrndx, = struct.unpack_from("<H", d, 62)
    shoff, = struct.unpack_from("<Q", d, 32)
    hdrs = []
    for i in range(shnum):
        sh = d[shoff + i*64: shoff + i*64 + 64] if len(d) >= shoff + i*64 + 64 else None
        if sh is None: break
        hdrs.append(sh)
    def secname(sh):
        off2, = struct.unpack_from("<I", sh, 16)
        sz, = struct.unpack_from("<I", sh, 24)
        return d[off2:off2+sz]
    shstrtab = None
    for i, sh in enumerate(hdrs):
        if i == shstrndx:
            off2, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
            shstrtab = d[off2:off2+sz]
    def nm(sh):
        if shstrtab is None: return ""
        o = secname(sh)
        try: return o.split(b"\0",1)[0].decode()
        except Exception: return ""
    dynamic = None
    for sh in hdrs:
        if nm(sh) == ".dynamic":
            off2, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
            dynamic = (off2, sz)
    if dynamic is None: return []
    o, sz = dynamic
    ents = []
    p = o
    while p + 8 <= o + sz:
        tag, val = struct.unpack_from("<qq", d, p)
        if tag == 0: break
        ents.append((tag, val)); p += 8
    # DT_STRTAB(5) may point to vaddr -> convert via .dynamic's own file offset approximation:
    # for our purpose, use the string table file offset = the .dynstr section offset
    dynstr = None
    for sh in hdrs:
        if nm(sh) == ".dynstr":
            off2, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
            dynstr = d[off2:off2+sz]
    if dynstr is None: return []
    out = []
    for tag, val in ents:
        if tag == 1:  # DT_NEEDED
            s = b""
            while True:
                c = dynstr[val:val+1]
                if not c or c == b"\0": break
                s += c; val += 1
            out.append(s.decode())
    return out

lib_files = [f for f in real if f.endswith(".so") or ".so." in f]
bin_files = [f for f in real if f.startswith(("usr/sbin/", "usr/bin/", "opt/prplmesh/")) and os.path.getsize(os.path.join(FS, f)) > 0]
extra = set()
frontier = [f for f in bin_files] + lib_files
seen = set(frontier)
while frontier:
    f = frontier.pop()
    for n in needed(os.path.join(FS, f)):
        # find matching file in fs
        cand = [g for g in os.listdir(os.path.join(FS, "usr", "lib")) if g.startswith(n.split(".")[0] + ".") ] if os.path.isdir(os.path.join(FS, "usr", "lib")) else []
        # match by soname-ish prefix: libfoo.so.N -> libfoo.so (any version present)
        base = n.split(".so")[0] + ".so" if ".so" in n else n
        cand = [g for g in os.listdir(os.path.join(FS, "usr", "lib")) if g == n or (g.startswith(base))]
        for c in cand:
            p2 = "usr/lib/" + c
            if p2 not in seen:
                seen.add(p2); extra.add(p2)
                if c.endswith(".so") or ".so." in c:
                    frontier.append(p2)
print("lib closure added:", len(extra), sorted(extra)[:15], "...") if extra else print("no extra libs needed (static/self-contained or already in set)")

harvest = sorted(real) + sorted(extra)
print("FINAL harvest size:", len(harvest))

print("\n== [5] stage + tarball + manifest ==")
if os.path.isdir(STAGE): shutil.rmtree(STAGE)
tot = 0
manifest = []
for f in harvest:
    src = os.path.join(FS, f)
    dst = os.path.join(STAGE, "files", f)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst); tot += os.path.getsize(src)
    manifest.append({"file": f, "size": os.path.getsize(src),
                    "sha256": hashlib.sha256(open(src,"rb").read()).hexdigest()[:16]})
json.dump({"pkgs": sorted(closure), "files": manifest, "total_bytes": tot},
          open(os.path.join(STAGE, "manifest.json"), "w"), indent=1)
tgz = os.path.join(ROOT, "mtk4113_mesh_transplant.tar.gz")
import tarfile as tf2
with tf2.open(tgz, "w:gz") as t:
    t.add(STAGE, arcname="transplant")
print("tarball:", tgz, "%.1f MB" % (os.path.getsize(tgz)/1e6))
print("harvest %d files, %.1f MB (uncompressed)" % (len(harvest), tot/1e6))
print("top-level layout:")
for g in ("/usr/sbin/i1905d", "/opt/prplmesh/bin", "/etc/config/prplmesh", "/usr/lib/lua"):
    hit = [f for f in harvest if f.startswith(g)][:8]
    print(" ", g, "->", hit if hit else "(no files)")
print("STAGE1-DONE (next: PC-http transfer -> Beryl overlay install + init + start + 195 adopt test)")
