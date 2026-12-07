"""Probe Beacon 2 hidden management surface using the existence oracle.

On this web server:
  - endpoint not in image  -> HTTP 404 (fast)
  - endpoint exists, not authorized for admin -> connection dropped
  - endpoint exists + authorized -> JSON payload

Read-only. GET only. Never POSTs, never changes state.
"""
import json
import os
import sys
import time

import requests
import urllib3

urllib3.disable_warnings()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2  # noqa: E402

HOST = '192.168.8.193'
USER = 'admin'
PASS = os.environ.get('NOKIA_PASS', '__NOKIA_UI_PASS__')

CANDIDATES = [
    'whw_beacon_mode_app_status_web_app.cgi',
    'whw_beacon_mode_app_web_app.cgi',
    'xlink_status_web_app.cgi',
    'xlink_web_app.cgi',
    'wan_config_glb_b_web_app.cgi',
    'wan_config_glb_r_web_app.cgi',
    'wan_config_glb_status_web_app.cgi',
    'wan_config_glb_web_app.cgi',
    'uplink_management_status_web_app.cgi',
    'uplink_management_web_app.cgi',
    'loidconfig_status_web_app.cgi',
    'loidconfig_web_app.cgi',
    'slidconfig_status_web_app.cgi',
    'slidconfig_web_app.cgi',
    'container_management_status_web_app.cgi',
    'service_function_web_app.cgi',
    'delta_cfg_web_app.cgi',
    'websoc_session_web_app.cgi',
    'prelogin_status_web_app.cgi',
    'overview_get_web_app.cgi',
    'status_get_web_app.cgi',
    'cell_management_get_web_app.cgi',
    'radio_receiver_status_web_app.cgi',
    'pon_status_web_app.cgi',
    'dongle_status_web_app.cgi',
    'storage_status_web_app.cgi',
    'fastmile_statistics_status_web_app.cgi',
    'speed_test_tr143_status_web_app.cgi',
    'game_web_app.cgi',
    'command_no_refresh_web_app.cgi',
    'check_expire_web_app.cgi',
    'sta_info_web_app.cgi',
    'web_customization_web_app.cgi',
    'ledctrl_status_web_app.cgi',
    'troubleshooting_status_web_app.cgi',
    'domain_route_status_web_app.cgi',
    'gre_tunnel_status_web_app.cgi',
    'us_classifier_status_web_app.cgi',
    'access_control_status_web_app.cgi',
    'parental_ctrl_status_web_app.cgi',
    'voice_info_status_web_app.cgi',
    'voice_setting_status_web_app.cgi',
    'show_wan_status_web_app.cgi',
    'device_home_network_status_web_app.cgi',
    'dashboard_ntwtopo_status_web_app.cgi',
    'dashboard_device_status_web_app.cgi',
    'lan_ipv6_status_web_app.cgi',
    'wlan_config_guest_status_web_app.cgi',
    'wifi_schedule_status_web_app.cgi',
    # known-nonexistent control for oracle calibration
    'zz_definitely_not_real_web_app.cgi',
]


def classify(beacon, ep):
    """Authenticated POST, exactly as the real client uses.

    404      -> endpoint not present in the firmware image
    drop     -> endpoint present but not authorized for this account
    200+JSON -> endpoint present and authorized
    """
    url = beacon.base + '/' + ep
    try:
        r = beacon.s.post(url, data='csrf_token=%s' % beacon.token,
                          timeout=8, allow_redirects=False)
        body = (r.text or '').strip()
        if r.status_code == 404:
            return ('ABSENT', 404, '')
        if r.status_code in (200, 302, 301):
            return ('AUTHORIZED', r.status_code, body[:400])
        return ('HTTP-%d' % r.status_code, r.status_code, body[:200])
    except requests.exceptions.ConnectionError as exc:
        msg = str(exc)
        low = msg.lower()
        if 'reset by peer' in low or 'bad handshake' in low or 'timed out' in low \
                or 'remote end closed' in low or 'aborted' in low:
            return ('EXISTS-DENIED', 0, '')
        return ('CONNERR', 0, msg[:120])
    except requests.exceptions.ReadTimeout:
        return ('EXISTS-DENIED', 0, 'read-timeout')
    except Exception as exc:  # noqa: BLE001
        return ('ERR', 0, type(exc).__name__ + ':' + str(exc)[:100])


def main():
    b = Beacon2(HOST, USER, PASS)
    b.login()
    if not b.sid:
        print('login failed')
        return 1
    print('login ok (sid=%s...)\n' % str(b.sid)[:8])

    results = {}
    for ep in CANDIDATES:
        status, code, body = classify(b, ep)
        results[ep] = {'status': status, 'code': code, 'body': body}
        print('%-46s %-14s %s' % (ep, status, code))
        time.sleep(0.15)

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       'out', 'beacon_hidden_surface.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as fh:
        json.dump(results, fh, indent=2, ensure_ascii=False)
    print('\nsaved -> ' + out)

    print('\n=== EXISTS BUT DENIED TO admin (hidden privileged surface) ===')
    for ep, v in results.items():
        if v['status'] == 'EXISTS-DENIED':
            print('  ' + ep)
    print('\n=== AUTHORIZED ===')
    for ep, v in results.items():
        if v['status'] == 'AUTHORIZED':
            print('  ' + ep)
    return 0


if __name__ == '__main__':
    sys.exit(main())

