"""Capture 193's real CGI responses THROUGH the beacon (its owned session),
so no competing 193 logins churn the single session slot. Saves snap193.json
(endpoint -> {status, body}) used as the beacon's local stub source.
Run only while the beacon's 193 session is minted (check the log first)."""
import json, urllib.request, sys

BASE = "http://127.0.0.1"
ENDPOINTS = {
    "caps":        "/get_devmap_cap_status_app.cgi",
    "dev_all":     "/device_name_status_app.cgi?gmode=all",
    "dev_qmac":    "/device_name_status_app.cgi?gmode=queryMac&macaddress=MAC_17",
    "wlan":        "/wlan_list_app.cgi",
    "gwrdy":       "/whw_gatewayrdy_status_app.cgi",
    "ccfg":        "/whw_wlcountrycode_status_app.cgi?gmode=getcfgwlcc",
    "clist":       "/whw_wlcountrycode_status_app.cgi?gmode=wlcountrycodelist",
    "onb":         "/whw_onboarding_status_app.cgi",
    "beaconmode":  "/whw_beacon_mode_app.cgi?gmode=get",
    "wan":         "/whw_wan_internet_status_app.cgi",
    "zt_get":      "/whw_zerotouchonb_status_app.cgi?gmode=get",
}

snap = {}
ok = True
for key, path in ENDPOINTS.items():
    try:
        r = urllib.request.urlopen(BASE + path, timeout=45)
        body = r.read().decode(errors="replace")
        snap[key] = {"status": r.status, "body": body}
        # Heuristic: confirm it's 193's REAL data, not a local stub fallback
        real_markers = {"caps": "ALCLB2B28282", "dev_all": "MAC_17",
                        "wlan": "NOKIA-8261", "zt_get": "ALCLB2B28282"}
        m = real_markers.get(key)
        tag = "REAL" if (m is None or m in body) else "!!LOCAL-FALLBACK?!!"
        if m is not None and m not in body:
            ok = False
        print("%-11s %-60s %d bytes  %s" % (key, path[:56], len(body), tag))
    except Exception as ex:
        print("%-11s FAIL %s" % (key, str(ex)[:60]))
        ok = False
        snap[key] = {"status": 0, "body": ""}

with open("snap193.json", "w") as f:
    json.dump(snap, f)
print("wrote snap193.json, all-real =", ok)

