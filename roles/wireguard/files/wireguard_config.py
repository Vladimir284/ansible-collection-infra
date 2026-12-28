"""Checks and writes the WireGuard configuration. Runs on the managed host.

Reads a JSON object from stdin and prints one:
  action "check": {"errors": [...], "networks": [...]}
  action "write": {"changed": bool, "restart": bool, "public_keys": [...]}  (server only)
The private key is read here from its file, so it never leaves the host.
"""
import base64
import binascii
import ipaddress
import json
import os
import shutil
import subprocess
import sys

PEER_KEYS = {
    "publickey": "PublicKey",
    "presharedkey": "PresharedKey",
    "allowedips": "AllowedIPs",
    "endpoint": "Endpoint",
    "persistentkeepalive": "PersistentKeepalive",
}


def parse(text):
    """[(section, {lowercase key: [values]})]; raises ValueError."""
    sections = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            sections.append((line[1:-1].strip().lower(), {}))
        elif "=" in line and sections:
            key, value = line.split("=", 1)
            sections[-1][1].setdefault(key.strip().lower(), []).append(value.strip())
        else:
            # Without the text of the line: it may be a secret.
            raise ValueError(f"line {number} is not a section or 'key = value' in a section")
    return sections


def is_key(value):
    try:
        return len(base64.b64decode(value, validate=True)) == 32
    except (binascii.Error, ValueError):
        return False


def split(values):
    return [item.strip() for value in values for item in value.split(",") if item.strip()]


def parse_peers(peers):
    """Validated [Peer] sections of the server; every problem is reported."""
    result, errors, keys, networks = [], [], {}, {}
    for peer in peers:
        name = peer["name"]
        try:
            sections = parse(peer["text"])
        except ValueError as err:
            errors.append(f"peer {name}: {err}")
            continue
        if [section for section, _ in sections] != ["peer"]:
            errors.append(f"peer {name}: the file must have exactly one [Peer] section")
            continue
        options = sections[0][1]
        unknown = sorted(set(options) - set(PEER_KEYS))
        if unknown:
            errors.append(f"peer {name}: unknown key {', '.join(unknown)}")
        for key in ("publickey", "presharedkey"):
            if (key in options or key == "publickey") and not (
                    len(options.get(key, [])) == 1 and is_key(options[key][0])):
                errors.append(f"peer {name}: {PEER_KEYS[key]} is missing or not a WireGuard key")
        public = options.get("publickey", [""])[0]
        if public and public in keys:
            errors.append(f"peer {name}: same PublicKey as peer {keys[public]}")
        keys.setdefault(public, name)
        allowed = []
        for item in split(options.get("allowedips", [])):
            try:
                network = ipaddress.IPv4Network(item, strict=False)
            except ValueError:
                errors.append(f"peer {name}: AllowedIPs {item} is not an IPv4 address or network")
                continue
            if network in networks:
                errors.append(f"peer {name}: AllowedIPs {network} already belongs to peer {networks[network]}")
            networks.setdefault(network, name)
            allowed.append(network)
        if not options.get("allowedips"):
            errors.append(f"peer {name}: AllowedIPs is missing")
        result.append({"name": name, "options": options, "allowed": allowed})
    return result, errors


def host_networks(interface):
    """Addresses of the host's other interfaces."""
    output = subprocess.run(["ip", "-j", "-4", "addr"], check=True, capture_output=True, text=True).stdout
    return [(link["ifname"], ipaddress.IPv4Interface(f"{addr['local']}/{addr['prefixlen']}"))
            for link in json.loads(output) if link.get("ifname") not in (interface, "lo")
            for addr in link.get("addr_info", []) if addr.get("family") == "inet"]


def route_errors(routes, data, others):
    """Routes into the tunnel must not cut off the host or the controller."""
    errors = []
    for route in routes:
        for name, other in others:
            if route.prefixlen > 0 and other.ip in route:
                errors.append(f"AllowedIPs {route} contains the host's own address {other.ip} ({name})")
    client = data.get("ssh_client", "")
    if not client or not data["lockout_check"]:
        return errors
    client = ipaddress.ip_address(client)
    client = getattr(client, "ipv4_mapped", None) or client
    if client.version != 4:
        return errors
    routed = subprocess.run(["ip", "-j", "route", "get", str(client)], capture_output=True, text=True)
    if routed.returncode == 0 and json.loads(routed.stdout)[0].get("dev") == data["interface"]:
        return errors  # Ansible already connects through the tunnel.
    direct = max((other.network.prefixlen for _, other in others if client in other.network), default=-1)
    for route in routes:
        if client in route and route.prefixlen > direct:
            errors.append(f"lockout check: Ansible connects from {client}, but AllowedIPs {route} would send the "
                          "answers into the tunnel. Narrow AllowedIPs, or set wireguard_lockout_check: false")
    return errors


