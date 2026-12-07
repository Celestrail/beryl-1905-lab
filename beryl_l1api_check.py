"""Confirm the nokia_beacon2 API I need to port the 193 encrypted-L1 recipe onto 195:
Beacon2 session attrs (.s, .base, .login, .token), and the crypto helpers.
Pure-local + one 195 probe of the ?nonce endpoint on the AUTHENTICATED session."""
import os, sys, json
sys.path.insert(0, os.getcwd())
import nokia_beacon2 as NB

print("== nokia_beacon2 helper check ==")
for name in ("Beacon2", "sha256_crypt", "aes_cbc_encrypt", "_url_b64"):
    print("  %-16s -> %s" % (name, hasattr(NB, name)))

# Beacon2 attributes
b = NB.Beacon2("192.168.8.195", "admin", os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__"))
ok = b.login()
print("\n195 web login:", "OK" if ok else "FAIL")
print("Beacon2 attrs: base=%s has_s=%s has_token=%s sid=%s" %
      (getattr(b, "base", None), hasattr(b, "s"), hasattr(b, "token"),
       (getattr(b, "sid", None) or "")[:12]))

# The 193 recipe posts ?nonce on the AUTHENTICATED session
print("\n== ?nonce on the authenticated session ==")
for cgi in ("login_app.cgi", "l1_login_app.cgi", "app_login_app.cgi"):
    try:
        r = b.s.post(b.base + "/" + cgi + "?nonce", data="userName=admin", timeout=15)
        try:
            j = r.json()
        except Exception:
            j = {"raw": r.text[:150]}
        print("  %-18s -> %s %s" % (cgi, r.status_code, json.dumps(j)[:200]))
    except Exception as e:
        print("  %-18s ERR %s" % (cgi, str(e)[:60]))

