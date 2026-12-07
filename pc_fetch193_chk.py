import requests, urllib3, json
urllib3.disable_warnings()
s = requests.Session(); s.verify = False
r = s.get("https://192.168.8.193/login_app.cgi?chk", timeout=20)
print("=== REAL 193 login_app.cgi?chk  (status %d) ===" % r.status_code)
try:
    j = r.json()
    print(json.dumps(j, indent=1))
except Exception:
    print(r.text[:800])
