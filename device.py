import socket
import time
import threading
import os
import json
import urllib.request

PORT = 9000
COLLECTOR = os.environ.get("COLLECTOR_URL", "")
NODE_ID = socket.gethostname()

infected = False

def report(event):
    if not COLLECTOR:
        return
    try:
        body = json.dumps(event).encode()
        req = urllib.request.Request(
            f"{COLLECTOR}/event",
            data=body,
            headers={"Content-Type": "application/json"}
        )
        urllib.request.urlopen(req, timeout=1)
    except Exception:
        pass

def get_subnet():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    finally:
        s.close()
    parts = ip.split(".")
    return f"{parts[0]}.{parts[1]}.{parts[2]}"

def scan_and_infect(subnet):
    payload = f"INFECT:{NODE_ID}".encode()
    print(f"[agent] scanning {subnet}.0/24", flush=True)
    for host in range(1, 255):
        target = f"{subnet}.{host}"
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.3)
            s.connect((target, PORT))
            s.sendall(payload)
            s.close()
            print(f"[agent] sent INFECT to {target}", flush=True)
            time.sleep(0.5)
        except (socket.timeout, ConnectionRefusedError, OSError):
            pass

def handle_connection(conn, addr):
    global infected
    data = conn.recv(1024).strip()
    conn.close()
    if data.startswith(b"INFECT:") and not infected:
        infected = True
        source_name = data[7:].decode().strip()
        print(f"[listener] *** INFECTED by {source_name} ***", flush=True)
        report({
            "type": "infected",
            "node": NODE_ID,
            "source": source_name,
            "timestamp": time.time()
        })
        subnet = get_subnet()
        t = threading.Thread(target=scan_and_infect, args=(subnet,), daemon=True)
        t.start()

def listen():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", PORT))
    s.listen()
    print(f"[{NODE_ID}] listener ready on port {PORT}", flush=True)
    while True:
        conn, addr = s.accept()
        t = threading.Thread(target=handle_connection, args=(conn, addr), daemon=True)
        t.start()

if __name__ == "__main__":
    listen()
