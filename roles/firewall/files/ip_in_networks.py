#!/usr/bin/python3
"""Usage: ip_in_networks.py ADDRESS NETWORKS_JSON

Prints "yes" if ADDRESS is inside one of the networks, otherwise "no".
Exits 2 with a message on an invalid address.
"""
import ipaddress
import json
import sys

try:
    address = ipaddress.ip_address(sys.argv[1])
except ValueError as err:
    print(f"invalid client address: {err}")
    sys.exit(2)
if address.version == 6 and address.ipv4_mapped:
    address = address.ipv4_mapped

networks = []
for network in json.loads(sys.argv[2]):
    try:
        networks.append(ipaddress.ip_network(network, strict=False))
    except ValueError as err:
        print(f"invalid address in firewall_ssh_sources: {err}")
        sys.exit(2)

print("yes" if any(address in network for network in networks) else "no")
