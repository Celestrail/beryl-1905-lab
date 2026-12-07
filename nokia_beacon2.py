"""Nokia Beacon 2 (3121) authenticated API client.

Login handshake (reverse-engineered, per joewis/nokia-router-api):
  POST /login_web_app.cgi?nonce  -> {nonce, randomKey, salt, pubkey}
  password -> sha256-crypt ($5$salt$hash)
  payload -> AES-128-CBC(PKCS7)
  "b64(key) b64(iv)" -> RSA/PKCS1v15
  POST /login_web_app.cgi encrypted=1&ct=..&ck=.. -> {sid, token}
then POST <endpoint> csrf_token=<token> with cookie sid=<sid>.
"""
import base64, json, os, re, sys, urllib.parse

import requests
import urllib3
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

urllib3.disable_warnings()

sys.path.insert(0, ".")
import gl_router as _G          # sha256_crypt already verified vs glibc vectors
sha256_crypt = _G.sha256_crypt


def _url_b64(s: str) -> str:
    """JS base64url_escape: + -> -, / -> _, = -> . (pure substitution)."""
    return s.translate(str.maketrans("+/", "-_")).replace("=", ".")


def aes_cbc_encrypt(key, iv, plaintext):
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    pad = 16 - (len(plaintext) % 16)
    return enc.update(plaintext + bytes([pad]) * pad) + enc.finalize()


ENDPOINTS = {
    "routerinfo": "main_web_app.cgi",
    "device_info": "device_status_web_app.cgi?getroot",
    "status": "dashboard_status_web_app.cgi",
    "clients": "device_home_nw_client_status_web_app.cgi",
    "devices": "dashboard_device_status_web_app.cgi",
    "capabilities": "capabilities_status_web_app.cgi",
    "mesh": "mesh_status_web_app.cgi",
    "beacon_mode": "whw_beacon_mode_app_status_web_app.cgi",
    "wlan_config": "wlan_config_status_web_app.cgi",
    "tr69": "tr69_status_web_app.cgi",
    "tr369": "tr369_status_web_app.cgi",
    "log": "log_status_web_app.cgi",
    "diag": "diag_status_web_app.cgi",
    "firewall": "firewall_status_web_app.cgi",
    "upnp": "upnp_status_web_app.cgi",
    "ddns": "ddns_status_web_app.cgi",
    "lan_ipv4": "lan_ipv4_status_web_app.cgi",
    "wan_internet": "wan_internet_status_web_app.cgi",
    "upgrade": "upgrade_web_app.cgi",
}


class Beacon2:
    def __init__(self, host, user="admin", password=""):
        self.base = "https://%s" % host
        self.user = user
        self.password = password
        self.s = requests.Session()
        self.s.verify = False
        self.s.headers["Content-Type"] = "application/x-www-form-urlencoded"
        self.sid = None
        self.token = None
        self.challenge_data = None

    def challenge(self):
        r = self.s.post(self.base + "/login_web_app.cgi?nonce",
                        data="userName=%s" % self.user, timeout=15)
        return r.json()

    def login(self):
        ch = self.challenge()
        self.challenge_data = ch
        pw_hash = sha256_crypt(self.password, ch["salt"])
        payload = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
                   % (self.user, ch["randomKey"], urllib.parse.quote(pw_hash, safe=""),
                      _url_b64(ch["nonce"]), "", ""))
        # enckey/enciv are filled below (need base64 of key/iv first)
        aes_key = os.urandom(16)
        aes_iv = os.urandom(16)
        k64 = base64.b64encode(aes_key).decode()
        v64 = base64.b64encode(aes_iv).decode()
        payload = ("userhash=%s&RandomKeyhash=%s&response=%s&nonce=%s&enckey=%s&enciv=%s&nohash=1&hPassword=undefined"
                   % (self.user, ch["randomKey"], urllib.parse.quote(pw_hash, safe=""),
                      _url_b64(ch["nonce"]), _url_b64(k64), _url_b64(v64)))
        ct = aes_cbc_encrypt(aes_key, aes_iv, payload.encode())
        pub = serialization.load_pem_public_key(ch["pubkey"].encode())
        ck = pub.encrypt(("%s %s" % (k64, v64)).encode(), padding.PKCS1v15())
        body = "encrypted=1&ct=%s&ck=%s" % (_url_b64(base64.b64encode(ct).decode()),
                                            _url_b64(base64.b64encode(ck).decode()))
        r = self.s.post(self.base + "/login_web_app.cgi", data=body, timeout=15)
        try:
            d = r.json()
        except Exception:
            return {"status": r.status_code, "body": r.text[:500]}
        if "sid" in d:
            self.sid = d["sid"]
            self.token = d.get("token")
            self.s.cookies.set("sid", self.sid)
        return d

    def get(self, endpoint, extra=""):
        if not self.sid:
            self.login()
        r = self.s.post(self.base + "/" + endpoint + extra,
                        data="csrf_token=%s" % self.token, timeout=20)
        txt = r.text
        if "\r\n\r\n" in txt:
            txt = txt.split("\r\n\r\n", 1)[1]
        t = re.sub(r"\[\s*,", "[", txt)
        t = re.sub(r"\{\s*,", "{", t)
        t = re.sub(r",\s*([}\]])", r"\1", t)
        try:
            return json.loads(t)
        except Exception:
            return {"_raw": txt[:4000]}


if __name__ == "__main__":
    host = sys.argv[1] if len(sys.argv) > 1 else "192.168.8.193"
    b = Beacon2(host, os.environ.get("NOKIA_USER", "admin"), os.environ.get("NOKIA_PASS", ""))
    ch = b.challenge()
    print("=== challenge ===")
    print(json.dumps({k: (v[:50] + "..." if k == "pubkey" else v) for k, v in ch.items()}, indent=1))
    if b.password:
        print("=== login ===")
        print(json.dumps(b.login())[:400])
