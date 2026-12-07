"""Ship AMX backend modules (amxb/usp) from PC MTK fs -> Beryl /usr/bin/mods; clean single-instance chain relaunch.
[0] PC: real module bytes + sizes/shas; etc/amx/modules/usp descriptors
[1] Beryl: ship .so files raw (sha-verified); ship module descriptors if missing; confirm scan dirs populated
[2] clean relaunch: kill all boot_glmesh + boot_i1905d; start i1905d (30s); start gl-mesh single (45s)
[3] verify: 'no AMX backend loaded' lines STOP; wait-i1905d cleared; initialized:true; onbd_code; get_topology
[4] i1905d RX (195 frames?) + crash guard (keep 195 blocked during stabilization) + health"""
import os, sys, time, re, hashlib
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def ship(path, blob, label):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=60)
    std.write(blob); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    got = c.exec_command("sha256sum %s | cut -d' ' -f1" % path, timeout=30)[1].read().decode().strip()
    want = hashlib.sha256(blob).hexdigest()
    print("%s rc=%s sha=%s %s" % (label, rc, got[:16], "MATCH" if got == want else "MISMATCH want=" + want[:16]))
    c.close()
    return rc == 0 and got == want

print("== [0] PC module inventory ==")
mods = {}
for p in ("mtk4113_fs/usr/bin/mods/amxb/05-mod-amxb-ubus.so", "mtk4113_fs/usr/bin/mods/usp/mod-amxb-usp.so"):
    d = open(os.path.join(ROOT, p), "rb").read()
    mods[p] = d
    print("%s bytes=%d sha=%s" % (p, len(d), hashlib.sha256(d).hexdigest()[:16]))
desc = []
dp = os.path.join(ROOT, "mtk4113_fs", "etc", "amx", "modules")
if os.path.isdir(dp):
    for rootd, _, files in os.walk(dp):
        for f in files:
            fp = os.path.join(rootd, f)
            rel = fp[len(dp):].replace("\\", "/").lstrip("/")
            desc.append((fp, rel))
            print("desc:", rel, os.path.getsize(fp))
else:
    print("(no etc/amx/modules on PC extraction)")

print("\n== [1] ship modules -> Beryl /usr/bin/mods ==")
ok = True
ok = ship("/usr/bin/mods/amxb/05-mod-amxb-ubus.so", mods["mtk4113_fs/usr/bin/mods/amxb/05-mod-amxb-ubus.so"], "amxb mod") and ok
ok = ship("/usr/bin/mods/usp/mod-amxb-usp.so", mods["mtk4113_fs/usr/bin/mods/usp/mod-amxb-usp.so"], "usp mod") and ok
for fp, rel in desc:
    d = open(fp, "rb").read()
    ok = ship("/etc/amx/modules/" + rel, d, "desc " + rel) and ok
print("all-shipped:", ok)
print(run("chmod 755 /usr/bin/mods/amxb/*.so /usr/bin/mods/usp/*.so; ls -la /usr/bin/mods/amxb /usr/bin/mods/usp; "
          "echo --l--; LD_LIBRARY_PATH=/usr/lib ldd /usr/bin/mods/amxb/05-mod-amxb-ubus.so 2>&1 | head -8", t=40)[:900])

print("\n== [2] clean single-instance relaunch ==")
print(run("pkill -f 'boot_glmesh' 2>/dev/null; pkill -f 'boot_i1905d' 2>/dev/null; pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; "
          "sleep 3; ps | grep -aE 'boot_gl|boot_i1905d' | grep -av grep | head -3 || echo all-dead", t=60)[:300])
print(run("setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 30; "
          "echo --i19--; ps | grep -a 'boot_i1905d' | grep -av grep | head -2 || echo I19-DEAD; "
          "tail -5 /var/log/i1905d.log 2>/dev/null", t=150)[:800])
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
          "echo --gl--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo GL-DEAD; "
          "echo --meshlog--; tail -30 /var/log/gl-mesh", t=180)[:3000])

print("\n== [3] initialization checks ==")
st = run("ubus call gl-mesh status 2>&1 | head -70", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("status head:", (st or "(empty)")[:700])
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:900])
print("amx-backend-error lines in last 200:", run("grep -ac 'no AMX backend loaded' /var/log/gl-mesh; tail -200 /var/log/gl-mesh | grep -c 'no AMX backend loaded' || true", t=40)[:120])
print("onbd methods now:", run("ubus call gl-mesh trigger_onbd_scan 2>&1 | head -2; ubus call gl-mesh onbd_scan_status 2>&1 | head -3; "
      "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -2", t=90)[:500])

print("\n== [4] i1905d RX + crash guard + health ==")
print("i1905d RX lines (any 195? e0:1f:2b):", run("grep -a 'RX src' /var/log/i1905d.log 2>/dev/null | tail -8; grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null || echo 0", t=40)[:700])
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg:", now, "(1 = prior re-block already in place; expect no new growth)")
print("nft gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo NOT-BLOCKED", t=30)[:80])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nTRIM-LEDGER += /usr/bin/mods/amxb/05-mod-amxb-ubus.so (45K) | /usr/bin/mods/usp/mod-amxb-usp.so (103K) | /etc/amx/modules descriptors (as shipped)")
print("\nDONE-AMXSHIP (initialized:true + AMX errors stopped + onbd methods live = next turn: unblock 195 w/ crash guard + trigger_onbd_scan + PBC + watch add-nodes)")

