"""PC-only, correct ELF64 NEEDED scan of the harvested MTK mesh stack.
For each ELF binary/lib, list DT_NEEDED sonames; classify as:
  BASE   = musl/glibc system base (Beryl already provides; DO NOT bundle)
  GLSPEC = GL/MTK-specific shared lib (MUST bundle in island)
Then print which GLSPEC libs exist in the MTK root (so we know they're harvestable).
No Beryl, no network."""
import os, struct, json
ROOT = os.getcwd()
TP = os.path.join(ROOT, "mtk_transplant", "files")
FS = os.path.join(ROOT, "mtk4113_fs")

def needed(path):
    try:
        d = open(path, "rb").read()
    except Exception:
        return None
    if d[:4] != b"\x7fELF" or d[4] != 2 or d[0x12] != 2:  # 64-bit, little-endian
        return None
    e_shoff, = struct.unpack_from("<Q", d, 0x28)
    shentsize, = struct.unpack_from("<H", d, 0x3A)
    shnum, = struct.unpack_from("<H", d, 0x3C)
    shstrndx, = struct.unpack_from("<H", d, 0x3E)
    if e_shoff == 0 or shnum == 0:
        return []
    secs = []
    for i in range(shnum):
        h = d[e_shoff + i*shentsize : e_shoff + (i+1)*shentsize]
        if len(h) < 64: break
        secs.append(h)
    def sh_name(i):
        off, = struct.unpack_from("<I", secs[i], 0)
        e = d.find(b"\0", e_shoff + shstrndx*shentsize + off and 0, 0)  # placeholder
        return off
    # resolve shstrtab index
    if shstrndx >= len(secs):
        return []
    ss_off, = struct.unpack_from("<Q", secs[shstrndx], 24)
    ss_sz, = struct.unpack_from("<Q", secs[shstrndx], 32)
    shstr = d[ss_off:ss_off+ss_sz]
    def nm(i):
        off, = struct.unpack_from("<I", secs[i], 0)
        e = shstr.find(b"\0", off); return shstr[off:e].decode(errors="replace")
    dyn_off = dyn_sz = dynstr_off = dynstr_sz = 0
    found_dyn = found_str = False
    for i, s in enumerate(secs):
        n = nm(i)
        so, = struct.unpack_from("<Q", s, 24)
        ss, = struct.unpack_from("<Q", s, 32)
        if n == ".dynamic": dyn_off, dyn_sz, found_dyn = so, ss, True
        elif n == ".dynstr": dynstr_off, dynstr_sz, found_str = so, ss, True
    if not found_dyn:
        return []
    out = []
    p = dyn_off
    while p + 16 <= dyn_off + dyn_sz:
        tag, val = struct.unpack_from("<qQ", d, p)
        if tag == 0: break
        if tag == 1:  # DT_NEEDED -> offset into .dynstr
            if found_str:
                e = d.find(b"\0", dynstr_off + val)
                out.append(d[dynstr_off+val : e if e > 0 else dynstr_off+val].decode(errors="replace"))
        p += 16
    return out

BASE_PREFIXES = ("libc.so","libm.so","libpthread.so","libdl.so","librt.so","libgcc_s.so",
                 "libstdc++.so","libc++.so","libc++abi.so","ld-musl","libmvec","libcrypt")
def is_base(soname):
    b = soname
    return any(b.startswith(bp) for bp in BASE_PREFIXES)

# gather needed across all ELFs in the harvest
all_need = {}
elf_count = 0
for root_dir, _, fns in os.walk(TP):
    for fn in fns:
        p = os.path.join(root_dir, fn)
        nd = needed(p)
        if nd is None:
            continue
        elf_count += 1
        rel = os.path.relpath(p, TP)
        all_need[rel] = nd

# union
union = set()
for v in all_need.values(): union.update(v)
base = sorted(s for s in union if is_base(s))
glspec = sorted(s for s in union if not is_base(s))
print("ELF64 files scanned: %d | union NEEDED: %d" % (elf_count, len(union)))
print("\n== BASE (system-provided; EXCLUDE from island) ==")
for s in base: print("  -", s)
print("\n== GLSPEC (MUST bundle into island) ==")
# does MTK root actually contain these?
libdirs = [os.path.join(FS, "usr","lib"), os.path.join(FS,"lib"), os.path.join(FS,"usr","local","lib")]
present = set()
for ld in libdirs:
    if os.path.isdir(ld):
        for x in os.listdir(ld):
            if x.endswith(".so") or ".so." in x:
                present.add(os.path.basename(x))
# a soname may map to a versioned file (libfoo.so.1 -> libfoo.so.1 already in present)
missing = []
for s in glspec:
    hit = s in present or any(p.startswith(s.split(".so")[0]) for p in present if p.split(".so")[0] == s.split(".so")[0])
    print("  %-26s %s" % (s, "in-MTK-root" if hit else "!! NOT in MTK root"))
    if not hit: missing.append(s)
print("\nGLSPEC not found in MTK root: %s" % (missing or "none"))
json.dump({"base": base, "glspec": glspec, "missing_from_mtk": missing},
          open(os.path.join(ROOT, "island_abi_scan.json"), "w"), indent=1)
print("ABI-SCAN-OK")
