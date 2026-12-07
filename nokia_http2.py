"""HTTPS GET against the beacon admin with an unverified context (http.client)."""
import ssl, socket, json, http.client, re, sys

HOST = sys.argv[1] if len(sys.argv) > 1 else "192.168.8.193"

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

# cert subject/issuer via ssl's own parser
try:
    with socket.create_connection((HOST, 443), timeout=6) as s:
        with ctx.wrap_socket(s, server_hostname=HOST) as ss:
            der = ss.getpeercert(binary_form=True)
            peercert = ss.getpeercert()  # requires CAVerification off -> often None
    pem = ssl.DER_cert_to_PEM_cert(der)
    print("=== CERT PEM (head) ===")
    print(pem[:120], "...")
    # crude text extraction from DER
    txt = der.decode("latin-1", errors="ignore")
    names = re.findall(r"[A-Za-z0-9 .\-']{4,60}", txt)
    interesting = [n for n in names if any(k in n for k in ("Nokia", "Beacon", "WiFi", "nokia", "beacon", "Com", "Ltd", "Inc"))]
    print("strings of interest:", sorted(set(interesting))[:20])
except Exception as e:
    print("cert:", e)

paths = ["/", "/login.html", "/index.html", "/web/", "/gui/",
         "/device_status_web_app.cgi", "/main_web_app.cgi",
         "/web_whw/", "/dashboard", "/api/status", "/capabilities_status_web_app.cgi"]
print("\n=== HTTPS probes %s ===" % HOST)
for p in paths:
    try:
        c = http.client.HTTPSConnection(HOST, 443, timeout=7, context=ctx)
        c.request("GET", p, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
        r = c.getresponse()
        body = r.read(150000).decode("utf-8", errors="replace")
        print("  %-40s %s %s | %s" % (p, r.status, r.reason, " ".join(body.split())[:250]))
        c.close()
    except Exception as e:
        print("  %-40s ERR %s" % (p, str(e)[:70]))
