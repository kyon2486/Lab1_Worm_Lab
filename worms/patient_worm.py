import socket
import sys
import time
import json
import urllib.request

PORT      = 9000
TARGET_IP = "10.0.0.4"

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
    while True:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1)
            s.connect((TARGET_IP, PORT))
            s.sendall(payload)
            s.close()
            report(collector, node_id, TARGET_IP)
            break
        except (socket.timeout, ConnectionRefusedError, OSError):
            time.sleep(3)

if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
