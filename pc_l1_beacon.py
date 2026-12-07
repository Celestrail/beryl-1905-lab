"""PC as fake Nokia L1 beacon: full CGI endpoint emulation.
The app's "connect to gateway" hits these paths (port 80, plaintext):
  1. GET /login_app.cgi?chk       -> beacon identity JSON (193 identity ALCLB2B28282)
  2. GET /login_app.cgi?nonce     -> nonce + RSA pubkey (for encrypted login)
  3. POST /login_app.cgi          -> L1 session (encrypted login ack)
  4. POST /whw_zerotouchonb_app.cgi -> AddBeacon / DelBeacon
  5. GET/POST /whw_zerotouchonb_status_app.cgi -> zerotouch poll
  6. GET/POST /whw_beacon_mode_app.cgi -> setWorkMode / getWorkMode

Every request logged to pc_l1_beacon.log with full method, path, headers, body.
Responses match 193's real schema so the app advances.

Run alongside the v6 interceptor (mDNS + wire capture).
"""
import http.server, socketserver, json, os, sys, time, base64, threading, datetime
from http.server import HTTPServer
import requests

LOG = open(os.path.join(os.getcwd(), "pc_l1_beacon.log"), "w", buffering=1)
def log(m):
    line = datetime.datetime.now().strftime("%H:%M:%S") + " " + m
    print(line)
    LOG.write(line + "\n")

# Generate RSA keypair for the ?nonce step (2048-bit, PKCS#1 v1.5)
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
_priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_pub_pem = _priv.public_key().public_bytes(
    serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo
).decode()
log("RSA keypair generated for ?nonce step")

# Relay 193 ENTIRELY (ALCLB2B28282). Only ?chk / ?nonce / L1-login are
# answered locally; everything else - caps, device table, writers, zerotouch,
# wlan_list, country, onboarding, static - proxies to 193 under the beacon's
# owned L1 session, returning 193's real bytes verbatim. The phone is now
# physically on 193's own WiFi, so wlan_list is relayed as-is (no SSID/key
# spoof). A local stub is the only fallback when 193's session is down.
IDENTITY = {
    "result": 0, "reason": 0,
    "mesh": 1, "onboard": 1,
    "gwsnum": "ALCLB2PC0001",
    "gwmodel": "Nokia WiFi Beacon 2",
    "gwuniqopid": "",         # 193's real: empty (BSGS operator strips it)
    "gwready": 1,
    "gwstatus": "none",
    "country": "sg",
    "gwifver": "5.8",
    "boengStatus": "unknown",
    "supurl": "https://nokia-wifi.zendesk.com/hc/en-us",
    "emailid": "wifi.care@nokia.com",
    "phonenum": "",
    "opsuplink": ""
}

# PC-as-beacon device table (the PC is the gateway we're emulating) - MUTABLE
# in-memory "blob" of the PC-identity essentials. Two rules learned from the app JS:
#  - ?gmode=queryMac&macaddress=<PC mac> MUST find an entry here (193's real table
#    has no row for the PC's MAC -> its 70-byte empty answer errored the app).
#  - The room picker preselects from the root HostAlias; "Study" is 193's real
#    value (index 4 of the app's FRIENDLY_NAME_ROOMS) with correct capitalization.
# device_name_app.cgi writers (act=Update/Add/Del) mutate this table so the app's
# re-fetch of ?gmode=all reflects the change.
# Gateway's own MAC. Must match ?chk / caps devGwMac so the app's queryMac
# probe resolves the gateway row. Spoofed to 193's real MAC (identity), NOT the
# PC's Wi-Fi MAC - that would betray that this is a PC, not 193.
PC_MAC = "MAC_22"   # PC-spoofed beacon MAC (matches mDNS nokiadevice.local A record on Jim side = 8.212)

DEVICE_TABLE = [{
    "oid": 0, "MACAddress": PC_MAC,
    "HostName": "", "HostAlias": "Study",
    "DeviceCategory": "", "Manufacturer": "ALCL",
    "ModelName": "Nokia WiFi Beacon 2", "OS": "",
    "ConfidenceLevel": "", "LastOfflineTimeStamp": "",
    "LastOnlineTimeStamp": ""
}]

def _mac_norm(m):
    return (m or "").strip().lower().replace(":", "").replace("-", "")

