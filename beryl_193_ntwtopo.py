"""Find the app's 'SET UP NETWORK' flow in 193's own main.js:
 - 'network_tpl' / ntwtopo endpoint names + POST fields (the app drives the SAME web CGI)
 - what the setup flow POSTs (root change happens here)
 - isRoot / ntwtopo_cfg structure"""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
P = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

js = None
for _ in range(6):
    n = Beacon2("192.168.8.193","admin",P)
    try:
        if n.login():
            r = n.s.get(n.base + "/web_whw/main.d55f48477b4a6570.js", timeout=30)
            if r.status_code==200: js=r.text; break
    except Exception:
        pass
    time.sleep(4)
if not js:
    print("main.js not fetched"); sys.exit(0)

def show(pat, ctx=200, maxhits=5, label=""):
    print("\n########## %s ##########" % (label or pat))
    c=0
    for m in re.finditer(pat, js):
        i=m.start()
        print("  ...%s..." % js[max(0,i-ctx):i+ctx].replace("\n"," ")[:ctx*2+40])
        c+=1
        if c>=maxhits: break
    if c==0: print("  (no match)")

show(r"network_tpl", 250, 6, "network_tpl endpoints/fields")
show(r"ntwtopo", 150, 5, "ntwtopo refs")
show(r"isRoot", 250, 5, "isRoot handling")
show(r"SET_NTW_TP|set_network_tpl|SET_NTW_TOP", 200, 4, "network-tpl WRITER")
# endpoint map: get/set network template
show(r'"network_tpl[^"]*"|network_tpl_[a-z_]+', 60, 10, "network_tpl endpoint literals")
# the app's onboarding 'setup' button flow: 'SET_UP'|'setup_network'|'onboard'
show(r"SET_UP_NETWORK|setupNetwork|network_setup|SET_NTW|SET_NETWORK", 200, 5, "setup-network flow")
print("DONE")

