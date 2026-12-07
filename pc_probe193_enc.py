import importlib, json
mod = importlib.import_module("nokia_beacon2")
H = "https://192.168.8.193"
b = mod.Beacon2("192.168.8.193", "admin", "__NOKIA_UI_PASS__")
d = b.login()
print("enc login:", d.get("sid")[:16] if isinstance(d, dict) else d)
# probe alternate gmode values for the country CGI through the encrypted session
for gm in ["list", "all", "wlccodelist", "getlist", "wl_country_code_list",
           "countrylist", "codelist", "table"]:
    r = b.s.get(H + "/whw_wlcountrycode_status_app.cgi?gmode=" + gm, timeout=20)
    print("gmode=%-24s -> %s | %s" % (gm, r.status_code, r.text.strip()[:150].replace("\n", " ")))
# and the writer CGI, in case the list lives there
for ep in ["/whw_wlcountycode_app.cgi?gmode=get", "/whw_wlcountycode_app.cgi"]:
    r = b.s.post(H + ep, data="csrf_token=%s" % b.token, timeout=20)
    print(ep, "->", r.status_code, "|", r.text.strip()[:150].replace("\n", " "))

