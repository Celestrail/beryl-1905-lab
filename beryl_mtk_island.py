"""STAGE-1c: correct diff (apk/db/installed) + ABI island check, PC-centric.
[1] Beryl: installed names from /lib/apk/db/installed (works even with empty world) + system lib inventory
[2] PC: closure minus Beryl-present minus base-system => island set; ELF NEEDED vs island+system;
    report externals that must resolve to system (expect only libc/pthread = OK on musl)
[3] emit mtk4113_mesh_island.tar.gz (small, prefix-ready) + island_manifest.json
"""
import os, sys, time, re, json, tarfile, shutil, hashlib, struct
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
FS = os.path.join(ROOT, "mtk4113_fs")
O = os.path.join(FS, "usr", "lib", "opkg", "info")

def q(c, t=60, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(6)

print("== [1] Beryl installed pkgs (apk db) ==")
inv = q("grep -a '^P:' /lib/apk/db/installed 2>/dev/null | cut -c3- | sort -u")
if inv.startswith("CONNFAIL"):
    time.sleep(10); inv = q("grep -a '^P:' /lib/apk/db/installed 2>/dev/null | cut -c3- | sort -u")
if inv.startswith("CONNFAIL") or not inv:
    print("Beryl unreachable / no installed db - abort safely"); sys.exit(1)
installed = set(inv.splitlines())
print("installed pkgs: %d | mesh-ish present: %s" %
      (len(installed), sorted(p for p in installed if re.search(r"prpl|mesh|i1905|beerock|amx", p, re.I))))
open(os.path.join(ROOT, "beryl_apk_installed.txt"), "w").write(inv)

syslibs = q("ls /usr/lib /lib 2>/dev/null | sort -u | tr '\\n' ' '")
syslibset = set((syslibs or "").split())
print("system libs: %d (openssl sonames: %s, lua: %s)" % (
    len(syslibset),
    [x for x in syslibset if re.match(r"lib(crypto|ssl|openssl)\.so", x)][:6],
    [x for x in syslibset if re.match(r"liblua", x)][:4]))

print("\n== [2] island set ==")
pkgs = sorted(set(f[:-5] for f in os.listdir(O) if f.endswith(".list")))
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
seed = [p for p in pkgs if re.search(r"prpl|beerock|i1905|gl-sdk5-mesh|gl-wld|^amx|libamx|libimtp|libusp|libsahtrace|lua-eco|lua-amx|lua-ffi", p, re.I)]
closure = set(seed); frontier = list(seed)
while frontier:
    p = frontier.pop()
    for d in depsof(p):
        if d not in closure: closure.add(d); frontier.append(d)
closure -= {p for p in closure if p.startswith("kmod-") or p.startswith("mod-") or p == "kernel"
            or p in ("libc","libpthread","librt","libgcc1","zlib")}   # base-system, provided by musl/alpine
bypk = {}
for p in sorted(closure):
    l = os.path.join(O, p + ".list")
    if os.path.exists(l):
        bypk[p] = [x.strip().lstrip("/") for x in open(l, encoding="utf-8", errors="replace") if x.strip()]
files = set()
for p in closure: files.update(f for f in bypk.get(p, []) if f and os.path.isfile(os.path.join(FS, f)))
files = sorted(files)

def needed(path):
    try: d = open(path, "rb").read()
    except Exception: return []
    if d[:4] != b"\x7fELF" or d[4] != 2: return []
    shoff, = struct.unpack_from("<I", d, 0x28); shnum, = struct.unpack_from("<H", d, 0x3e)
    shstrndx, = struct.unpack_from("<H", d, 0x40)
    if shoff == 0 or shoff > len(d): return []
    secs = [d[shoff+i*64: shoff+i*64+64] for i in range(shnum) if shoff+i*64+64 <= len(d)]
    names = None; dynstr = None; dyn = None
    for i, sh in enumerate(secs):
        off, = struct.unpack_from("<I", sh, 16); sz, = struct.unpack_from("<I", sh, 24)
        s = d[off:off+sz]
        if i == shstrndx: names = s
        if names is not None:
            nmoff, = struct.unpack_from("<I", sh, 20)
            nm = names[nmoff:names.find(b"\0", nmoff)].decode(errors="replace") if names else ""
        else: nm = ""
        if nm == ".dynstr": dynstr = s
        if nm == ".dynamic": dyn = s
    if dynstr is None or dyn is None: return []
    out = []; p2 = 0
    while p2 + 16 <= len(dyn):
        tag, val = struct.unpack_from("<qq", dyn, p2)
        if tag == 0: break
        if tag == 1:
            s = b""; idx = val
            while True:
                c = dynstr[idx:idx+1]
                if not c or c == b"\0": break
                s += c; idx += 1
            out.append(s.decode(errors="replace"))
        p2 += 16
    return out

island_libs = set(f for f in files if f.endswith(".so") or ".so." in f)
USRLIB = os.path.join(FS, "usr", "lib")
LIBROOTS = []
for ld in ("usr/lib", "usr/local/lib", "lib"):
    dp = os.path.join(FS, ld)
    if os.path.isdir(dp):
        LIBROOTS.extend(os.path.join(ld, f) for f in os.listdir(dp) if f.endswith(".so") or ".so." in f)
MUSL = {"libc.so","libc.so.6","libpthread.so.0","librt.so.1","libdl.so","libm.so","libgcc_s.so.1","libm.so.6"}

def lib_home(lib):
    # system (Beryl's open base provides) -> exclude ; musl -> provide ; island -> bundle
    if any(lib == s or os.path.basename(lib) == s for s in syslibset):
        return "system"
    if lib in MUSL:
        return "musl"
    if any(os.path.basename(i) == lib for i in island_libs) or any(os.path.basename(i) == lib for i in LIBROOTS):
        return "island"
    return "??"

unres = {}
frontier = [f for f in files]
while frontier:
    f = frontier.pop()
    for lib in needed(os.path.join(FS, f)):
        home = lib_home(lib)
        # if MTK root actually provides this lib, we must bundle it (Beryl's open base may lack it)
        if home in ("island", "??"):
            cands = [c for c in LIBROOTS if os.path.basename(c) == lib]
            if cands:
                for c in cands:
                    if c not in island_libs and c not in set(files):
                        island_libs.add(c)
                    frontier.append(c)
            else:
                unres.setdefault(lib, set()).add(os.path.basename(f))
        elif home == "system":
            pass  # Beryl provides; do NOT bundle
print("lib resolution: island now carries %d shared libs" % len(island_libs))
print("UNRESOLVED NEEDED (not system, not musl, not in MTK root = a real gap):")
if unres:
    for lib, users in sorted(unres.items()):
        print("  %-24s needed by: %s" % (lib, sorted(users)[:4]))
else:
    print("  none - island is self-contained (bundle GL libs, resolve musl/system at runtime)")

# extra = island libs added beyond the closure file lists
extra = sorted(island_libs - set(files))
# walk the extra libs' own NEEDED so we don't leave a transitive GL lib missing
frontier2 = [c for c in extra]
while frontier2:
    f = frontier2.pop()
    for lib in needed(os.path.join(FS, f)):
        if lib in MUSL or any(lib == s or os.path.basename(lib) == s for s in syslibset): continue
        cands = [c for c in LIBROOTS if os.path.basename(c) == lib]
        for c in cands:
            if c not in island_libs and c not in set(files):
                island_libs.add(c); extra.append(c)
                if c.endswith(".so") or ".so." in c: frontier2.append(c)

final_files = sorted(set(files) | set(extra))
print("island files: %d (+%d extra GL libs bundled)" % (len(final_files), len(extra)))
spec = sorted(lib for lib in island_libs if any(k in lib for k in ("openssl","lua","stdcpp","event","amx","prpl","i1905","eco","protobuf","yajl","unwind","libnl")))
print("GL-specific lib families the island will bundle (these override/dup open-base where present on the island path only):")
for lib in spec: print("  ", lib)

print("\n== [3] emit island tarball ==")
STG = os.path.join(ROOT, "mtk_island")
if os.path.isdir(STG): shutil.rmtree(STG)
tot = 0; mm = []
for f in final_files:
    src = os.path.join(FS, f)
    if not os.path.isfile(src): continue
    dst = os.path.join(STG, f)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst); tot += os.path.getsize(src)
    mm.append({"file": f, "size": os.path.getsize(src),
              "sha256": hashlib.sha256(open(src,"rb").read()).hexdigest()[:16]})
json.dump({"closure": sorted(closure), "files": mm, "unresolved": sorted(unres.keys()),
          "extra_libs": extra, "total_bytes": tot},
          open(os.path.join(STG, "island_manifest.json"), "w"), indent=1)
TGZ = os.path.join(ROOT, "mtk4113_mesh_island.tar.gz")
with tarfile.open(TGZ, "w:gz") as t:
    t.add(STG, arcname="island")
print("tarball %s  %.1f MB, %d files" % (os.path.basename(TGZ), os.path.getsize(TGZ)/1e6, len(mm)))
print("key presence: i1905d=%s gl-mesh=%s prplmesh_cli=%s eco=%s beerocks=%s" % tuple(
    any(f["file"] == k for f in mm) for k in
    ("usr/sbin/i1905d","usr/sbin/gl-mesh","usr/bin/prplmesh_cli","usr/bin/eco") +
    ([f["file"] for f in mm if "opt/prplmesh/bin" in f["file"]][:3] and [True] or [False])))
print("\nDONE-ISLAND (next: ship ONLY this tarball to Beryl -> /opt/mtkmesh island + start i1905d/prplmesh + 195 adopt)")
