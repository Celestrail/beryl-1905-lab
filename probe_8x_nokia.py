"""Sweep the up 8.x hosts for a Nokia HTTPS GUI (enc login ?chk identity).
Candidate list = earlier ping sweep results + 193/195 guesses."""
import os, sys, warnings, socket
warnings.filterwarnings("ignore")
sys.path.insert(0, os.getcwd())
import nokia_beacon2 as nb

CANDS = ["8.195","8.193","8.197","8.207","8.222","8.231","8.232","8.233","8.105","8.106","8.128","8.164","8.166"]
PW = {"8.193": "__NOKIA_UI_PASS__"}
for host in CANDS:
    ip = "192.168." + host
    s = socket.socket(); s.settimeout(2.0)
    try:
        s.connect((ip, 443)); open443 = True
    except Exception:
        open443 = False
    s.close()
    if not open443:
        print("%-12s 443 closed" % ip)
        continue
    pw = PW.get(host, "__PSK_CANDIDATE__")
    try:
        b = nb.Beacon2(ip, "admin", pw)
        d = b.login()
        if not (isinstance(d, dict) and d.get("sid")):
            # maybe wrong pw; try the other
            if pw == "__PSK_CANDIDATE__":
                b2 = nb.Beacon2(ip, "admin", "__NOKIA_UI_PASS__"); d2 = b2.login()
                print("%-12s 443 OPEN, enc-login(__PSK_CANDIDATE__)=FAIL, enc-login(W5V7)=%s" % (ip, "ok" if isinstance(d2, dict) and d2.get("sid") else "FAIL"))
            else:
                print("%-12s 443 OPEN, enc-login(%s) FAIL" % (ip, pw))
            continue
        s2 = b.s; s2.verify = False
        r = s2.post("https://%s/login_app.cgi" % ip, data="name=admin&pswd=%s&srip=" % pw, timeout=20)
        j = r.json()
        print("%-12s 443 OPEN :: enc-ok :: L1 gwsnum=%s gwmodel=%s (pw %s)" %
              (ip, j.get("gwsnum"), str(j.get("gwmodel","")), pw))
    except Exception as e:
        print("%-12s 443 OPEN but err: %s" % (ip, str(e)[:50]))


