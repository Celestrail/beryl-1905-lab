"""Now that 193 is on Beryl's br-lan: does it emit 1905 search Beryl can answer?
 - Beryl i1905d: ac:8f:a9 frames now? 0x0007 search / 0x0008 resp?
 - 193 UI: current workMode + is it still self-ROOT?
 - find 193's 'add beacon' CGI field names (from main.js) so I can point 193 at Beryl by MAC
   if it won't auto-search."""
import os, sys, re, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

b = BerylSSH()
rc,out,_ = b.run("grep -ac -iE 'ac:8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("Beryl i1905d 193 frames now:", out.strip())
rc,out,_ = b.run("grep -a -iE 'ac:8f:a9' /var/log/i1905d.log | tail -6", timeout=15)
print("last 193 lines:", out.strip() or "(none)")
rc,out,_ = b.run("grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -aice 'ac:8f:a9' 2>/dev/null || echo 0", timeout=15)
print("193 autoconfig lines:", out.strip())
rc,out,_ = b.run("ip neigh | grep -i '8f:a9' || echo NO-NEIGH", timeout=15)
print("193 neigh on Beryl:", out.strip())
b.close()

# 193 UI state + workMode enum
n = Beacon2("192.168.8.193","admin",P)
try:
    if n.login():
        wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        ms = n.get("mesh_status_web_app.cgi")
        print("\n193 @.193 workMode:", wm, "| root:", json.dumps(ms.get("root_info"))[:120])
    else:
        print("\n193 .193 login failed")
except Exception as ex:
    print("\n193 UI ERR", str(ex)[:60])

# extract add-beacon field names from main.js
js = None
for _ in range(4):
    m = Beacon2("192.168.8.193","admin",P)
    try:
        r = m.s.get(m.base + "/web_whw/main.d55f48477b4a6570.js", timeout=30)
        if r.status_code==200: js=r.text; break
    except Exception:
        import time; time.sleep(4)
if js:
    print("\n==== 193 add-beacon CGI field names ====")
    for m2 in re.finditer(r"mesh_web_app\.cgi\?add|set_mesh_info|beacon.*?add|addBeacon|serialNumber|beaconSerial", js, re.I):
        i=m2.start(); print("  ...%s..." % js[max(0,i-150):i+150].replace("\n"," ")[:300])
    # field names around 'beacon'
    for f in re.findall(r"['\"]([a-zA-Z_]*[Bb]eacon[a-zA-Z_]*)['\"]", js):
        print("  beacon-field:", f)
    for f in re.findall(r"['\"](serialNumber|beaconSerial|beacon_serial|macAddress|beaconMac)['\"]", js):
        print("  add-field:", f)
print("DONE")

