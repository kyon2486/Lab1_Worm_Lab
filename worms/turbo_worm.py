import socket
import sys
import time
import random
import json
import urllib.request
import threading

PORT    = 9000
THREADS = 10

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

def try_infect(target, payload, node_id, collector):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.2)
        s.connect((target, PORT))
        s.sendall(payload)
        s.close()
        report(collector, node_id, target)
    except (socket.timeout, ConnectionRefusedError, OSError):
        pass

def run(subnet, node_id, collector):
    payload = f"INFECT:{node_id}".encode()
    targets = list(range(1, 20))
    random.shuffle(targets)
    threads = []
    for host in targets:
        t = threading.Thread(target=try_infect,
                             args=(f"{subnet}.{host}", payload, node_id, collector),
                             daemon=True)
        t.start()
        threads.append(t)
        if len(threads) >= THREADS:
            for th in threads:
                th.join()
            threads = []
    for t in threads:
        t.join()

if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
