import socket
import sys
import time
import random
import json
import urllib.request

PORTS = [9000, 8080, 22, 80, 443]

def report(collector, node_id, target):
    if not collector:
        return
    try:
        body = json.dumps({"type": "infected", "node": target,
                           "source": node_id, "timestamp": time.time()}).encode()
        urllib.request.urlopen(urllib.request.Request(
            f"{collector}/event", data=body,
            headers={"Content-Type": "application/json"}), timeout=1)
    except Exception:
        pass

def run(subnet, node_id, collector):
    payload = f"INFECT:{node_id}".encode()
    targets = list(range(1, 20))
    random.shuffle(targets)
    for host in targets:
        target = f"{subnet}.{host}"
        for port in PORTS:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.3)
                s.connect((target, port))
                if port == 9000:
                    s.sendall(payload)
                    report(collector, node_id, target)
                s.close()
                time.sleep(0.2)
            except (socket.timeout, ConnectionRefusedError, OSError):
                pass

if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
