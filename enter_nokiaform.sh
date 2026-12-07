#!/system/sh
APP=$(ps -A | awk '$NF=="com.nokia.wifi"{print $2}' | head -1)
logcat -c
uiautomator dump /sdcard/uf.xml >/dev/null 2>&1
sr=$(grep -oE 'resource-id="serialNumberID"[^>]*' /sdcard/uf.xml | grep -oE '\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]' | head -1)
mb=$(grep -oiE 'resource-id="[^"]*mac[^"]*"[^>]*' /sdcard/uf.xml | grep -oE '\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]' | head -1)
eb=$(grep -oE 'text="Enter"[^>]*' /sdcard/uf.xml | grep -oE '\[[0-9]+,[0-9]+\]\[[0-9]+,[0-9]+\]' | head -1)
echo "serial=$sr mac=$mb enter=$eb"
sc1=$(echo $sr | cut -d'[,]\[' -f1); sc2=$(echo $sr | cut -d'[,]\[' -f2); sc3=$(echo $sr | cut -d'[,]\[' -f3); sc4=$(echo $sr | cut -d'[,]\[' -f4)
mm1=$(echo $mb | cut -d'[,]\[' -f1); mm2=$(echo $mb | cut -d'[,]\[' -f2); mm3=$(echo $mb | cut -d'[,]\[' -f3); mm4=$(echo $mb | cut -d'[,]\[' -f4)
# serial = ALCLB2PC0001 (Nokia format)
input tap $(( (sc1+sc3)/2 )) $(( (sc2+sc4)/2 )); sleep 1; input text ALCLB2PC0001
# mac = MAC_22 (the PC beacon's mac)
input tap $(( (mm1+mm3)/2 )) $(( (mm2+mm4)/2 )); sleep 1; input text MAC_22
input keyevent 4; sleep 1
eb1=$(echo $eb | cut -d'[,]\[' -f1); eb2=$(echo $eb | cut -d'[,]\[' -f2); eb3=$(echo $eb | cut -d'[,]\[' -f3); eb4=$(echo $eb | cut -d'[,]\[' -f4)
echo "== tapping Enter =="
input tap $(( (eb1+eb3)/2 )) $(( (eb2+eb4)/2 ))
sleep 30
echo "== screen after Enter =="
uiautomator dump /sdcard/ua.xml >/dev/null 2>&1
grep -oE 'text="[^"]+"|content-desc="[^"]+"' /sdcard/ua.xml | sort -u | head -25
echo "== app logcat (cgi/host/gateway/error) =="
logcat -d --pid="$APP" 2>/dev/null | grep -aiE 'cgi|403|401|Host could|s_gateway|gwsnum|ALCLB2|PC0001|24:1e|beacon|Connect to|error|fail|AddBeacon|onboard' | tail -40
( exec -a su /sbin/magisk -c 'screencap -p /sdcard/nokform.png; echo cap-done' )

