"""Graft MTK-donated GL mesh layer onto Beryl open line (island install, LD-isolated).
[1] apk: is gl-sdk4-ui-mesh (web UI) in the open repo? add it if present (small)
[2] ship island tarball (19.3MB one-shot) -> extract /opt/mtkmesh/island
     carve: remove island/opt/prplmesh/bin (open apk's stay canonical) + island/etc/config (keep Beryl UCI)
[3] wrappers: /usr/local/bin/eco, amxrt-i, i1905d-i, gl-mesh-i (env: LD_LIBRARY_PATH + LUA paths -> island)
[4] start i1905d + gl-mesh from island; verify: procs, i1905d log, ubus gl-mesh status, Beryl health
[5] report state; 195 OOB reset + adopt test = NEXT step"""
import os, sys, time, socket, subprocess, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
TGB = "mtk4113_mesh_island.tar.gz"
FULL = os.path.getsize(os.path.join(ROOT, TGB))
print("island tarball: %.1f MB" % (FULL / 1e6))

def q(c, t=120, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(8)

print("\n== [1] web UI pkg in open repo? ==")
r = q("apk search 'gl-sdk4-ui-mesh' 'gl-mesh' 2>/dev/null | head -8")
print("apk search:", r or "(none)")
if r and not r.startswith("CONNFAIL"):
    print(q("apk add --allow-untrusted $(apk search -o 2>/dev/null 'gl-sdk4-ui-mesh' 2>/dev/null | head -1) 2>&1 | tail -3", t=180)[:300])
    r2 = q("apk search 'mesh' 2>/dev/null | head -12")
    print("mesh-ish pkgs:", r2 or "(none)")

print("\n== [2] ship island + extract ==")
try:
    s = socket.create_connection(("127.0.0.1", 8000), 2); s.close()
except Exception:
    subprocess.Popen([sys.executable, "-m", "http.server", "8000"], cwd=ROOT,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)
P = subprocess.check_output(["powershell", "-NoProfile", "-Command",
    "Get-NetIPAddress -InterfaceAlias 'Ethernet 4' -AddressFamily IPv4 | "
    "Where-Object {$_.IPAddress -like '192.168.8.*'} | Select-Object -First 1 -ExpandProperty IPAddress"],
    text=True, timeout=15).strip()
print("PC:", P)
print(q("rm -rf /opt/mtkmesh; curl -s -o /tmp/island.tgz http://%s:8000/%s; wc -c < /tmp/island.tgz" % (P, TGB), t=300)[:120])
ext = q("mkdir -p /opt/mtkmesh /etc/amx && tar xzf /tmp/island.tgz -C /opt/mtkmesh && "
        "rm -f /tmp/island.tgz; "
        "rm -rf /opt/mtkmesh/island/opt/prplmesh/bin /opt/mtkmesh/island/etc/config; "
        "cp -rn /opt/mtkmesh/island/etc/amx/. /etc/amx/ 2>/dev/null; echo amx-copied; "
        "ls /opt/mtkmesh/island/; du -sh /opt/mtkmesh", t=180)
print("extract:", ext[:300])

print("\n== [3] wrappers (LD-isolated, open apk's beerocks stay canonical) ==")
WRAP = r'''
set -e
ISL=/opt/mtkmesh/island
mkdir -p /usr/local/bin
ln -sf $ISL/usr/bin/eco /usr/local/bin/eco 2>/dev/null || true
ln -sf $ISL/usr/bin/amxrt /usr/local/bin/amxrt-i 2>/dev/null || true
cat > /usr/local/bin/i1905d-i <<'EOF'
#!/bin/sh
ISL=/opt/mtkmesh/island
export LD_LIBRARY_PATH=$ISL/usr/lib:$ISL/usr/local/lib
exec $ISL/usr/bin/eco -e "package.path='$ISL/usr/local/lib/lua/5.4/?.lua;$ISL/usr/local/lib/lua/5.4/?/init.lua;'..package.path; package.cpath='$ISL/usr/local/lib/lua/5.4/?.so;$ISL/usr/local/lib/lua/5.4/?/init.so;'..package.cpath" $ISL/usr/sbin/i1905d "$@"
EOF
cat > /usr/local/bin/gl-mesh-i <<'EOF'
#!/bin/sh
ISL=/opt/mtkmesh/island
export LD_LIBRARY_PATH=$ISL/usr/lib:$ISL/usr/local/lib
exec $ISL/usr/bin/eco -e "package.path='$ISL/usr/local/lib/lua/5.4/?.lua;$ISL/usr/local/lib/lua/5.4/?/init.lua;'..package.path; package.cpath='$ISL/usr/local/lib/lua/5.4/?.so;$ISL/usr/local/lib/lua/5.4/?/init.so;'..package.cpath" $ISL/usr/sbin/gl-mesh "$@"
EOF
chmod +x /usr/local/bin/i1905d-i /usr/local/bin/gl-mesh-i
# i1905d shebang may point at /usr/bin/eco - fix via the wrapper above (run i1905d-i, not the raw script)
echo WRAPPERS-OK
'''
b = BerylSSH(); b.connect()
stdin, stdout, stderr = b.client.exec_command("cat > /tmp/_mkwrappers.sh", timeout=60)
stdin.sendall(WRAP.encode()); stdin.flush(); stdin.channel.shutdown_write(); stdout.read()
rc, o, e = b.run("sh /tmp/_mkwrappers.sh 2>&1", t=60); b.close()
print(o[:200] or e[:200])

print("\n== [4] start island i1905d + gl-mesh ==")
print(q("( /usr/local/bin/i1905d-i >/var/log/island-i1905d.log 2>&1 & ) ; sleep 8; "
        "echo i1905d procs:; ps | grep -a i1905d | grep -av grep | head -3", t=90)[:300])
time.sleep(3)
print(q("( /usr/local/bin/gl-mesh-i >/var/log/island-glmesh.log 2>&1 & ) ; sleep 12; "
        "echo gl-mesh procs:; ps | grep -a 'gl-mesh' | grep -av grep | head -3", t=90)[:300])
print("i1905d log:", q("tail -6 /var/log/island-i1905d.log 2>/dev/null")[:300] or "(empty)")
print("gl-mesh log:", q("tail -6 /var/log/island-glmesh.log 2>/dev/null")[:300] or "(empty)")
print("ubus gl-mesh status:", q("ubus call gl-mesh status 2>&1 | head -8")[:300])
print("\n== [5] Beryl health ==")
print(q("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; df -h /tmp | tail -1")[:280])
print("\nDONE-ISLAND-GRAFT (next: 195 OOB reset -> i1905 search -> adopt verify in ubus gl-mesh + web)")
