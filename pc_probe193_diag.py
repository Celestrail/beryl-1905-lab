import requests, urllib3, time, socket
urllib3.disable_warnings()
# 1) is 193 up at all?
try:
    s = socket.create_connection(("192.168.8.193", 443), 5)
    print("tcp 443: OPEN"); s.close()
except Exception as e:
    print("tcp 443 FAIL:", e); raise SystemExit
P = "__NOKIA_UI_PASS__"
for i in range(3):
    try:
        r = requests.post("https://192.168.8.193/login_app.cgi",
                          data="name=admin&pswd=%s&srip=" % P,
                          verify=False, timeout=20, allow_redirects=True)
        print(i, "status", r.status_code, "bytes", len(r.content),
              "redirects", [h.status_code for h in r.history][:5])
        print("   headers loc:", r.headers.get("Location", "-"))
        print("   body:", r.text[:200].replace("\n", " "))
    except Exception as e:
        print(i, "EXC", repr(e)[:200])
    time.sleep(3)
try:
    r = requests.get("https://192.168.8.193/", verify=False, timeout=20)
    print("GET / ->", r.status_code, len(r.content), r.text[:80].replace("\n", " "))
except Exception as e:
    print("GET / EXC", repr(e)[:150])

