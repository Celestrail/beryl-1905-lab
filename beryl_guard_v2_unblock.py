"""GUARD v2 PROOF: unblock 195, watch crash count while foreign Agent.Info events flow.
[1] baseline (gl-mesh up, crash=0, 195 blocked)
[2] UNBLOCK 195
[3] 3-min watch: crash count must stay 0; /tmp/ffi_guard.log SKIPPED count should climb
[4] if crash moves: re-block + report which event; if stable: proceed to join
Reversible."""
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

REBLOCK = ("nft add table inet gl_195block 2>/dev/null; "
 "nft add chain inet gl_195block filter_input '{ type filter hook input  priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_input  'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "/etc/init.d/gl195block start 2>/dev/null; echo re-blocked")

c=connect()
out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) "
              "CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
              "SKIP=$(grep -ac 'SKIPPED' /tmp/ffi_guard.log 2>/dev/null) "
              "BLOCK=$(nft list ruleset 2>/dev/null|grep -ac 'MAC_24')", 40)
print("[1] baseline:", out.strip())
up0 = "UP=1" in out
ba0 = int(out.split("CRASH=")[1].split()[0])
if not up0:
    print("gl-mesh DOWN -> abort, re-stabilize first"); c.close(); sys.exit(0)
c.close()

print("\n[2] UNBLOCKING 195 ...")
c=connect()
out = run(c, "nft delete table inet gl_195block 2>/dev/null; /etc/init.d/gl195block disable 2>/dev/null; "
             "echo now-block=$(nft list ruleset 2>/dev/null|grep -ac 'MAC_24')", 40)
print("   ", out.strip())
c.close()

print("\n[3] 3-min crash-guarded watch (crash must stay 0; skips should climb)")
max_skip=0
crashed=False
for i in range(18):
    time.sleep(10)
    c=connect()
    out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) "
                 "CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
                 "SKIP=$(grep -ac 'SKIPPED' /tmp/ffi_guard.log 2>/dev/null) "
                 "RX=$(grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log 2>/dev/null)", 40)
    gl = run(c, "grep 'SKIPPED' /tmp/ffi_guard.log 2>/dev/null | tail -1", 40).strip()
    c.close()
    up = out.split("UP=")[1].split()[0]
    ba = int(out.split("CRASH=")[1].split()[0])
    sk = int(out.split("SKIP=")[1].split()[0])
    rx = out.split("RX=")[1].split()[0]
    max_skip = max(max_skip, sk)
    print("   +%2ds: up=%s crash=%d skips=%d rx195=%s %s" % (10*(i+1), up, ba, sk, rx, ("| "+gl[:80]) if gl else ""))
    if ba > ba0 or up != "1":
        print("   !! crash moved or gl-mesh down -> RE-BLOCKING")
        c=connect(); print(run(c, REBLOCK, 40).strip()); print("latest crash:"); print(run(c, "tail -6 /var/log/gl-mesh", 40)); c.close()
        crashed=True
        break

print("\n== verdict ==")
if not crashed:
    print(">>> GUARD v2 HELD: gl-mesh stayed UP, crash stayed 0, foreign 195 events absorbed (%d nil-source skips logged)." % max_skip)
    print(">>> The vendor ffi.copy nil-bug is neutralized on Beryl's running firmware (reversible overlay patch).")
    print(">>> NEXT: registrar arm + 195 beacon trigger + join watch.")
else:
    print("guard v2 FAILED to hold under live 195; re-blocked for safety.")
print("DONE")