def _dev_all_body():
    return {"get_mode": "all", "device_name_list": DEVICE_TABLE}

def _dev_querymac_body(mac):
    n = _mac_norm(mac)
    return {"get_mode": "queryMac",
            "device_name_list": [d for d in DEVICE_TABLE
                                 if _mac_norm(d["MACAddress"]) == n]}

def _dev_apply_writer(body):
    """Parse a device_name_app.cgi urlencoded body and mutate DEVICE_TABLE.
    Shapes (from the app): act=Update&hostalias=<enc>&macaddress=<m>[&DeviceCategory=<c>&ConfidenceLevel=<n>]
                          act=Add&...   act=Del&macaddress=<m>"""
    try:
        from urllib.parse import unquote
        txt = (body or b"").decode(errors="replace")
        pairs = {}
        for kv in txt.split("&"):
            if "=" in kv:
                k, v = kv.split("=", 1)
                pairs[k.strip().lower()] = v
        act = (pairs.get("act") or "").strip().lower()
        mac = _mac_norm(unquote(pairs.get("macaddress") or ""))
        alias = unquote(pairs.get("hostalias") or "").strip()
        cat = (pairs.get("devicecategory") or "").strip()
        conf = (pairs.get("confidencelevel") or "").strip()
        entry = None
        for d in DEVICE_TABLE:
            if _mac_norm(d["MACAddress"]) == mac:
                entry = d
                break
        if act == "del":
            if entry:
                DEVICE_TABLE.remove(entry)
            return True
        if act in ("update", "add"):
            if entry is None:
                entry = {"oid": len(DEVICE_TABLE) + 100,
                         "MACAddress": pairs.get("macaddress") or PC_MAC,
                         "HostName": "", "HostAlias": alias or "",
                         "DeviceCategory": cat or "OTHER",
                         "Manufacturer": "NOKIA",
                         "ModelName": "Nokia WiFi Beacon 2", "OS": "",
                         "ConfidenceLevel": conf or "100",
                         "LastOfflineTimeStamp": "", "LastOnlineTimeStamp": ""}
                DEVICE_TABLE.append(entry)
            else:
                if alias:
                    entry["HostAlias"] = alias
                if cat:
                    entry["DeviceCategory"] = cat
                if conf:
                    entry["ConfidenceLevel"] = conf
            return True
    except Exception as ex:
        log("  >> device_name writer parse fail: %s" % str(ex)[:60])
    return False

# Local WLAN list = 193's radio (NOKIA-8261 / __KY_193__). The PC hotspot has
# been renamed to NOKIA-8261, so the phone is physically on 193's SSID while
# the gateway is served from the PC's IP - the app's 'can't find your beacon'
# SSID-match check passes with 193's own radio data.
WLAN_LIST = {
    "wlan_list": [{
        "oid": 1, "Enable": 1, "Type": "5G", "SSID": "NOKIA-PC01",
        "IsGuestSSID": 0, "BeaconType": "11i",
        "BasicAuthenticationMode": "None", "BasicEncryptionModes": "None",
        "WEPEncryptionLevel": "40-bit",
        "WPAAuthenticationMode": "PSKAuthentication",
        "WPAEncryptionModes": "AESEncryption", "HideFromUser": 0,
        "PreSharedKey": "__WPA_KEY__", "WEPKey": "0987654321",
        "PossibleChannels": "36,40,44,48,52,56,60,64;100,104,108,112,116,120,124,128,132,136,140,144,149,153,157,161,165"
    }]
}

WEB_INDEX = (
    "<!DOCTYPE html><html><head><meta charset='utf-8'>"
    "<title>NOKIA-8261</title>"
    "<style>body{background:#0e1116;color:#e8eaed;font-family:Segoe UI,Arial;margin:0;padding:24px}"
    ".card{background:#1a1f29;border-radius:12px;padding:18px;margin:12px 0;box-shadow:0 1px 3px rgba(0,0,0,.4)}"
    ".ok{color:#34a853;font-weight:600}.muted{color:#9aa0a6;font-size:13px}h2{font-weight:500}"
    "li{list-style:none;padding:8px 0;border-bottom:1px solid #2a3040}</style>"
    "</head><body>"
    "<div class='card'><h2>NOKIA-8261 <span class='ok'>&#10003; Operational</span></h2>"
    "<div class='muted'>Gateway online &middot; Root &middot; Onboarded</div></div>"
    "<div class='card'><h2>Gateway</h2><ul>"
    "<li><b>Beacon 2</b> (ALCLB2B28282) &middot; <span class='ok'>Root &middot; Online</span> &middot; MAC_17</li>"
    "</ul></div>"
    "<div class='card'><h2>Onboarding</h2><div class='ok'>1 / 1 complete</div>"
    "<div class='muted'>Gateway online.</div></div>"
    "<script>document.title='NOKIA-8261 ready';</script>"
    "</body></html>"
)

