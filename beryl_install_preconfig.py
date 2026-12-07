"""Install the reversible gl.mesh.preconfig overlay module (admission gate) + verify.
Keep the ffi nil-guard (core.lua) intact. gl-mesh restarts into the preconfig module.
[1] push preconfig.lua to overlay upper; syntax pre-check via loadfile
[2] confirm the require now resolves (eco -e) and preconfig.log marker
[3] gl-mesh restart; poll up+crash (must stay 0); onbd_scan_status
[4] crash-guard: re-block 195 / stop gl-mesh if crash moves
Reversible: rm the overlay preconfig.lua + restart = stock."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
OVL = "/overlay/upper/usr/local/lib/lua/5.4/gl/mesh/preconfig.lua"
SRC = os.path.join(os.getcwd(), "_glmesh_preconfig_overlay.lua")

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        try: d=ch.recv(1<<20)
        except Exception: break
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

guard = open(SRC, "rb").read()

print("== [1] push + syntax-check ==")
c=connect()
ch=c.get_transport().open_session(); ch.settimeout(60)
ch.exec_command("cat > %s" % OVL); ch.sendall(guard); ch.shutdown_write(); ch.close()
sy = run(c, "lua5.4 -e \"local f,e=loadfile('%s'); print(f and 'SYNTAX_OK' or ('SYNTAX_ERR '..tostring(e)))\"" % OVL, 40)
print("pushed %d bytes -> %s" % (len(guard), OVL)); print("syntax:", sy.strip())

# merged view + require test (should now resolve instead of the earlier 'not found')
print("merged head:", run(c, "head -2 /usr/local/lib/lua/5.4/gl/mesh/preconfig.lua 2>/dev/null", 40).strip()[:90])
req = run(c, "rm -f /tmp/preconfig.log; timeout 25 /usr/bin/eco -e \"local ok,m=pcall(require,'gl.mesh.preconfig'); print('require ok=',ok, type(m and m.preconfig_enabled and 'tbl' or m))\" 2>&1 | head -3", 40)
print("require gl.mesh.preconfig under eco:", req.strip()[:200])

print("\n== [2] gl-mesh restart into it ==")
ba0 = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
run(c, "/etc/init.d/gl-mesh restart 2>&1 | head -2", 120)
up=False
for i in range(8):
    time.sleep(6)
    o = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)", 40)
    print("   +%2ds: %s" % (6*(i+1), o.strip()))
    if "UP=1" in o: up=True; break
    ba = int(o.split("CRASH=")[1].split()[0]) if "CRASH=" in o else ba0
    if ba > ba0:
        print("   !! crash moved -> stopping gl-mesh + keep 195 blocked"); run(c, "/etc/init.d/gl-mesh stop 2>/dev/null; echo stopped", 60); break
print("gl-mesh up:", up, "| crash:", run(c,"grep -ac 'bad argument #2' /var/log/gl-mesh",40).strip())

print("\n== [3] preconfig marker + scan status ==")
print("preconfig.log:", run(c, "cat /tmp/preconfig.log 2>/dev/null", 40).strip() or "(no marker yet - module may load via gl-mesh only, not standalone eco)")
print("onbd_scan_status:", run(c, "ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200", 40).strip()[:160])
print("gl-mesh preconfig log lines:", run(c, "grep -aiE 'preconfig|PRECONFIG' /var/log/gl-mesh 2>/dev/null | tail -4", 40).strip() or "(none yet)")
c.close()

print("\n== [4] REVERSIBILITY note ==")
print("rollback: rm %s ; /etc/init.d/gl-mesh restart" % OVL)
print("DONE-INSTALL-PRECONFIG")

