import time
import json
import os
import urllib.request
import threading

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ether_types, ipv4

COLLECTOR_URL = "http://172.17.0.1:5000"
IP_TO_NAME    = {f"10.0.0.{i}": f"d{i}" for i in range(1, 21)}
RULES         = json.loads(os.environ.get("SDN_RULES", "[]"))


class WormDetector(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(WormDetector, self).__init__(*args, **kwargs)
        self.mac_to_port = {}
        self.contacts    = {}
        self.flagged     = set()
        self.quarantined = set()
        self.rate_rules  = [r for r in RULES if r.get("type") == "rate_limit"]

    def report_event(self, event):
        def _send():
            try:
                body = json.dumps(event).encode()
                req  = urllib.request.Request(COLLECTOR_URL + "/event", data=body,
                       headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=1)
            except Exception:
                pass
        threading.Thread(target=_send, daemon=True).start()

    def report_rule(self, rule):
        def _send():
            for _ in range(15):
                try:
                    body = json.dumps(rule).encode()
                    req  = urllib.request.Request(COLLECTOR_URL + "/rule", data=body,
                           headers={"Content-Type": "application/json"})
                    urllib.request.urlopen(req, timeout=2)
                    return
                except Exception:
                    time.sleep(2)
        threading.Thread(target=_send, daemon=True).start()

    def add_flow(self, datapath, priority, match, actions):
        ofproto = datapath.ofproto
        parser  = datapath.ofproto_parser
        inst    = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        mod     = parser.OFPFlowMod(datapath=datapath, priority=priority,
                                    match=match, instructions=inst)
        datapath.send_msg(mod)

    def apply_rules(self, datapath):
        parser = datapath.ofproto_parser
        for rule in RULES:
            rtype  = rule.get("type")
            pri    = rule.get("priority", 100)
            reason = rule.get("reason", "")

            if rtype == "block_port":
                port  = rule.get("port", 9000)
                match = parser.OFPMatch(eth_type=0x0800, ip_proto=6, tcp_dst=port)
                self.add_flow(datapath, pri, match, [])

            elif rtype == "isolate_host":
                host = rule.get("host", "")
                self.add_flow(datapath, pri, parser.OFPMatch(eth_type=0x0800, ipv4_src=host), [])
                self.add_flow(datapath, pri, parser.OFPMatch(eth_type=0x0800, ipv4_dst=host), [])
                self.quarantined.add(host)

            elif rtype == "block_protocol":
                proto    = rule.get("protocol", "udp").lower()
                ip_proto = 17 if proto == "udp" else 6
                self.add_flow(datapath, pri,
                    parser.OFPMatch(eth_type=0x0800, ip_proto=ip_proto), [])

            elif rtype == "rate_limit":
                pass

    def quarantine_host(self, datapath, ip):
        if ip in self.quarantined:
            return
        self.quarantined.add(ip)
        parser = datapath.ofproto_parser
        self.add_flow(datapath, 200, parser.OFPMatch(eth_type=0x0800, ipv4_src=ip), [])
        self.add_flow(datapath, 200, parser.OFPMatch(eth_type=0x0800, ipv4_dst=ip), [])
        name = IP_TO_NAME.get(ip, ip)
        self.report_event({"type": "quarantined", "node": name,
                           "source": "controller", "timestamp": time.time()})
        self.report_rule({
            "type": "quarantine", "priority": 200,
            "match": f"ip_src={ip} OR ip_dst={ip}", "action": "DROP",
            "reason": f"Rate limit triggered on {name}",
            "applied_by": "Ryu SDN Controller", "timestamp": time.time()
        })

    def check_rate_limit(self, datapath, src_ip, dst_ip):
        for rule in self.rate_rules:
            threshold = rule.get("threshold", 3)
            window    = rule.get("window", 5)
            now       = time.time()
            self.contacts.setdefault(src_ip, {})
            self.contacts[src_ip][dst_ip] = now
            fresh = {d: t for d, t in self.contacts[src_ip].items() if now - t <= window}
            self.contacts[src_ip] = fresh
            if len(fresh) >= threshold and src_ip not in self.flagged:
                self.flagged.add(src_ip)
                name = IP_TO_NAME.get(src_ip, src_ip)
                self.report_event({"type": "detected", "node": name,
                                   "source": "controller",
                                   "distinct_targets": len(fresh),
                                   "timestamp": now})
                self.quarantine_host(datapath, src_ip)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto  = datapath.ofproto
        parser   = datapath.ofproto_parser
        match    = parser.OFPMatch()
        actions  = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)
        self.apply_rules(datapath)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        msg      = ev.msg
        datapath = msg.datapath
        ofproto  = datapath.ofproto
        parser   = datapath.ofproto_parser
        in_port  = msg.match['in_port']

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        ip4 = pkt.get_protocol(ipv4.ipv4)
        if ip4 is not None:
            if ip4.src in self.quarantined or ip4.dst in self.quarantined:
                return
            if self.rate_rules:
                self.check_rate_limit(datapath, ip4.src, ip4.dst)

        dst  = eth.dst
        src  = eth.src
        dpid = datapath.id
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src] = in_port
        out_port = self.mac_to_port[dpid].get(dst, ofproto.OFPP_FLOOD)
        actions  = [parser.OFPActionOutput(out_port)]
        data     = msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None
        out      = parser.OFPPacketOut(datapath=datapath, buffer_id=msg.buffer_id,
                                       in_port=in_port, actions=actions, data=data)
        datapath.send_msg(out)
