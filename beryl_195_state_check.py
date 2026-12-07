"""195 STATE CHECK (user manually configured it): OOB web state + Beryl i1905/GL view.
[1] 195 @18.1: login chk (serial/onboard/gwstatus), getWorkMode, root_info, beacons, zerotouch status
[2] 195 WiFi: SSIDs it beams (from Beryl iw scan or 195 own web wireless)
[3] Beryl: i1905d frames from e0:1f:2b since unblock (tail), gl-mesh status onbd_code,
    get_topology, 195 lease presence on br-lan"""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
import paramiko

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")

print("== [1] 195 OOB web state ==")
try:
    w = Beacon2("192.168.18.1", "admin", PW)
    if w.login():
        chk = w.get("login_app.cgi?chk")
        print("chk:", json.dumps(chk)[:300])
        wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
        print("workMode:", wm)
        ms = w.get("mesh_status_web_app.cgi")
        print("root_info:", json.dumps(ms.get("root_info"))[:300])
        print("beacon_detail:", json.dumps(ms.get("beacon_detail"))[:300])
        try:
            zt = w.get("whw_zerotouchonb_status_app.cgi")
            print("zerotouch:", json.dumps(zt)[:300])
        except Exception as e:
            print("zerotouch:", str(e)[:80])
    else:
        print("18.1 login FAILED (user may have changed admin pw / moved it off OOB)")
except Exception as e:
    print("18.1 web unreachable:", str(e)[:100])

print("\n== [2] Beryl i1905 + GL view of 195 ==")
HOST, USER, GLPW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=GLPW, port=PORT, timeout=25, allow_agent=False, look_for_keys=False)
def run(cmd, t=60):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        d=ch.recv(1<<20)
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")
print("i1905d RX from 195 (last 300s):")
print(run("awk 'NR>0' /var/log/i1905d.log | grep -a 'RX src: e0:1f:2b' | tail -6" ))
print("i1905d TX to 195:")
print(run("grep -a 'TX dst: e0:1f:2b' /var/log/i1905d.log | tail -4"))
print("gl-mesh up:", run("ubus list 2>/dev/null | grep -c gl-mesh"))
st = run("ubus call gl-mesh status 2>/dev/null | head -c 400")
print("gl-mesh status head:", st.replace("\n"," ")[:300])
print("onbd_code:", run("ubus call gl-mesh status 2>/dev/null | grep -aA3 onbd_code | head -5"))
topo = run("ubus call gl-mesh get_topology 2>/dev/null | head -c 500")
print("GL topology:", topo.replace("\n"," ")[:400] or "(empty)")
print("195 lease/arp on Beryl:", run("brctl show macs 2>/dev/null | grep -i 'e0:1f:2b'; grep -i 'e0:1f:2b' /tmp/.leases/dnsmasq.leases 2>/dev/null | tail -2; echo end"))
print("crash count:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("guard log:", run("cat /tmp/ffi_guard.log 2>/dev/null | tail -4; wc -l /tmp/ffi_guard.log 2>/dev/null"))
c.close()
print("DONE")