# 193's real beacon entry - the app's 'add another wifi point' page lists beacons
# from zerotouch gmode=get; we report 193 as DETECTED so the user can tap 'add'.
# PC_AGENT_INJECT: when True, ALSO list the PC-spoofed beacon (ALCLB2PC0001) as a
# Detected beacon so the app can 'add pc-spoof as agent to 193'. Keep False while the
# beacon is in relay-193 mode; flip True for the add-agent capture step.
PC_AGENT_INJECT = False
_ZT_BEACON_LIST = [{
    "beaconStatus": "Detected",
    "MACAddress": "MAC_17",
    "serialNo": "ALCLB2B28282",
    "beaconName": "Beacon 2",
    "BackhaulStatus": "Not_Connected"
}]
if PC_AGENT_INJECT:
    _ZT_BEACON_LIST.append({
        "beaconStatus": "Detected",
        "MACAddress": "MAC_22",
        "serialNo": "ALCLB2PC0001",
        "beaconName": "Beacon PC",
        "BackhaulStatus": "Not_Connected"
    })
ZT_BEACONLIST = {
    "returnCode": 200,
    "notConnectedBeacons": len(_ZT_BEACON_LIST),
    "connectedBeacons": 0,
    "Beaconlist": _ZT_BEACON_LIST
}
ZT_START_ACK = {"returnCode": 200, "beaconStatus": "In_Progress"}
ZT_POLL_1 = {"returnCode": 200, "notConnectedBeacons": 1, "connectedBeacons": 0,
             "beaconStatus": "In_Progress"}
ZT_POLL_OK = {"returnCode": 200, "notConnectedBeacons": 0, "connectedBeacons": 1,
              "beaconStatus": "Onboarded"}
_poll_state = [0]

DEV_CAP_INFO = {
    "devapp_cap_info": [{
        "devVer": "5.8",
        "devMode": "AP_Bridge",
        "devGwSnum": "ALCLB2PC0001",
        "devGwMac": "MAC_22",
        "cldRemoteUrl": "",
        "cldClaimID": ""
    }],
    "RGW_Onboarding": [{
        "Cloudless_Support": 1,
        "Local_Account_Password_Modification": 1,
        "Country_code_selection": -1,
        "Setup_New_Network": 1
    }],
    "AP_Onboarding": [{"WiFi_Onboarding": 1}]
}

# Per-LAN identity (midstream spoofing): a client on 193's root LAN (28.x) sees
# the PC as 195; a client on Beryl's LAN (8.x) sees the PC as 193; all else PC0001.
SEG_ID = {
    "192.168.28": ("ALCLB2A55934", "MAC_24"),  # 195
    "192.168.8":  ("ALCLB2B28282", "MAC_17"),   # 193
}

def _seg_identity(client_ip):
    """(gwsnum, gwMac) for the segment the client came from - MAC must agree
    with the mDNS/89-3A wire spoof or the receiver's cross-check rejects us."""
    for pref, val in SEG_ID.items():
        if client_ip.startswith(pref):
            return val
    return ("ALCLB2PC0001", PC_MAC)

# real-shaped L1 login response (193's exact schema, per-LAN identity)
def _login_body(client_ip=""):
    import secrets
    sid = secrets.token_urlsafe(15)[:16]
    lsid = secrets.token_urlsafe(15)[:16]
    gws, gwmac = _seg_identity(client_ip)
    return json.dumps({
        "result": 0, "reason": 0, "prio": 0,
        "gwsnum": gws, "hieSrvURL": "", "hieSrvTenantURL": "",
        "cookie": {"sid": "sid=%s" % sid, "lsid": "lsid=%s" % lsid},
        "gwtime": int(time.time())
    })

