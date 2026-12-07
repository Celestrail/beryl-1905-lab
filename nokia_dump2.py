"""Dump full payloads of newly-discovered authorized Beacon 2 endpoints (read-only)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2  # noqa: E402

HOST = '192.168.8.193'
b = Beacon2(HOST, 'admin', os.environ.get('NOKIA_PASS', '__NOKIA_UI_PASS__'))
b.login()
if not b.sid:
    print('login failed')
    sys.exit(1)

TARGETS = [
    ('beacon_mode_status', 'whw_beacon_mode_app_status_web_app.cgi', ''),
    ('beacon_mode_app', 'whw_beacon_mode_app_web_app.cgi', ''),
    ('wan_config_glb_status', 'wan_config_glb_status_web_app.cgi', ''),
    ('wan_config_glb_b', 'wan_config_glb_b_web_app.cgi', ''),
    ('wan_config_glb_r', 'wan_config_glb_r_web_app.cgi', ''),
    ('container_mgmt_status', 'container_management_status_web_app.cgi', ''),
    ('ntwtopo', 'dashboard_ntwtopo_status_web_app.cgi', ''),
    ('home_network', 'device_home_network_status_web_app.cgi', ''),
    ('radio_receiver', 'radio_receiver_status_web_app.cgi', ''),
    ('websoc_session', 'websoc_session_web_app.cgi', ''),
    ('delta_cfg', 'delta_cfg_web_app.cgi', ''),
    ('command_no_refresh', 'command_no_refresh_web_app.cgi', ''),
    ('ledctrl_status', 'ledctrl_status_web_app.cgi', ''),
    ('check_expire', 'check_expire_web_app.cgi', ''),
    ('web_customization', 'web_customization_web_app.cgi', ''),
    ('us_classifier_status', 'us_classifier_status_web_app.cgi', ''),
    ('domain_route_status', 'domain_route_status_web_app.cgi', ''),
    ('troubleshooting_status', 'troubleshooting_status_web_app.cgi', ''),
]

out = {}
for name, ep, extra in TARGETS:
    try:
        d = b.get(ep + extra)
        out[name] = d
        txt = json.dumps(d, ensure_ascii=False)
        print('=== %s (%s) : %d bytes' % (name, ep, len(txt)))
        print(txt[:1800])
    except Exception as exc:  # noqa: BLE001
        out[name] = {'_err': str(exc)}
        print('=== %s ERROR: %s' % (name, exc))
    print('')

path = os.path.join('out', 'beacon_hidden_payloads.json')
os.makedirs('out', exist_ok=True)
with open(path, 'w', encoding='utf-8') as fh:
    json.dump(out, fh, indent=1, ensure_ascii=False)
print('saved -> ' + path)

