"""Reachability + top-port scan for the two Nokia beacons."""
import socket, subprocess, sys, concurrent.futures

TARGETS = ["192.168.8.193", "192.168.8.195"]
PORTS = [21, 22, 23, 53, 80, 443, 444, 8080, 8099, 8443, 8883, 1900, 32400, 5060, 7547, 8081, 8088, 9000, 3000, 5000, 5353, 10000]

def ping(ip):
    try:
        out = subprocess.run(["ping", "-n", "2", "-w", "1500", ip],
                             capture_output=True, text=True, timeout=12)
        return "ttl=" in out.stdout.lower() or "TTL=" in out.stdout
    except Exception:
        return False

def check(ip, port):
    s = socket.socket()
    s.settimeout(1.2)
    try:
        s.connect((ip, port))
        return port, True
    except Exception:
        return port, False
    finally:
        s.close()

for ip in TARGETS:
    print("== %s ==" % ip)
    print("   ping: %s" % ("alive" if ping(ip) else "NO RESPONSE"))
    open_ports = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as ex:
        for port, ok in ex.map(lambda p: check(ip, p), PORTS):
            if ok:
                open_ports.append(port)
    print("   open ports: %s" % (open_ports or "none of the tested"))
    print()
