import requests, warnings, re
warnings.filterwarnings('ignore')
import nokia_beacon2 as nb
b = nb.Beacon2('192.168.8.193', 'admin', '__NOKIA_UI_PASS__')
d = b.login()
s = b.s; s.verify = False
ck = 'sid=' + d['sid']
for path in ['wlan_list_app.cgi', 'whw_zerotouchonb_status_app.cgi?gmode=get']:
    try:
        r = s.get('https://192.168.8.193/' + path, headers={'Cookie': ck}, timeout=15)
        body = r.text
        print(path, '->', r.status_code, len(body), 'B')
        for m in re.findall(r'"SSID"\s*:\s*"([^"]*)"', body)[:5]:
            print('   ssid:', m)
        for m in re.findall(r'"serialNo"\s*:\s*"([^"]*)"', body)[:5]:
            print('   beacon:', m)
    except Exception as e:
        print(path, 'ERR', str(e)[:60])