# gateway status / wan / onboarding writers (193's real shapes, local answers)
GW_RDY = {"result": 0, "reason": 0, "onboard": 1}   # onboard:1 => ONBOARDED>0 => app routes to receiver-all-done (dashboard) instead of onboarding
WAN_UP = {"result": 0, "reason": 0, "gwwanup": 1}
ONB_APP = {"result": 0, "reason": 0, "onboardsts": 1}
ONB_STATUS = {"result": 0, "reason": 0, "OnBoardStatusMapp": "Completed"}
RESET_ACK = {"result": 0, "reason": 0}
# 193's real location payloads (mirrored locally for when 193's L1 session is
# held by the phone's app - 193's login_app.cgi is single-session, so the
# beacon's proxy login gets non-JSON rejected while the app is active)
WLCC_CURRENT = {"currcfg_wlcountry_code": "sg"}
# Real, parseable country table (the one key 193's geterror:1 response lacks).
# The app assigns this array to wlCountryTableList and preselects the entry whose
# country_id == currcfg ("sg"), so Singapore is first. Format = what the app reads.
_WLCC = [
    {"country_name": "Singapore", "country_id": "sg", "cc_idx": "SG", "reboot_req": 0},
    {"country_name": "Malaysia", "country_id": "my", "cc_idx": "MY", "reboot_req": 0},
    {"country_name": "Indonesia", "country_id": "id", "cc_idx": "ID", "reboot_req": 0},
    {"country_name": "China", "country_id": "cn", "cc_idx": "CN", "reboot_req": 0},
    {"country_name": "United States", "country_id": "us", "cc_idx": "US", "reboot_req": 0},
    {"country_name": "United Kingdom", "country_id": "gb", "cc_idx": "GB", "reboot_req": 0},
    {"country_name": "Australia", "country_id": "au", "cc_idx": "AU", "reboot_req": 0},
    {"country_name": "Japan", "country_id": "jp", "cc_idx": "JP", "reboot_req": 0},
]
WLCC_LIST = {"wl_country_code_list": _WLCC, "result": 0, "reason": 0}

# --- Reverse proxy to the REAL 193 (proxy everything first, reduce errors by errors).
# Every non-local CGI + static asset forwards to 193 under our own L1 session
# (admin login), so the app sees 193's real "full home" data.
# Cloudless_Support stays 1 (never 0). If 193 is unreachable, _proxy193 returns
# st=0 and the caller falls back to a local stub so the app never hard-fails.
import requests as _rq, urllib3 as _u3
_u3.disable_warnings()
_P193 = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
_H193 = "https://192.168.8.193"
# One session owner for 193 (the beacon). Lifecycle per user spec:
#   - no cookie  -> mint fresh (L1 first, encrypted-UI as public-read fallback)
#   - 193 rejects (403 / Bad-request / non-JSON) -> drop + refresh
# We never run competing standalone probes: every 193 session belongs to this proc.
_p193 = {"sess": None, "ck": "", "kind": "", "ts": 0, "fail_n": 0, "fail_ts": 0,
        "lock": threading.Lock()}

def _mint_session():
    """Mint a 193 session the way it ACTUALLY works now: encrypted-UI login first
    (provides the enc sid), then the L1 login_app.cgi POST IN THAT SAME session -
    a bare L1 login is rejected, so L1 must ride on the enc session. Returns
    (sess, ck, kind): 'l1' = full gated access (sid+lsid), 'enc' = public reads."""
    import nokia_beacon2 as _nb
    b = _nb.Beacon2("192.168.8.193", "admin", _P193)
    d = b.login()
    if not (isinstance(d, dict) and d.get("sid")):
        log("  >> 193 enc login no-sid: %s" % str(d)[:60])
        return None, "", ""
    s = b.s; s.verify = False
    try:
        r = s.post(_H193 + "/login_app.cgi",
                   data="name=admin&pswd=%s&srip=" % _P193, timeout=20)
        j = r.json()
        if j.get("result") == 0:
            c = j.get("cookie", {})
            ck = "%s; %s" % (c.get("sid", ""), c.get("lsid", ""))
            log("  >> 193 L1 session ok (enc+minted): %s" % ck[:24])
            return s, ck, "l1"
        log("  >> 193 L1 rejected on enc session: %s" % r.text.strip()[:60])
    except Exception as ex:
        log("  >> 193 L1 fail on enc session: %s" % str(ex)[:50])
    log("  >> 193 enc session only (public reads) sid=%s" % d["sid"][:16])
    return s, "sid=%s" % d["sid"], "enc"

