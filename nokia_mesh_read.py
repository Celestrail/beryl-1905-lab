"""Read-only: full mesh registration record on the beacon root (authorized mesh CGIs)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nokia_beacon2 import Beacon2  # noqa: E402

b = Beacon2('192.168.8.193', 'admin', os.environ.get('NOKIA_PASS', '__NOKIA_UI_PASS__'))
b.login()
if not b.sid:
    print('login failed')
    sys.exit(1)

READS = [
    'mesh_status_web_app.cgi',
    'mesh_status_web_app.cgi?get_mesh',
    'mesh_status_web_app.cgi?glb',
    'device_home_network_status_web_app.cgi?glb',
    'dashboard_ntwtopo_status_web_app.cgi?glb',
]
out = {}
for ep in READS:
    try:
        d = b.get(ep)
        out[ep] = d
        txt = json.dumps(d, ensure_ascii=False)
        print('=== %s : %d bytes' % (ep, len(txt)))
        print(txt[:3000])
    except Exception as exc:  # noqa: BLE001
        print('=== %s ERROR %s' % (ep, exc))
    print('')

with open(os.path.join('out', 'mesh_records.json'), 'w', encoding='utf-8') as fh:
    json.dump(out, fh, indent=1, ensure_ascii=False)
print('saved -> out/mesh_records.json')

