"""PC-local harvest: from the extracted MTK root, build the mesh-stack transplant set.
opkg world scan -> seed (prplmesh/beerock/i1905d/onf/gl-mesh/amx) -> Depends closure ->
.list file lists -> copy (path-preserved) -> mtk4113_mesh_transplant.tar.gz + manifest.
Pure PC-side; the only artifact that will ever touch Beryl is this small tarball."""
import os, json, hashlib, tarfile, re, shutil, struct
ROOT = os.getcwd()
FS = os.path.join(ROOT, "mtk4113_fs")
O = os.path.join(FS, "usr", "lib", "opkg", "info")
STAGE = os.path.join(ROOT, "mtk_transplant")
TGZ = os.path.join(ROOT, "mtk4113_mesh_transplant.tar.gz")

def depsof(p):
    c = os.path.join(O, p + ".control")
    if not os.path.exists(c): return []
    for line in open(c, encoding="utf-8", errors="replace"):
        if line.startswith("Depends:"):
            out = []
            for it in line[8:].split(","):
                nm = it.split("(")[0].strip()
                if nm and nm in pkgs: out.append(nm)
            return out
    return []

pkgs = sorted(set(f[:-5] for f in os.listdir(O) if f.endswith(".list")))
print("opkg packages in MTK root:", len(pkgs))

# what ships the key mesh paths? (ground truth, via .list files)
path_owner = {}
for p in pkgs:
    l = os.path.join(O, p + ".list")
    if not os.path.exists(l): continue
    for x in open(l, encoding="utf-8", errors="replace"):
        x = x.strip().lstrip("/")
        if x in ("usr/sbin/i1905d", "usr/sbin/gl-mesh", "usr/bin/prplmesh_cli", "usr/bin/eco"):
            path_owner.setdefault(x, []).append(p)
print("key path owners:", path_owner)

seed = [p for p in pkgs if re.search(r"prpl|beerock|i1905|^onf|gl-sdk5-mesh|gl-mesh|^amx|libamx|libprplware", p, re.I)]
print("seed:", seed)
closure = set(seed); frontier = list(seed)
while frontier:
    p = frontier.pop()
    for d in depsof(p):
        if d not in closure: closure.add(d); frontier.append(d)
# EXCLUDE kernel modules (MTK k5.4 kmods cannot load on the open line's 6.12 kernel)
kmods = {p for p in closure if p.startswith("kmod-") or re.match(r"^mod-", p) or ".ko" in p}
closure -= kmods
print("closure: %d pkgs (excluded kmods: %s)" % (len(closure), sorted(kmods)))
for p in sorted(closure):
    cpath = os.path.join(O, p + ".control")
    ver = "?"
    if os.path.exists(cpath):
        c = open(cpath, encoding="utf-8", errors="replace").read()
        m = re.search(r"^Version:\s*(\S+)", c, re.M)
        ver = m.group(1) if m else "?"
    print("  %-28s %s" % (p, ver))

# file lists (skip /usr/lib/modules* .ko files - kmods already excluded)
files = set()
for p in sorted(closure):
    l = os.path.join(O, p + ".list")
    if os.path.exists(l):
        files.update(x.strip().lstrip("/") for x in open(l, encoding="utf-8", errors="replace") if x.strip())
files = sorted(f for f in files if f and os.path.isfile(os.path.join(FS, f)))
files = [f for f in files if not f.endswith(".ko") and not f.startswith("usr/lib/modules")]
print("harvest files:", len(files))

