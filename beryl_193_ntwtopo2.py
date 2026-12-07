"""App-setup intercept (headless): read 193's network-topology model + find the root-setter
CGI the app's 'SET UP NETWORK' flow drives.
 - GET dashboard_ntwtopo_status_web_app.cgi  (the app's 'network template' view: ntwtopo_cfg[].isRoot)
 - grep main.js for ntwtopo / root / rgw WRITERS (a ?add/?set root CGI the app uses but the web lacks)
 - grep for any 'root'/'rgw'/'onboard' writer cgi names in the endpoint map"""
import os, sys, re, time, json
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

n = Beacon2("192.168.8.193","admin",P)
if not n.login():
    print("193 .193 login failed - trying .18.1"); n = Beacon2("192.168.18.1","admin",P)
    if not n.login():
        print("193 UI unreachable"); sys.exit(0)

# 1) the app's network-template/topology view
try:
    ntw = n.get("dashboard_ntwtopo_status_web_app.cgi")
    print("==== dashboard_ntwtopo_status (app 'network template') ====")
    print(json.dumps(ntw, indent=1)[:2500])
except Exception as ex:
    print("ntwtopo ERR", str(ex)[:80])

# 2) find every WRITER cgi ( ?add / ?set / ?do_ / ?config ) + root/rgw/ntwtopo names
js = None
for _ in range(5):
    try:
        r = n.s.get(n.base + "/web_whw/main.d55f48477b4a6570.js", timeout=30)
        if r.status_code==200: js=r.text; break
    except Exception:
        time.sleep(3)
if js:
    # all .cgi writer endpoints (verb in the ? query)
    writers = sorted(set(re.findall(r'([a-z_0-9]+_web_app\.cgi\?[a-z_0-9=]+)', js)))
    print("\n==== ALL writer CGIs (?verb) in 193 web ====")
    for w in writers:
        flag = ""
        if re.search(r"root|rgw|ntwtopo|onboard|mode|beacon|mesh|bridge|add|select|set_", w, re.I):
            flag = "  <== candidate root/setter"
        print("   ", w, flag)
    # specifically root/rgw/ntwtopo related
    print("\n==== root/rgw/ntwtopo/setter refs ====")
    for kw in ["root_web_app","rgw_web_app","ntwtopo_web_app","network_tpl","set_root","root_serial","rgw_serial","onboard_web_app","whw_root"]:
        for m in re.finditer(re.escape(kw), js):
            i=m.start()
            print("  [%s] ...%s..." % (kw, js[max(0,i-120):i+120].replace("\n"," ")[:240]))
            break
print("DONE")

