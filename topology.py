#!/usr/bin/env python3
import time
import subprocess
import argparse
import os
import json
import urllib.request
from mininet.net import Containernet
from mininet.node import Controller
from mininet.link import TCLink
from mininet.log import setLogLevel
from mininet.cli import CLI

COLLECTOR_IP  = "172.17.0.1"
COLLECTOR_URL = f"http://{COLLECTOR_IP}:5000"

def post(url, data):
    try:
        body = json.dumps(data).encode()
        req  = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2)
    except Exception as e:
        print(f"[!] Could not reach collector: {e}")

def run(worm_file, num_devices):
    setLogLevel("info")
    net = Containernet(controller=Controller, link=TCLink)
    net.addController("c0")
    s1 = net.addSwitch("s1")
    devices = []
    for i in range(1, num_devices + 1):
        d = net.addDocker(
            f"d{i}",
            ip=f"10.0.0.{i}/24",
            dimage="worm-device",
            environment={"COLLECTOR_URL": COLLECTOR_URL}
        )
        devices.append(d)
    for d in devices:
        net.addLink(d, s1)
    net.start()
    print(f"[*] Loading worm: {worm_file}")
    for d in devices:
        subprocess.run(
            ["docker", "cp", worm_file, f"mn.{d.name}:/app/worm.py"],
            check=True
        )
    for d in devices:
        subprocess.Popen(
            ["docker", "exec", "-d", f"mn.{d.name}",
             "python3", "-u", "/app/listener.py"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
    time.sleep(3)
    node_names = [d.name for d in devices]
    post("http://localhost:5000/config", {"nodes": node_names})
    print(f"\n[+] Network ready — {num_devices} devices. Worm: {worm_file}")
    print("[+] Dashboard: http://localhost:5000")
    print("[+] Trigger patient zero:")
    print("    d1 python3 -c \"import socket; s=socket.socket(); s.connect(('172.17.0.2',9000)); s.sendall(b'INFECT:attacker'); s.close()\"")
    print()
    CLI(net)
    net.stop()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worm",  default="worms/basic_worm.py")
    parser.add_argument("--nodes", type=int, default=8)
    args = parser.parse_args()
    if not os.path.exists(args.worm):
        print(f"[!] Worm file not found: {args.worm}")
        exit(1)
    if not (2 <= args.nodes <= 20):
        print("[!] --nodes must be between 2 and 20")
        exit(1)
    run(args.worm, args.nodes)
