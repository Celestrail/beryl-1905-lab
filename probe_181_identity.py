import os, sys, warnings, socket
warnings.filterwarnings("ignore")
sys.path.insert(0, os.getcwd())
import nokia_beacon2 as nb

for host, pws in [("18.1", ["__NOKIA_UI_PASS__", "__PSK_CANDIDATE__"]),
                  ("18.193", ["__NOKIA_UI_PASS__"]),
                  ("18.195", ["__PSK_CANDIDATE__"])]:
    ip = "192.168." + host
    s = socket.socket(); s.settimeout(2.5)
    try:
        s.connect((ip, 443)); open_ = True
    except Exception as e:
        open_ = False
    s.close()
    if not open_:
        print("%-8s 443 CLOSED" % ip)
        continue
    done = False
    for pw in pws:
        try:
            b = nb.Beacon2(ip, "admin", pw)
            d = b.login()
            if not (isinstance(d, dict) and d.get("sid")):
                print("%-8s 443 open, enc login (%s) FAIL: %s" % (ip, pw, str(d)[:60]))
                continue
            s2 = b.s; s2.verify = False
            r = s2.post("https://%s/login_app.cgi" % ip, data="name=admin&pswd=%s&srip=" % pw, timeout=20)
            j = r.json()
            print("%-8s 443 OPEN :: gwsnum=%s gwmodel=%s onboard=%s (pw %s, L1 result %s)" %
                  (ip, j.get("gwsnum"), j.get("gwmodel"), j.get("onboard", "?"), pw, j.get("result")))
            done = True
            break
        except Exception as e:
            print("%-8s 443 open but login err (%s): %s" % (ip, pw, str(e)[:50]))
    if not done:
        print("%-8s 443 open but no login succeeded" % ip)


