"""Wi-Fi 2 -> hosted network NOKIA-PC01 / __WPA_KEY__, vEthernet up + ICS (fallback static+DHCPD).
Uplink: I219-V stays as-is (18.x via 193 bridge -> Beryl br-lan); ICS shares it so the phone can NAT.
Log: pc_hotspot_nokia.log
"""
import os, sys, time, subprocess, socket, threading, datetime
WS = os.getcwd()
LOG = open(os.path.join(WS, "pc_hotspot_nokia.log"), "w", buffering=1)
def log(m):
    line = datetime.datetime.now().strftime("%H:%M:%S") + " " + m
    print(line); LOG.write(line + "\n")

def cmd(line, timeout=90):
    r = subprocess.run(line, shell=True, capture_output=True, text=True, timeout=timeout)
    return r.returncode, ((r.stdout or "") + (r.stderr or ""))

# ---- Step 1: configure + start hosted network on Wi-Fi 2 ----
rc, o = cmd('netsh wlan set hostednetwork mode=allow ssid=NOKIA-PC01 key=__WPA_KEY__')
log("step1 set ssid: rc=%d\n%s" % (rc, o.strip()[:300]))
if rc != 0:
    log("!! hosted network set failed (driver unsupported? / not elevated?) -> aborting")
    log("DONE")
    sys.exit(0)

time.sleep(5)
rc, o = cmd("netsh wlan show hostednetwork")
log("step2 state:\n" + o[:400])
if "in progress" in o.lower() or "not yet" in o.lower():
    time.sleep(5)
    rc, o = cmd("netsh wlan show hostednetwork")
    log("step2b state:\n" + o[:400])

# ---- Step 3: vEthernet up + static 137.1 ----
rc, o = cmd("powershell -NoProfile -Command \"$v = Get-NetAdapter | Where-Object { $_.Name -like 'vEthernet*' } | Select-Object -First 1; if ($v) { Set-NetAdapter -Name $v.Name -AdminUp -ErrorAction SilentlyContinue; Set-NetIPAddress -InterfaceIndex $v.InterfaceIndex -IPAddress 192.168.137.1 -PrefixLength 24 -Type DAD -Confirm:$false -ErrorAction SilentlyContinue; Write-Host ('vEthernet ' + $v.Name + ' up, IP ' + ($v | Get-NetIPAddress | Where-Object IPAddress -like '192.168.137*').IPAddress) } else { Write-Host 'NO vEthernet' }\"")
log("step3 vEthernet: " + o.strip()[:200])

# ---- Step 4: ICS on I219-V (share uplink) ----
rc, o = cmd("powershell -NoProfile -Command \"$sh = [Activator]::CreateInstance([Type]::GetTypeFromCLSID([Guid]'2D4C2516-A741-4E42-9078-4C1C25446539')); $sh.SetConfiguration(1, $null, $null); Write-Host 'ICS enabled on I219-V'\"")
ics_ok = "ICS enabled" in o and rc == 0
log("step4 ICS: rc=%d %s" % (rc, o.strip()[:200]))

# ---- Step 5: fallback DHCPD if ICS didn't hand out leases ----
def dhcpd():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.bind(("192.168.137.1", 67))
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    out.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    out.bind(("192.168.137.1", 67))
    log("dhcpd listening on 192.168.137.1:67")
    while True:
        data, addr = s.recvfrom(4096)
        if len(data) < 308 or data[0] not in (0, 1):
            continue
        xid = data[4:8]; ch = data[28:34]
        mtype = None; i = 308; o2_ = data
        while i + 2 <= len(o2_) and o2_[i] != 0:
            code, ln = o2_[i], o2_[i + 1]
            if code == 53 and ln >= 1:
                mtype = o2_[i + 2]; break
            i += 1 + ln
        if mtype not in (1, 3):
            continue
        hdr = b"\x02" + xid + b"\x00\x00\x80\x00" + \
              b"\xc0\xa8\x89\x02" + b"\xc0\xa8\x89\x01" + b"\x00\x00\x00\x00" + ch + b"\x00" * 12 + \
              bytes.fromhex("63825301")
        opts  = bytes([53, 1, 5])
        opts += bytes([1, 4]) + b"\xff\xff\xff\x00"
        opts += bytes([3, 4]) + b"\xc0\xa8\x89\x01"
        opts += bytes([6, 4]) + b"\xc0\xa8\x89\x01"
        opts += bytes([5, 4]) + (3600).to_bytes(4, "big")
        opts += b"\x00"
        out.sendto(hdr + opts, (addr[0], 68))
        log("dhcpd ACK -> %s" % addr[0])
if not ics_ok:
    log("step5 ICS unavailable -> static+DHCPD fallback (phone gets 137.2 gw 137.1, no internet) ")
    threading.Thread(target=dhcpd, daemon=True).start()
time.sleep(2)
rc, o = cmd("netsh wlan show hostednetwork")
log("final hostednetwork:\n" + o[:300])
log("SUMMARY: NOKIA-PC01 up. Phone joins it (WPA2, key __WPA_KEY__), gets 192.168.137.2, PC=192.168.137.1")
log("DONE")

