"""Pin the per-stage exit reasons: [1] i1905d UCI ground truth from MTK-era Beryl backup tar (PC),
[2] foreground each wrapper (devinfo/wld/i1905d/glmesh) w/ output, [3] i1905d ubus/nft post-state, [4] health.
Read-only + short foregrounds; Beryl stays calm."""
import os, sys, tarfile, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

# ---- [1] PC-side: i1905d UCI in the MTK-era Beryl backup tar ----
print("== [1] i1905d UCI in MTK-era Beryl backup (ground truth) ==")
TAR = "beryl_backup_20261206_235015.tar.gz"
hits = []
try:
    tf = tarfile.open(TAR)
    for m in tf.getmembers():
        if m.name.endswith("/i1905d") or "/i1905d" in m.name and m.name.count("/") > 2:
            try:
                f = tf.extractfile(m)
                if f:
                    print(m.name, "->", f.read().decode(errors="replace")[:800].replace("\n", " | "))
                    hits.append(m.name)
            except Exception:
                pass
    # also list any config entries mentioning i1905
    for m in tf.getmembers():
        if m.name.startswith("etc/config/"):
            print("cfg:", m.name, end="  ")
    print()
except Exception as e:
    print("tar read fail:", str(e)[:120])
print("i1905d cfg files:", hits or "(NONE in MTK-era Beryl -> i1905d self-configures at runtime)")

def run(c, t=90, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

W = "/opt/mtkmesh"
print("\n== [2] foreground each stage ==")
for name in ("run-devinfo.sh", "run-wld.sh", "run-i1905d.sh", "run-glmesh.sh"):
    print("--- %s (15s cap) ---" % name)
    print(run("timeout 15 %s/%s 2>&1 | head -20; echo RC=$?" % (W, name), t=45)[:800] or "(silent)")

print("\n== [3] i1905d post-state: ubus obj + nft tables ==")
print("ubus i1905d:", run("ubus list 2>/dev/null | grep -a i1905d || echo none", t=40)[:150])
print("nft i1905:", run("nft list tables 2>/dev/null | grep -ai i1905 || echo none", t=40)[:150])

print("\n== [4] /var/log/gl-mesh + messages (eco console sink) ==")
print(run("tail -10 /var/log/gl-mesh 2>/dev/null; echo ---; ls /var/log/ | tr '\\n' ' ' | head -c 300", t=40)[:500])

print("\n== [5] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-FOREGROUND (each stage's RC/output = the exact missing input to supply)")
