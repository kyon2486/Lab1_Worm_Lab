#!/usr/bin/env python3
import time
import subprocess
import argparse
import os
import json
import urllib.request
import yaml
from mininet.net import Containernet
from mininet.link import TCLink
from mininet.log import setLogLevel
from mininet.cli import CLI

COLLECTOR_IP  = "172.17.0.1"
COLLECTOR_URL = f"http://{COLLECTOR_IP}:5000"
RULES_FILE    = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules/rules.yaml")

def post(url, data):
    try:
        body = json.dumps(data).encode()
        req  = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2)
    except Exception:
        pass

def load_rules(rule_names):
    if not rule_names:
        return []
    with open(RULES_FILE) as f:
        all_rules = yaml.safe_load(f).get("rules", {})
    selected = []
    for name in rule_names:
        if name in all_rules:
            selected.append(all_rules[name])
        else:
            print(f"[!] Rule not found: {name} (available: {list(all_rules.keys())})")
    return selected

def build_rule_card(rule):
    rtype = rule.get("type")
    base  = {"priority": rule.get("priority", 100), "reason": rule.get("reason", ""),
              "applied_by": "Ryu SDN Controller", "timestamp": time.time()}
    if rtype == "block_port":
        return {**base, "type": "block_port",
                "match": f"TCP dst_port={rule.get('port', 9000)}", "action": "DROP"}
    elif rtype == "rate_limit":
        return {**base, "type": "rate_limit",
                "match": f"src_contacts >= {rule.get('threshold',3)} in {rule.get('window',5)}s",
                "action": "QUARANTINE"}
    elif rtype == "isolate_host":
        h = rule.get("host", "")
        return {**base, "type": "isolate_host",
                "match": f"ip_src={h} OR ip_dst={h}", "action": "DROP"}
    elif rtype == "block_protocol":
        return {**base, "type": "block_protocol",
                "match": f"protocol={rule.get('protocol','udp').upper()}", "action": "DROP"}
    return None

def start_controller(rules):
    subprocess.run(["docker", "rm", "-f", "worm-controller"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(
        ["docker", "run", "-d", "--name", "worm-controller",
         "-p", "6653:6653",
         "-e", f"SDN_RULES={json.dumps(rules)}",
         "worm-controller"],
        check=True
    )
    out = subprocess.run(
        ["docker", "inspect", "-f",
         "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
         "worm-controller"],
        capture_output=True, text=True
    )
    ip = out.stdout.strip()
    print(f"[*] Controller at {ip}:6653 — {len(rules)} rule(s) active")
    return ip

def run(worm_file, num_devices, rule_names):
    setLogLevel("info")

    rules = load_rules(rule_names)
    controller_ip = None

    if rules:
        controller_ip = start_controller(rules)
        time.sleep(6)
    else:
        subprocess.run(["docker", "rm", "-f", "worm-controller"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    net = Containernet(link=TCLink)
    s1  = net.addSwitch("s1")

    devices = []
    for i in range(1, num_devices + 1):
        d = net.addDocker(
            f"d{i}",
            ip=f"10.0.0.{i}/24",
            dimage="worm-device",
            environment={"COLLECTOR_URL": COLLECTOR_URL, "SCAN_SUBNET": "10.0.0"}
        )
        devices.append(d)

    for d in devices:
        net.addLink(d, s1)

    net.start()

    for i, d in enumerate(devices, start=1):
        iface = f"{d.name}-eth0"
        subprocess.run(["docker", "exec", f"mn.{d.name}", "ip", "addr", "flush", "dev", iface],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["docker", "exec", f"mn.{d.name}", "ip", "addr", "add", f"10.0.0.{i}/24", "dev", iface],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["docker", "exec", f"mn.{d.name}", "ip", "link", "set", iface, "up"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if rules and controller_ip:
        subprocess.run(["ovs-vsctl", "set-fail-mode", "s1", "secure"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["ovs-vsctl", "set-controller", "s1", f"tcp:{controller_ip}:6653"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(5)
    else:
        subprocess.run(["ovs-vsctl", "set-fail-mode", "s1", "standalone"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["ovs-vsctl", "del-controller", "s1"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for d in devices:
        subprocess.run(["docker", "cp", worm_file, f"mn.{d.name}:/app/worm.py"], check=True)

    for d in devices:
        subprocess.Popen(
            ["docker", "exec", "-d", f"mn.{d.name}", "python3", "-u", "/app/listener.py"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
    time.sleep(3)

    node_names = [d.name for d in devices]
    post("http://localhost:5000/config", {
        "nodes": node_names,
        "defend_mode": len(rules) > 0
    })

    for rule in rules:
        card = build_rule_card(rule)
        if card:
            post("http://localhost:5000/rule", card)

    print(f"\n[+] {num_devices} devices ready")
    if rules:
        print(f"[+] Rules: {rule_names}")
    else:
        print("[+] Baseline — no defense")
    print("[+] Dashboard: http://localhost:5000")
    print("[+] Trigger:")
    print('    d1 python3 -c "import socket; s=socket.socket(); s.connect((\'10.0.0.1\',9000)); s.sendall(b\'INFECT:attacker\'); s.close()"')
    print()

    CLI(net)
    net.stop()
    subprocess.run(["docker", "rm", "-f", "worm-controller"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worm",  default="worms/basic_worm.py")
    parser.add_argument("--nodes", type=int, default=8)
    parser.add_argument("--rule",  action="append", dest="rules", default=[],
                        help="Rule name from rules/rules.yaml (repeatable)")
    args = parser.parse_args()
    if not os.path.exists(args.worm):
        print(f"[!] Worm file not found: {args.worm}")
        exit(1)
    if args.rules and not os.path.exists(RULES_FILE):
        print(f"[!] Rules file not found: {RULES_FILE}")
        exit(1)
    if not (2 <= args.nodes <= 20):
        print("[!] --nodes must be between 2 and 20")
        exit(1)
    run(args.worm, args.nodes, args.rules)
