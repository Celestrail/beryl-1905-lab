"""HTTPS GET against the beacon admin + cert parsing."""
import ssl, socket, json, sys

HOST = "192.168.8.193"

# 1) cert via cryptography if available
try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with socket.create_connection((HOST, 443), timeout=6) as s:
        with ctx.wrap_socket(s, server_hostname=HOST) as ss:
            der = ss.getpeercert(True)
    c = x509.load_der_x509_certificate(der)
    print("=== CERT ===")
    print("subject:", c.subject.rfc4514_string())
    print("issuer :", c.issuer.rfc4514_string())
    print("not_before:", c.not_valid_before_utc, " not_after:", c.not_valid_after_utc)
    print("serial:", c.serial_number)
    print("fingerprint sha256:", c.fingerprint(hashes.SHA256()).hex()[:32])
    try:
        for ext in c.extensions:
            if ext.oid.name == "subjectAltName":
                print("SAN:", ext.value)
    except Exception:
        pass
except ImportError:
    print("cryptography not installed; skipping cert parse")
except Exception as e:
    print("cert error:", e)

# 2) HTTPS requests
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
import urllib.request
paths = ["/", "/login.html", "/index.html", "/web/",
         "/device_status_web_app.cgi", "/main_web_app.cgi",
         "/web_whw/", "/dashboard", "/api/status"]
print("\n=== HTTPS probes ===")
for p in paths:
    url = "https://%s%s" % (HOST, p)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=7) as r:
            body = r.read(120000).decode("utf-8", errors="replace")
            st = r.status
    except urllib.error.HTTPError as e:
        body = e.read(2000).decode("utf-8", errors="replace")
        st = e.code
    except Exception as e:
        print("  %-40s ERR %s" % (p, str(e)[:60]))
        continue
    snippet = " ".join(body.split())[:280]
    print("  %-40s %s | %s" % (p, st, snippet))