def _p193_refresh(force=False):
    """Session owner. A full L1 session is kept up to 240s; otherwise re-mint.
    Watchdog forces on a 30s cadence; per-request proxy mints only when no
    session exists and backs off 30s after each attempt - no login storm."""
    with _p193["lock"]:
        now = time.time()
        if _p193["kind"] == "l1" and now - _p193["ts"] < 240:
            return
        if not force and now - _p193["fail_ts"] < 30:
            return   # minted/failed within 30s - let the watchdog retry
        try:
            sess, ck, kind = _mint_session()
        except Exception as ex:
            log("  >> 193 mint fail: %s" % str(ex)[:60])
            sess, ck, kind = None, "", ""
        _p193.update(sess=sess, ck=ck, kind=kind, ts=time.time(), fail_ts=time.time())
        if kind == "l1":
            _p193["fail_n"] = 0
        else:
            _p193["fail_n"] += 1
            log("  >> 193 session=%r (n=%d)" % (kind, _p193["fail_n"]))

def _proxy193(path, query, method, body):
    """Forward to 193 using the current owned session. No inline login: when no
    session exists, refresh once (backoff-aware) and otherwise fall back to the
    local mirror so app polls stay instant."""
    sess, ck = _p193["sess"], _p193["ck"]
    if not ck:
        _p193_refresh()
        sess, ck = _p193["sess"], _p193["ck"]
    if not ck:
        log("  >> PROXY193 bail: no 193 session, local fallback")
        return 0, "", b"", []
    s = sess or _rq.Session(); s.verify = False
    url = _H193 + path + ("?" + query if query else "")
    H = {"Cookie": ck}
    if method == "POST" and body:
        # THE code we're after: the app's writer payloads, verbatim, before forwarding
        log("  >> [CODE] POST %s%s | body: %s" % (path, ("?" + query) if query else "",
                                                   body.decode(errors="replace")))
    try:
        r2 = s.post(url, data=body or b"", headers=H, timeout=25) if method == "POST" \
             else s.get(url, headers=H, timeout=25)
        bad = (r2.status_code == 403) or ("Bad request" in r2.text[:60])
        if bad and _p193["kind"] != "l1":
            # enc sid cannot unlock L1-gated endpoints while L1 is wedged; pass the
            # response through (public reads succeed; gated ones 403 and the caller
            # falls back locally) and let the watchdog upgrade when L1 recovers.
            log("  >> PROXY193 gated-403 on enc session, passing through (watchdog upgrades on L1 recovery)")
        try:
            sc = r2.headers.get_list("Set-Cookie") or []
        except Exception:
            sc = [r2.headers.get("Set-Cookie")] if r2.headers.get("Set-Cookie") else []
        log("  >> PROXY193 %s %s%s -> %d (%d bytes)" % (method, path, ("?" + query) if query else "", r2.status_code, len(r2.content)))
        return r2.status_code, r2.headers.get("Content-Type", "application/json"), r2.content, sc
    except Exception as ex:
        log("  >> PROXY193 FAIL %s %s%s: %s -> local fallback" % (method, path, ("?" + query) if query else "", str(ex)[:70]))
        return 0, "", b"", []

