"""Headless L1-zero-touch reconstruction on 193 using the QR keypair.
Goal: mint the privileged session the app uses, then fire the 403-gated
whw_zerotouchonb_app.cgi (AddBeacon / status). We try:
  1) websocket L1 login (websoc_session_web_app.cgi) w/ KY/1P
  2) login_app variants
  3) AddBeacon / zerotouch-status WITH a session cookie from (1)/(2)
Read the exact responses; that's what tells us the privileged flow's shape.
"""
import sys, os, json, base64, urllib.parse, http.client, socket
import requests, http.cookies
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2, sha256_crypt, aes_cbc_encrypt, _url_b64
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
HOST = "192.168.8.193"
KY, PSK = "__KY_193__", "__PSK_1P__"

b = Beacon2(HOST, "admin", PASS)
print("admin login:", "OK" if b.login() else "FAIL")
if b.sid:
    tok = b.token or ""
    # current root state
    try:
        st = b.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
        print("workMode:", json.dumps(st)[:160])
    except Exception as e:
        print("workMode err", str(e)[:60])
    # fire AddBeacon with the real PC serial, via the APP cgi, WITH csrf+session
    tries = [
        ("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=ALCLB2PC0001"),
        ("whw_zerotouchonb_app.cgi", "act=AddBeacon&BeaconSrn=ALCLB2PC0001&L1Key=%s&PreSharedKey=%s" % (KY, PSK)),
        ("whw_zerotouchonb_status_app.cgi", "gmode=get&L1Key=%s" % KY),
        ("whw_zerotouchonb_status_app.cgi", "gmode=start"),
    ]
    for cgi, q in tries:
        try:
            r = b.s.post("https://%s/%s" % (HOST, cgi), data=q + ("&csrf_token=%s" % tok if tok else ""), timeout=15)
            print("%s [%s] -> %s %s" % (cgi, q[:40], r.status_code, r.text[:120]))
        except Exception as e:
            print(cgi, "ERR", str(e)[:80])
    # GET variants of the status cgi
    for q in ["?gmode=get", "?gmode=start&BeaconSrn=ALCLB2PC0001"]:
        try:
            r = b.s.get("https://%s/whw_zerotouchonb_status_app.cgi%s" % (HOST, q), timeout=15)
            print("GET status", q, "->", r.status_code, r.text[:120])
        except Exception as e:
            print("GET status ERR", str(e)[:60])
print("DONE")



