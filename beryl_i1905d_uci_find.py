"""Find i1905d UCI in MTK fs (PC-side) + island manifest, and dump it. Then I'll deploy to Beryl.
No Beryl/network in this step - pure PC file read."""
import os, sys, glob, json
ROOT = os.getcwd()
FS = os.path.join(ROOT, "mtk4113_fs")
print("== MTK fs: i1905d config ==")
hits = []
for base in ("etc/config", "etc", "overlay"):
    for f in glob.glob(os.path.join(FS, base, "**", "*i1905d*"), recursive=True):
        if os.path.isfile(f):
            rel = os.path.relpath(f, FS)
            try:
                content = open(f, encoding="utf-8", errors="replace").read()
            except Exception as e:
                content = "(read err %s)" % e
            print("--- %s (%d bytes) ---" % (rel, len(content)))
            print(content[:2000])
            hits.append((rel, content))
print("i1905d config files found:", len(hits))

print("\n== MTK fs: gl-mesh config (for reference) ==")
g = glob.glob(os.path.join(FS, "etc/config/gl-mesh"))
for f in g[:1]:
    print("--- %s ---" % os.path.relpath(f, FS))
    print(open(f, encoding="utf-8", errors="replace").read()[:1500])

print("\n== island manifest: any i1905d / gl-mesh UCI files listed? ==")
mf = glob.glob(os.path.join(ROOT, "mtk_island", "island_manifest.json")) + \
       glob.glob(os.path.join(ROOT, "mtk4113_mesh_island*", "island_manifest.json")) + \
       glob.glob(os.path.join(ROOT, "mtk_island", "island_manifest.json"))
# the manifest was staged inside the tarball's STG dir; also check /opt extraction isn't on PC. Just search workspace.
cands = glob.glob(os.path.join(ROOT, "**", "island_manifest.json"), recursive=True)
print("manifests:", cands)
for m in cands[:1]:
    try:
        d = json.load(open(m))
        files = d.get("files", [])
        uci = [f for f in files if "config/i1905d" in f.get("file","") or f.get("file","").endswith("/i1905d")]
        gl = [f for f in files if "gl-mesh" in f.get("file","")]
        print("i1905d files in island:", uci[:5])
        print("gl-mesh UCI in island:", [f.get("file") for f in gl][:5])
    except Exception as e:
        print("manifest parse err:", e)

print("\n== does MTK fs ship an i1905d init or config generator? ==")
for f in glob.glob(os.path.join(FS, "etc/init.d/i1905d*")) + glob.glob(os.path.join(FS, "**/i1905d*init*"), recursive=True):
    print("init:", os.path.relpath(f, FS))
print("(end)")
