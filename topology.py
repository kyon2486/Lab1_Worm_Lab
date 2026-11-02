#!/usr/bin/env python3
import time
import subprocess
from mininet.net import Containernet
from mininet.node import Controller
from mininet.link import TCLink
from mininet.log import setLogLevel
from mininet.cli import CLI

COLLECTOR_IP = "172.17.0.1"
COLLECTOR_URL = f"http://{COLLECTOR_IP}:5000"
NUM_DEVICES = 8

def run():
    setLogLevel("info")
    net = Containernet(controller=Controller, link=TCLink)

    net.addController("c0")
    s1 = net.addSwitch("s1")

    devices = []
    for i in range(1, NUM_DEVICES + 1):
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

    for d in devices:
        subprocess.Popen(
            ['sudo', 'docker', 'exec', '-d', f'mn.{d.name}',
             'python3', '-u', '/app/device.py'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
    time.sleep(3)

    print("\n[+] Network ready.")
    print("[+] Dashboard: http://localhost:5000")
    print("[+] Trigger patient zero:")
    print("    d1 python3 -c \"import socket; s=socket.socket(); s.connect(('10.0.0.1',9000)); s.sendall(b'INFECT'); s.close()\"")
    print()

    CLI(net)
    net.stop()

if __name__ == "__main__":
    run()
