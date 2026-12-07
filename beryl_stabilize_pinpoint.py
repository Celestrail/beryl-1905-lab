"""DECISIVE: (A) stabilize Beryl's gl-mesh back online with 195 blocked;
(B) pinpoint the EXACT module load target + eco preload hook so the next step is a real patch,
not another guess. Single script, no recon sprawl."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        d=ch.recv(1<<20)
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

print("========== (A) STABILIZE ==========")
c=connect()
print("[A1] 195 block state:", run(c, "echo BLOCK=$(nft list ruleset 2>/dev/null|grep -ac 'e0:1f:2b'); /etc/init.d/gl195block start 2>/dev/null; echo restarted-block", 40).strip())
# ensure my shadow is NOT leaving gl-mesh broken: confirm the overlay core.lua state
print("[A2] overlay gl-mesh dir now:", run(c, "ls -la /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null; echo '--- merged core.lua head ---'; head -1 /usr/local/lib/lua/5.4/gl/mesh/core.lua 2>/dev/null", 40))
# stop, clear procd crash-loop latch, restart
print("[A3] stop + restart gl-mesh:", run(c, "/etc/init.d/gl-mesh stop 2>&1|head -2; sleep 3; /etc/init.d/gl-mesh start 2>&1|head -2; echo done", 120).strip())
c.close()

print("\n[A4] poll UP:")
stable=False
for i in range(5):
    time.sleep(8)
    c=connect()
    out=run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) PROCDLOOP=$(logread -e gl-mesh 2>/dev/null|grep -ac 'crash loop')", 40)
    c.close()
    print("   +%ds: %s" % (8*(i+1), out.strip()))
    if "UP=1" in out:
        stable=True; break
if stable:
    print(">>> gl-mesh BACK ONLINE. (crash count includes history; only NEW 'bad argument #2' lines matter)")
else:
    print(">>> gl-mesh still DOWN even with 195 blocked -> reason:")
    c=connect()
    print(run(c, "logread -e gl-mesh 2>/dev/null | tail -15; echo '--- old-ip-guard ---'; /usr/sbin/gl-mesh-old-ip-guard status 2>&1 | head -5; echo '--- gl-mesh log tail ---'; tail -15 /var/log/gl-mesh 2>/dev/null", 60))
    c.close()

print("\n========== (B) PINPOINT HOOK TARGET ==========")
c=connect()
# B1: where do the runtime files/common + files/mesh_shared modules physically live?
# eco/AMX likely extracts a bundle at runtime. Search archives + runtime dirs.
print("[B1] archives/bundles that contain mesh_core or broker:")
print(run(c, "find /usr /opt /etc /www -xdev -path /proc -prune -o \\( -name '*.pkg' -o -name '*.tar*' -o -name '*.zip' -o -name '*.eco' -o -name '*.amx' \\) -print 2>/dev/null | grep -iE 'mesh|gl-sdk5|gl-mesh|eco' | head -20", 60))
# B2: is there a runtime-extracted dir under /tmp or /var that appears while gl-mesh runs?
print("[B2] runtime dirs (check for extracted files/ tree):")
print(run(c, "ls -la /tmp/gl-mesh* /tmp/*mesh* /var/run/*mesh* 2>/dev/null | head -20; echo '--- find files/mesh_shared under tmp/var/opt/usr ---'; find /tmp /var /opt /usr/local -xdev -path '*files/mesh_shared/broker.lua' -o -path '*files/common/mesh_core.lua' 2>/dev/null | head", 60))
# B3: eco/amxrt preload hooks - the CLEAN injection point that runs BEFORE every module
print("[B3] eco/amxrt preload + env hook mechanism:")
print("  eco strings (init/preload/LUA_INIT/require hook):")
print(run(c, "strings /usr/bin/eco 2>/dev/null | grep -iE 'LUA_INIT|preload|_PRELOAD|require|init\\.lua|dofile|auto|boot|hook|LUA_PATH' | sort -u | head -30", 40))
print("  amxrt strings:")
print(run(c, "strings /usr/bin/amxrt 2>/dev/null | grep -iE 'LUA_INIT|preload|_PRELOAD|init\\.lua|boot|LUA_PATH|LUA_CPATH' | sort -u | head -20", 40))
# B4: does eco respect a LUA_INIT / env preload? (test: set LUA_INIT to print a marker, run a trivial script)
print("[B4] prove the top-level hook: does eco run a user Lua preamble via LUA_INIT?")
print(run(c, "LUA_INIT='io.stderr:write(\"[HOOKMARKER] top-level ran\\n\");' /usr/bin/eco -e 'print(\"eco-e-ok\")' 2>&1 | head -5", 40))
# B5: what's the eco CLI exactly (how to run an inline -e with our guard BEFORE core loads)?
print("[B5] eco usage:", run(c, "/usr/bin/eco 2>&1 | head -20", 40))
c.close()
print("DONE")

