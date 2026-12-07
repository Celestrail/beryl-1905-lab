"""Read-only: exact work-mode state via the ?getWorkMode form, plus mode enumeration search."""
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2  # noqa: E402

b = Beacon2('192.168.8.193', 'admin', os.environ.get('NOKIA_PASS', '__NOKIA_UI_PASS__'))
b.login()
if not b.sid:
    print('login failed')
    sys.exit(1)

READS = [
    'whw_beacon_mode_app_status_web_app.cgi?getWorkMode',
    'whw_beacon_mode_app_status_web_app.cgi?get',
    'wan_config_glb_b_web_app.cgi?config',
    'wan_config_glb_r_web_app.cgi?config',
    'wan_config_glb_web_app.cgi?config',
]
for ep in READS:
    try:
        d = b.get(ep)
        print('=== %s' % ep)
        print(json.dumps(d, ensure_ascii=False)[:1200])
    except Exception as exc:  # noqa: BLE001
        print('=== %s ERROR %s' % (ep, exc))
    print('')

# raw GET variant on the status cgi (bundle uses w$.GET for get_bridgemode_info)
url = b.base + '/whw_beacon_mode_app_status_web_app.cgi?getWorkMode'
r = requests.get(url, cookies=b.s.cookies, verify=False, timeout=10)
print('raw GET ?getWorkMode -> %d :: %s' % (r.status_code, (r.text or '')[:600]))