# ELF NEEDED resolution
def needed(path):
    try:
        d = open(path, "rb").read(4096)
    except Exception: return []
    if d[:4] != b"\x7fELF": return []
    e_shoff, = struct.unpack_from("<Q", d, 32)
    if e_shoff == 0 or e_shoff > os.path.getsize(path): 
        # no section headers in first 4k region we read; reread
        d = open(path, "rb").read()
        e_shoff, = struct.unpack_from("<Q", d, 32)
    shoff, = struct.unpack_from("<I", d, 0x28)
    shnum, = struct.unpack_from("<H", d, 0x3e)
    shstrndx, = struct.unpack_from("<H", d, 0x40)
    secs = []
    for i in range(shnum):
        sh = d[shoff+i*64: shoff+i*64+64]
        if len(sh) < 64: break
        secs.append(sh)
    def nm(i):
        off, = struct.unpack_from("<I", secs[i], 16)
        sz, = struct.unpack_from("<I", secs[i], 24)
        s = d[off:off+sz]
        return s.split(b"\0",1)[0].decode(errors="replace")
    dynstr = None
    for i, sh in enumerate(secs):
        if i == shstrndx:
            off, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
            names = d[off:off+sz].split(b"\0")
        if nm(i) == ".dynstr":
            off, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
            dynstr = d[off:off+sz]
    if dynstr is None or shstrndx >= len(secs): return []
    out = []
    for i, sh in enumerate(secs):
        if nm(i) != ".dynamic": continue
        off, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
        p2 = off
        while p2 + 16 <= off + sz:
            tag, val = struct.unpack_from("<qq", d, p2)
            if tag == 0: break
            if tag == 1:  # DT_NEEDED
                s = b""
                idx = val
                while True:
                    c = dynstr[idx:idx+1]
                    if not c or c == b"\0": break
                    s += c; idx += 1
                out.append(s.decode(errors="replace"))
            p2 += 16
    return out

USRLIB = os.path.join(FS, "usr", "lib")
available_libs = set(os.listdir(USRLIB)) if os.path.isdir(USRLIB) else set()
def find_lib(soname):
    if soname in available_libs: return soname
    base = soname.split(".so")[0] + ".so"
    for a in available_libs:
        if a == soname or a.startswith(base):
            return "usr/lib/" + a
    return None

extra = set()
frontier = [f for f in files if (f.endswith(".so") or ".so." in f or f.startswith("usr/sbin/") or f.startswith("usr/bin/") or f.startswith("opt/"))]
seen = set(frontier)
while frontier:
    f = frontier.pop()
    for lib in needed(os.path.join(FS, f)):
        hit = find_lib(lib)
        if hit and hit not in seen:
            seen.add(hit); extra.add(hit)
            if hit.endswith(".so") or ".so." in hit:
                pass
print("lib closure added:", len(extra), sorted(extra)[:12])

# also add /etc config for the mesh pkgs even if .list omitted (opkg ships them)
manifest = []
if os.path.isdir(STAGE): shutil.rmtree(STAGE)
tot = 0
allfiles = sorted(set(files) | extra)
for f in allfiles:
    src = os.path.join(FS, f)
    if not os.path.isfile(src): continue
    dst = os.path.join(STAGE, "files", f)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst); tot += os.path.getsize(src)
    manifest.append({"file": f, "size": os.path.getsize(src),
                    "sha256": hashlib.sha256(open(src,"rb").read()).hexdigest()[:16]})
json.dump({"pkgs": sorted(closure), "seed": seed, "files": manifest, "total_bytes": tot},
          open(os.path.join(STAGE, "manifest.json"), "w"), indent=1)
with tarfile.open(TGZ, "w:gz") as t:
    t.add(STAGE, arcname="transplant")
print("harvest %d files, %.1f MB uncompressed -> tarball %.1f MB" %
      (len(manifest), tot/1e6, os.path.getsize(TGZ)/1e6))
print("\n== layout summary ==")
groups = {}
for m in manifest:
    g = "/".join(m["file"].split("/")[:3])
    groups[g] = groups.get(g, 0) + 1
for g, n in sorted(groups.items(), key=lambda x: -x[1])[:22]:
    print("  %-32s %d files" % (g, n))
print("STAGE1-PC-DONE (next: transfer ONLY this tarball to Beryl + overlay install + start i1905d/prplmesh + 195 adopt)")
