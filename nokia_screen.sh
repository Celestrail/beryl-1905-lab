#!/system/bin/sh
# Flutter-tolerant UI dump + root-detect log evidence
logcat -c
sleep 1
am start -n com.nokia.wifi/.MainActivity >/dev/null 2>&1
sleep 8
uiautomator dump --compressed /sdcard/wd2.xml 2>&1 | tail -2
echo "=== clickable/text nodes ==="
python3 -c "
import re
x=open('/sdcard/wd2.xml',encoding='utf-8',errors='replace').read() if __import__('os').path.exists('/sdcard/wd2.xml') else ''
print('dump bytes:',len(x))
for m in re.finditer(r'<node[^>]*?/>',x):
    t=re.search(r'text=\"([^\"]*)\"',m.group(0))
    r=re.search(r'resource-id=\"([^\"]*)\"',m.group(0))
    c=re.search(r'clickable=\"([a-z]+)\"',m.group(0))
    b=re.search(r'bounds=\"([^\"]*)\"',m.group(0))
    if t and t.group(1).strip():
        print(' [%s] %-40s %s' % ((c.group(1) if c else '?'), (r.group(1) if r else '')[:40], t.group(1)[:70]))
" 2>/dev/null || echo "python3 absent - dumping raw tail"
echo "=== logcat: root/detect/su lines from nokia ==="
logcat -d 2>/dev/null | grep -iE "nokia|root|detect|magisk|su binary" | grep -iv "android.permission" | head -25
echo DONE