def make_response(path, query, method, body, client_ip=""):
    """Return (status, content_type, body_bytes) for the given request."""
    gws, gwmac = _seg_identity(client_ip)
    # 1) login_app.cgi?chk -> identity JSON (per-LAN identity)
    if path == "/login_app.cgi" and "chk" in query:
        idc = dict(IDENTITY); idc["gwsnum"] = gws
        log("  >> returning full identity JSON for ?chk (gwsnum=%s, client=%s)" % (gws, client_ip))
        return 200, "application/json", json.dumps(idc).encode(), None

    # 2) login_app.cgi?nonce -> nonce + RSA pubkey
    if path == "/login_app.cgi" and "nonce" in query:
        nonce = base64.b64encode(os.urandom(16)).decode()
        salt = base64.b64encode(os.urandom(16)).decode()
        randkey = base64.b64encode(os.urandom(16)).decode()
        resp = {"nonce": nonce, "salt": salt, "randomKey": randkey, "pubkey": _pub_pem}
        log("  >> returning nonce+pubkey (nonce=%s...)" % nonce[:8])
        return 200, "application/json", json.dumps(resp).encode(), None

    # 3) POST login_app.cgi (plain L1 login, app's shape) -> 193-shaped session ack
    if path == "/login_app.cgi" and method == "POST":
        body_str = body.decode(errors="replace")[:200] if body else "(empty)"
        log("  >> L1 login POST received, body head: %s" % body_str)
        return 200, "application/json", _login_body(client_ip).encode(), None

    # 4) get_devmap_cap_status -> LOCAL PC-identity stub (all-local PC-spoofed gateway).
    if "get_devmap_cap" in path:
        caps = json.loads(json.dumps(DEV_CAP_INFO))
        caps["devapp_cap_info"][0]["devGwSnum"] = gws
        caps["devapp_cap_info"][0]["devGwMac"] = gwmac
        log("  >> returning capabilities JSON (local PC-spoof stub, gwsnum=%s mac=%s)" % (gws, gwmac))
        return 200, "application/json", json.dumps(caps).encode(), None

    # 4b) DEVICE TABLE -> LOCAL stubs (PC identity). Writers captured under [CODE]
    #     and applied to the local table; reads resolve against it.
    if "device_name_status" in path:
        if "querymac" in query.lower():
            mac = ""
            for kv in query.split("&"):
                if kv.lower().startswith("macaddress="):
                    mac = kv.split("=", 1)[1]
            b = _dev_querymac_body(mac)
            log("  >> device_name_status queryMac %s -> %d entries (local)"
                % (mac, len(b["device_name_list"])))
            return 200, "application/json", json.dumps(b).encode(), None
        log("  >> device_name_status all -> local table (%d entries)" % len(DEVICE_TABLE))
        return 200, "application/json", json.dumps(_dev_all_body()).encode(), None
    if "device_name_app" in path and method == "POST" and (body or b"").strip():
        log("  >> [CODE] POST %s%s | body: %s" % (path, ("?" + query) if query else "",
                                                   (body or b"").decode(errors="replace")))
        ok = _dev_apply_writer(body)
        log("  >> device_name_app writer applied=%s (table now %d entries)" % (ok, len(DEVICE_TABLE)))
        return 200, "application/json", json.dumps({"result": 0, "reason": 0}).encode(), None
    # 4c) wlan_list / wlan_status -> LOCAL PC radio stub
    if "wlan_list" in path or "wlan_status" in path or "wifi_ssid" in path:
        log("  >> returning local wlan_list (PC radio)")
        return 200, "application/json", json.dumps(WLAN_LIST).encode(), None

    # 5) EVERYTHING ELSE -> LOCAL stubs (the all-local version that advanced
    # furthest). No live relay: every screen answers instantly from the local
    # 193-shaped stubs, so a downed 193 uplink can't wedge the flow. Every writer
    # POST body is still captured verbatim under [CODE] - that IS the code we want.
    if method == "POST" and (body or b"").strip():
        log("  >> [CODE] POST %s%s | body: %s" % (path, ("?" + query) if query else "",
                                                   body.decode(errors="replace")))
    if "whw_zerotouchonb" in path:
        if "whw_zerotouchonb_app" in path and method == "POST" and (body or b"").strip():
            log("  >> [CODE] POST %s%s | body: %s" % (path, ("?" + query) if query else "",
                                                       (body or b"").decode(errors="replace")))
            return 200, "application/json", json.dumps({"returnCode": 200, "result": 0, "reason": 0}).encode(), None
        if "gmode=get" in query or (method == "GET" and "poll" not in query and "start" not in query):
            log("  >> zerotouch status gmode=get -> local beacon list (%d)" % len(_ZT_BEACON_LIST))
            return 200, "application/json", json.dumps(ZT_BEACONLIST).encode(), None
        if "gmode=start" in query:
            _poll_state[0] = 0
            return 200, "application/json", json.dumps(ZT_START_ACK).encode(), None
        if "gmode=poll" in query:
            _poll_state[0] += 1
            return 200, "application/json", json.dumps(ZT_POLL_OK if _poll_state[0] >= 4 else ZT_POLL_1).encode(), None
        return 200, "application/json", json.dumps({"result": 0, "reason": 0}).encode(), None
    if "whw_beacon_mode" in path:
        if "getWorkMode" in query:
            return 200, "application/json", json.dumps({"result": 0, "reason": 0, "workMode": "AP_Bridge"}).encode(), None
        return 200, "application/json", json.dumps({"result": 0, "reason": 0}).encode(), None
    if "whw_gatewayrdy" in path:
        return 200, "application/json", json.dumps(GW_RDY).encode(), None
    if "wan_internet_status" in path:
        return 200, "application/json", json.dumps(WAN_UP).encode(), None
    if "whw_onboarding_app" in path:
        return 200, "application/json", json.dumps(ONB_APP).encode(), None
    if "whw_onboarding_status" in path:
        return 200, "application/json", json.dumps(ONB_STATUS).encode(), None
    # LOCATION = country + room.
    # COUNTRY: served LOCALLY. 193's real wlcountrycodelist response is
    # {"wl_country_code_list_geterror":1} - the app assigns the response object
    # straight into wlCountryTableList (chunk-ZTUP5JXS mapResponse), so that key
    # yields an EMPTY table -> empty radioCountryList -> broken location screen.
    # Our local table carries the exact keys the app reads (country_name,
    # country_id, cc_idx, reboot_req) and 'sg' matches getcfgwlcc's currcfg.
    # ROOM: device_name_status?gmode=all is proxied (section 4b) so the room list
    # comes from 193's real HostAlias values.
    if "wlcountrycode" in path or "wlcountycode" in path:
        if "wlcountrycodelist" in query:
            log("  >> country list served from LOCAL table (193 returns geterror:1)")
            return 200, "application/json", json.dumps(WLCC_LIST).encode(), None
        log("  >> current country served LOCAL (sg)")
        return 200, "application/json", json.dumps(WLCC_CURRENT).encode(), None
    if "service_function" in path or "reboot_root" in path or "reboot_app" in path or "factory_reset" in path:
        return 200, "application/json", json.dumps(RESET_ACK).encode(), None
    if path in ("/", ""):
        return 200, "text/html", WEB_INDEX.encode(), None
    if not path.endswith(".cgi"):
        if path.endswith(".js"):
            return 200, "application/javascript", b"// stub\n", None
        if path.endswith(".css"):
            return 200, "text/css", b"", None
        if path.endswith((".png", ".jpg", ".gif", ".svg", ".ico")):
            return 200, "image/png", b"", None
    # 5b) LIVE relay to real 193 - ONLY when armed (RUN_193_SESSION). In the
    #     PC-spoofed-gateway phase the relay stays off: every read is answered
    #     locally and writers are captured under [CODE]; the app talks to real
    #     193 directly over Jim's LAN, not through this PC.
    if RUN_193_SESSION:
        st, ct, bdy, sc = _proxy193(path, query, method, body)
        if st != 0:
            return st, ct, bdy, sc
    return 200, "application/json", json.dumps({"result": 0, "reason": 0}).encode(), None

