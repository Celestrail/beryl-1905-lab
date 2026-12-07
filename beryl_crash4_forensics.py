"""FORENSICS: what was crash #4? Is gl-mesh startable with the guard?
[1] gl-mesh log tail since last crash marker (the #4 stack) - which line/func crashed
[2] guard evidence: /tmp/ffi_guard.log size, stderr lines '[gl-mesh ffi-guard]' in gl-mesh log
[3] crash backtrace file /var/log/gl-mesh-bt (ECO_CRASH_BACKTRACE_FILE)
[4] manually start gl-mesh; poll ubus; capture startup lines; confirm UP=1
[5] check procd log for repeated gl-mesh start failures (did the guard break startup?)"""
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

c=connect()
print("== [1] crash #4 stack ==")
print(run(c, "grep -a 'bad argument #2' /var/log/gl-mesh | tail -2; echo '--- last crash block ---'; "
             "awk '/bad argument/{show=8} show&&0{ } {if(show>0){print; show--}}' /var/log/gl-mesh | tail -14", 40))
print("== [2] guard evidence ==")
print("ffi_guard.log:", run(c, "wc -l /tmp/ffi_guard.log 2>/dev/null; tail -3 /tmp/ffi_guard.log 2>/dev/null; echo ---", 40))
print("guard stderr lines in gl-mesh log:", run(c, "grep -ac 'ffi-guard' /var/log/gl-mesh 2>/dev/null; grep -a 'ffi-guard' /var/log/gl-mesh | tail -3", 40))
print("== [3] crash backtrace file ==")
print(run(c, "ls -la /var/log/gl-mesh-bt 2>/dev/null; tail -25 /var/log/gl-mesh-bt 2>/dev/null", 40))
c.close()

print("== [4] start gl-mesh + poll ==")
c=connect()
print(run(c, "/etc/init.d/gl-mesh start 2>&1 | head -3; echo started", 90))
c.close()
up=False
for i in range(6):
    time.sleep(8)
    c=connect()
    out=run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)", 40)
    print("   +%ds: %s" % (8*(i+1), out.strip()))
    if "UP=1" in out: up=True; c.close(); break
    c.close()
print("gl-mesh up with guard:", up)
if up:
    c=connect()
    print("startup lines:", run(c, "grep -aiE 'ffi-guard|gl-mesh.*start|prplmesh onboard|eco.*main' /var/log/gl-mesh | tail -6", 40))
    print("status head:", run(c, "ubus call gl-mesh status 2>/dev/null | head -c 200", 40).replace("\n"," ")[:200])
    c.close()
print("== [5] procd failures ==")
c=connect()
print(run(c, "grep -a 'gl-mesh' /var/log/messages 2>/dev/null | tail -8; echo ---; logread -e gl-mesh 2>/dev/null | tail -10", 40))
c.close()
print("DONE-FORENSICS")

