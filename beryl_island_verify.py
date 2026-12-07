"""Verify the built island tarball + which mesh daemons are in it (PC-only)."""
import os, tarfile, re
ROOT = os.getcwd()
TGZ = os.path.join(ROOT, "mtk4113_mesh_island.tar.gz")
print("tarball:", os.path.exists(TGZ), os.path.getsize(TGZ)/1e6, "MB")
tf = tarfile.open(TGZ)
names = [n.replace("island/", "", 1) for n in tf.getnames() if n.startswith("island/")]
names = [n for n in names if not n.endswith("/")]
print("files:", len(names))

def has(prefix):
    return sorted(n for n in names if n.startswith(prefix))[:12]

print("\n== key daemons/binaries in island ==")
for k in ["usr/sbin/i1905d", "usr/sbin/gl-mesh", "opt/prplmesh/bin", "usr/bin/prplmesh_cli",
          "usr/bin/eco", "usr/bin/amx", "etc/init.d/gl-mesh", "etc/init.d/prplmesh",
          "etc/amx", "opt/prplmesh/config", "etc/config/gl-mesh", "etc/config/prplmesh",
          "usr/local/lib/lua/5.4/gl/mesh", "usr/local/lib/lua/5.4/eco"]:
    hit = has(k)
    print("  %-34s -> %d files: %s" % (k, len(hit), hit[:4]))

# what are the actual executable daemons (ELF) we need to launch?
print("\n== prplmesh controller/agent/fronthaul binaries ==")
print([n for n in names if re.search(r"(beerocks_controller|beerocks_agent|beerocks_fronthaul|prplmesh_cli)$", n)])
print("\n== i1905d related ==")
print([n for n in names if "i1905" in n][:10])
print("\n== init scripts present ==")
print(has("etc/init.d/"))
print("\nVERIFY-OK")
