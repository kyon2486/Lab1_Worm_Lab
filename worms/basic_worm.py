import socket
import sys
import time
import json
import urllib.request

PORT = 9000

def report(collector, event):
    if not collector:
        return
    try:
        body = json.dumps(event).encode()
        req = urllib.request.Request(
            f"{collector}/event",
            data=body,
            headers={"Content-Type": "application/json"}
        )
        urllib.request.urlopen(req, timeout=1)
    except Exception:
        pass

def run(subnet, node_id, collector):
    print(f"[{node_id}] scanning {subnet}.0/24", flush=True)
    payload = f"INFECT:{node_id}".encode()
    for host in range(1, 255):
        target = f"{subnet}.{host}"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.3)
            s.connect((target, PORT))
            s.sendall(payload)
            s.close()
            print(f"[{node_id}] infected {target}", flush=True)
            report(collector, {
                "type": "infected",
                "node": target,
                "source": node_id,
                "timestamp": time.time()
            })
            time.sleep(2)
        except (socket.timeout, ConnectionRefusedError, OSError):
            pass

if __name__ == "__main__":
    subnet    = sys.argv[1]
    node_id   = sys.argv[2]
    collector = sys.argv[3] if len(sys.argv) > 3 else ""
    run(subnet, node_id, collector)
