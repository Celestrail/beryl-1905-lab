"""Read TLS cert + HTTPS admin surface of the beacons."""
import ssl, socket, sys, json, urllib.request

HOSTS = [("192.168.8.193", 443), ("192.168.8.195", 443), ("192.168.8.195", 80)]

def cert(host, port):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, port), timeout=6) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                c = ssock.getpeercert(True)
                import hashlib
                der = c
                s = ssock.version()
                # decode via ssl's dict form
                d = ssock.getpeercert()
                return {"proto": s, "subject": d.get("subject"), "issuer": d.get("issuer"),
                        "valid": d.get("notAfter"), "san": d.get("subjectAltName"),
                        "der_sha256": hashlib.sha256(der).hexdigest()[:16]}
    except Exception as e:
        return {"error": str(e)[:120]}

for host, port in HOSTS:
    print("== %s:%d ==" % (host, port))
    print(json.dumps(cert(host, port), indent=1, default=str)[:900])
    print()
