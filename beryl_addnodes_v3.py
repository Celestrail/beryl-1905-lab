"""Post-add_nodes check: did it fire? What did i1905d/gl-mesh log? Re-fire if needed + watch."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
M195 = "MAC_24"

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch = c.get_transport().open_session()
    ch.settimeout(t)
    ch.exec_command(cmd)
    out = b""
    while True:
        try:
            d = ch.recv(1 << 20)
        except Exception:
            break
        if d: out += d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

# [1] check state now
print("== [1] state (was add_nodes processed?) ==")
for k in range(6):
    try:
        c = connect()
        break
    except Exception as e:
        print("ssh retry %d: %s" % (k+1, str(e)[:60])); time.sleep(5)
        c = None
if not c:
    print("Beryl unreachable"); sys.exit(0)
out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) "
             "CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
             "NADD=$(ubus call gl-mesh status 2>/dev/null | grep -ao '\"node_add_status\": \"[a-z_]*\"') "
             "RX=$(grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log) "
             "TX=$(grep -ac 'dst: e0:1f:2b' /var/log/i1905d.log)", 60)
print(out.strip())
ba0 = int(out.split("CRASH=")[1].split()[0])
up = "UP=1" in out

# check i1905d for WSC/0x0009 since last check
wsc = run(c, "grep -ac '0x0009\\|0x000c' /var/log/i1905d.log; grep -a '0x0009\\|0x000c' /var/log/i1905d.log | tail -3", 60)
print("WSC frames:", wsc.strip()[:300] or "none")

# check gl-mesh adopt lines
gl = run(c, "grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add|on_pairing' /var/log/gl-mesh | tail -5", 60)
print("gl-mesh adopt lines:", gl.strip()[:300] or "(none)")

# topology
topo = run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 400", 40)
print("topology:", topo.strip()[:300] or "(empty)")

# 195 lease
lease = run(c, "grep -aiE 'e0:1f:2b|192.168.8.227' /tmp/.leases/dnsmasq.leases 2>/dev/null | tail -2", 40)
print("195 lease:", lease.strip() or "(none in leases)")
c.close()

# [2] if node_add_status is idle and no adopt lines: fire add_nodes again with proper timeout
if up and "idle" in out:
    print("\n== [2] fire add_nodes (with 90s timeout) ==")
    c = connect()
    r = run(c, "ubus call gl-mesh add_nodes '{\"maclist\":[\"%s\"]}' 2>&1 | head -8" % M195, t=90)
    print("add_nodes result: " + (r.strip()[:300] or "(accepted / empty result)"))
    time.sleep(8)
    # check if it started processing
    print("gl-mesh adopt after:", run(c, "grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add' /var/log/gl-mesh | tail -4", 60).strip()[:300])
    c.close()

# [3] 90s watch: WSC + association + topology
print("\n== [3] 90s WSC/assoc/topology watch ==")
c = connect()
IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
adopted = False
for i in range(9):
    time.sleep(10)
    try:
        c = connect()
    except Exception:
        print("  +%2ds: ssh blip" % (10*(i+1))); continue
    rx = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE '(RX|TX) src: [0-9a-f:]+ .*type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c" % IL, 40)
    gl = run(c, "awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add|on_pairing|node_add' | tail -4" % GL, 40)
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    iw = run(c, "iw station 2>/dev/null | grep -B4 'e0:1f:2b' | head -6", 40).strip()
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    up = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
    line = "  +%2ds: crash=%d up=%s topo195=%s" % (10*(i+1), ba, up, topo)
    print(line)
    if rx.strip(): print("    i1905: " + rx.strip().replace("\n"," | ")[:240])
    if gl.strip(): print("    gl: " + gl.strip().replace("\n"," | ")[:200])
    if iw: print("    assoc: " + iw.replace("\n"," | ")[:200])
    if ba > ba0:
        print("  !! CRASH -> RE-BLOCK")
        run(c, "nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo done", 40)
        c.close(); print("re-blocked"); sys.exit(0)
    IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or IL)
    GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or GL)
    if topo:
        adopted = True
        print("  >>> 195 IN GL TOPOLOGY")
        print(run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 500", 40).strip()[:400])
        break
    c.close()

print("\n== verdict ==")
if adopted:
    print(">>> ADOPTED. Verify 5-min hold next.")
else:
    print(">>> Still no topology. Guard held (crash=%d)." % ba0)
    print(">>> Next: either PBC on 195, or retry flash workstream, or check if i1905 0x0009 was TX by Beryl")
print("DONE")


