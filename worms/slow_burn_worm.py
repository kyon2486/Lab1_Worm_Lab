import socket
import sys
import time
import random
import json
import urllib.request

PORT   = 9000
FANOUT = 2
DELAY  = 8.0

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
    infected_count = 0
    for host in targets:
        if infected_count >= FANOUT:
            break
        target = f"{subnet}.{host}"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.3)
            s.connect((target, PORT))
            s.sendall(payload)
            s.close()
            report(collector, node_id, target)
            infected_count += 1
            time.sleep(DELAY)
        except (socket.timeout, ConnectionRefusedError, OSError):
            pass

if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