class L1Handler(http.server.BaseHTTPRequestHandler):
    def _handle(self, method):
        parsed = self.path.split("?", 1)
        path = parsed[0]
        query = parsed[1] if len(parsed) > 1 else ""
        body = b""
        cl = int(self.headers.get("Content-Length", 0))
        if cl:
            body = self.rfile.read(cl)
        log("%s %s %s | port=%s | UA: %s" % (method, self.path, self.client_address[0],
                                              self.server.server_address[1],
                                              self.headers.get("User-Agent", "?")[:80]))
        # Log key headers
        for h in ("Cookie", "Content-Type", "X-CSRFToken", "Authorization"):
            if self.headers.get(h):
                log("  hdr %s: %s" % (h, self.headers[h][:120]))

        status, ct, resp_body, sc = make_response(path, query, method, body, self.client_address[0])
        self.send_response(status)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(resp_body)))
        # relay 193's session cookies through the proxy so app sessions stick
        for c in (sc or []):
            self.send_header("Set-Cookie", c)
        self.end_headers()
        self.wfile.write(resp_body)
        log("  << %d sent (%d bytes)" % (status, len(resp_body)))

    do_GET = lambda self: self._handle("GET")
    do_POST = lambda self: self._handle("POST")
    do_PUT = lambda self: self._handle("PUT")
    do_DELETE = lambda self: self._handle("DELETE")

    def log_message(self, fmt, *args):
        pass  # suppress default stderr logging


class ReuseHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


# --- TLS for 443 so the app's HTTPS handshake to the PC beacon succeeds ---
import ssl as _ssl
_tls_ctx = None
try:
    from cryptography import x509 as _x509
    from cryptography.x509.oid import NameOID as _NO
    from cryptography.hazmat.primitives import hashes as _h, serialization as _ser
    from cryptography.hazmat.primitives.asymmetric import rsa as _rsa
    _k = _rsa.generate_private_key(public_exponent=65537, key_size=2048)
    _nm = _x509.Name([_x509.NameAttribute(_NO.COMMON_NAME, "nokiabeacon")])
    _cert = (_x509.CertificateBuilder().subject_name(_nm).issuer_name(_nm)
             .public_key(_k.public_key()).serial_number(_x509.random_serial_number())
             .not_valid_before(datetime.datetime.utcnow() - datetime.timedelta(days=1))
             .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=3650))
             .sign(_k, _h.SHA256()))
    _cd = os.path.join(os.getcwd(), "beacon_cert.pem")
    _kd = os.path.join(os.getcwd(), "beacon_key.pem")
    open(_cd, "wb").write(_cert.public_bytes(_ser.Encoding.PEM))
    open(_kd, "wb").write(_k.private_bytes(_ser.Encoding.PEM,
        _ser.PrivateFormat.TraditionalOpenSSL, _ser.NoEncryption()))
    _tls_ctx = _ssl.SSLContext(_ssl.PROTOCOL_TLS_SERVER)
    _tls_ctx.load_cert_chain(_cd, _kd)
    log("TLS context ready (self-signed) for 443")
except Exception as _e:
    log("TLS ctx build FAILED: %s" % str(_e)[:100])


def serve(port):
    srv = ReuseHTTPServer(("0.0.0.0", port), L1Handler)
    if port == 443 and _tls_ctx is not None:
        try:
            srv.socket = _tls_ctx.wrap_socket(srv.socket, server_side=True)
            log("L1 beacon listening on 0.0.0.0:%d (TLS)" % port)
        except Exception as _e:
            log("443 TLS wrap failed (%s) - serving plain" % str(_e)[:80])
    else:
        log("L1 beacon listening on 0.0.0.0:%d" % port)
    srv.serve_forever()


for port in (80, 443, 8099):
    t = threading.Thread(target=serve, args=(port,), daemon=True)
    t.start()

def _bg_193_watchdog():
    """Own the 193 session on a cadence: while it's not a full L1 (sid+lsid)
    session, force a refresh every 25s so the beacon auto-upgrades the moment
    193's L1 login unsticks - no per-request login storm in the meantime."""
    while True:
        time.sleep(30)
        try:
            if _p193["kind"] != "l1":
                log("  >> watchdog: 193 session is %r, attempting L1 recovery" % _p193["kind"])
                _p193_refresh(force=True)
        except Exception as ex:
            log("  >> watchdog fail: %s" % str(ex)[:60])

# The beacon is now ALL-LOCAL stubs (no relay to 193), so the session + its
# watchdog are unused. Keep the watchdog OFF to stop pointless login churn
# against 193 (its single-session login would also kick out any real browser
# the user has open on 193). Set RUN_193_SESSION=True to re-arm it + the relay.
RUN_193_SESSION = False   # all-local: PC IS the gateway now (S9 talks to real 193 directly, PC serves the new-node CGI set)
if RUN_193_SESSION:
    threading.Thread(target=_bg_193_watchdog, daemon=True).start()

log("L1 beacon server started (80/443/8099); PC-SPOOFED GATEWAY ALCLB2PC0001 / NOKIA-PC01, all-local, writers captured under [CODE]")
log("WAITING FOR APP REQUESTS...")
try:
    while True:
        time.sleep(60)
except KeyboardInterrupt:
    log("L1 beacon server stopped")