def tunnel_errors(address, others):
    return [f"the VPN network {address.network} overlaps {other.network} of {name}"
            for name, other in others if address.network.overlaps(other.network)]


def check_server(data):
    try:
        address = ipaddress.IPv4Interface(data["address"])
        if "/" not in data["address"] or not 1 <= address.network.prefixlen <= 30:
            raise ValueError
    except ValueError:
        return {"errors": [f"wireguard_address must be an IPv4 address with the network size, "
                           f"e.g. 10.0.0.1/24: {data['address']}"], "networks": []}
    peers, errors = parse_peers(data["peers"])
    others = host_networks(data["interface"])
    errors += tunnel_errors(address, others)
    networks = [network for peer in peers for network in peer["allowed"]]
    errors += [f"AllowedIPs {network} contains the server's own address {address.ip}"
               for network in networks if address.ip in network]
    routes = [network for network in networks if not network.subnet_of(address.network)]
    errors += route_errors(routes, data, others)
    if os.path.exists(data["path"]):
        with open(data["path"], encoding="utf-8") as file:
            if not file.readline().startswith(data["marker"]):
                errors.append(f"{data['path']} exists but was not written by this role. To keep the server's key, save "
                              f"its PrivateKey value as {data['key_path']} (mode 0600), then remove the file")
    collapsed = ipaddress.collapse_addresses([address.network] + routes)
    return {"errors": errors, "networks": [str(network) for network in collapsed]}


def check_client(data):
    try:
        sections = parse(data["text"])
    except ValueError as err:
        return {"errors": [f"client configuration: {err}"], "networks": []}
    names = [section for section, _ in sections]
    if names.count("interface") != 1 or "peer" not in names or set(names) - {"interface", "peer"}:
        return {"errors": ["client configuration: needs one [Interface] and at least one [Peer] section"], "networks": []}
    options = next(values for section, values in sections if section == "interface")
    errors, others = [], host_networks(data["interface"])
    if not is_key(options.get("privatekey", [""])[0]):
        errors.append("client configuration: PrivateKey is missing or not a WireGuard key")
    if "dns" in options and not shutil.which("resolvconf"):
        errors.append("client configuration: DNS needs the resolvconf command. Use the dns role, install resolvconf, "
                      "or remove the DNS line")
    routes = []
    try:
        for item in split(options.get("address", [])):
            if ":" not in item:
                errors += tunnel_errors(ipaddress.IPv4Interface(item), others)
        if not options.get("address"):
            errors.append("client configuration: Address is missing")
        for section, values in sections:
            if section == "peer":
                if not is_key(values.get("publickey", [""])[0]):
                    errors.append("client configuration: PublicKey is missing or not a WireGuard key")
                routes += [ipaddress.IPv4Network(item, strict=False)
                           for item in split(values.get("allowedips", [])) if ":" not in item]
    except ValueError as err:
        errors.append(f"client configuration: {err}")
    errors += route_errors(routes, data, others)
    return {"errors": errors, "networks": []}


def head(text):
    """Everything before the peers: changes there need a restart."""
    return text.split("\n[Peer]", 1)[0]


def write_server(data):
    peers, _ = parse_peers(data["peers"])
    network = ipaddress.IPv4Interface(data["address"]).network
    routes = sorted(str(item) for peer in peers for item in peer["allowed"] if not item.subnet_of(network))
    with open(data["key_path"], encoding="utf-8") as file:
        private = file.read().strip()
    lines = [
        f"{data['marker']} - changes are overwritten.",
        # wg-quick sets routes only when the tunnel starts.
        f"# Routed networks: {', '.join(routes) or 'none'}",
        "[Interface]",
        f"Address = {data['address']}",
        f"ListenPort = {data['port']}",
        f"PrivateKey = {private}",
        f"PreUp = nft -f {data['nft_path']}",
        f"PostDown = nft delete table inet {data['table']} 2>/dev/null || true",
    ]
    for peer in peers:
        lines += ["", "[Peer]", f"# {peer['name']}"]
        lines += [f"{PEER_KEYS[key]} = {', '.join(values)}" for key, values in peer["options"].items()]
    new = "\n".join(lines) + "\n"
    old = ""
    if os.path.exists(data["path"]):
        with open(data["path"], encoding="utf-8") as file:
            old = file.read()
    if new != old:
        temporary = data["path"] + ".new"
        with open(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
            file.write(new)
        os.replace(temporary, data["path"])
    return {"changed": new != old, "restart": head(new) != head(old),
            "public_keys": sorted(peer["options"]["publickey"][0] for peer in peers)}


def main():
    data = json.load(sys.stdin)
    data["peers"] = [{"name": name, "text": text}
                     for name, text in zip(data.get("peer_names", []), data.get("peer_texts", []))]
    if data["action"] == "write":
        result = write_server(data)
    else:
        result = check_server(data) if data["mode"] == "server" else check_client(data)
    print(json.dumps(result))


main()
