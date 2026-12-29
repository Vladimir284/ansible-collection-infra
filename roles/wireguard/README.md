# vladisadmin.infra.wireguard

WireGuard VPN on Debian 13 (trixie), IPv4: a **server** with one file per peer and rules for what peers reach, or a **client** with a ready-made configuration.

- The server creates its own private key. It never leaves the host.
- Add a peer by adding a file, remove it by deleting the file. Other peers stay connected.
- Peers reach only the server itself, until you allow more.
- Invalid peers, and routes that would lock out Ansible, are refused before anything changes.

## Server

```yaml
# host_vars/vm-vpn-01.yml
wireguard_mode: server
wireguard_address: 10.0.0.1/24
wireguard_peers_dir: "{{ inventory_dir }}/files/wireguard/server_snippets"
wireguard_server_public_key_file: "{{ inventory_dir }}/files/wireguard/server_public.key"
wireguard_forward:
  - name: peers-to-web            # peers reach a web server behind the VPN server
    sources: [10.0.0.0/24]
    destinations: [192.168.130.20]
    port: [80, 443]
  - name: admin-to-peers          # the admin network reaches the peers
    sources: [192.168.160.0/24]
    destinations: [10.0.0.0/24]

# firewall role
firewall_rules:
  - name: wireguard
    port: 51820
    proto: udp
firewall_forward_interfaces: [wg0]   # only needed with wireguard_forward
```

```yaml
- hosts: vm-vpn-01
  become: true
  roles:
    - role: vladisadmin.infra.firewall     # first
    - role: vladisadmin.infra.wireguard
```

### Setting it up

1. Run the role without `wireguard_peers_dir`. It creates the key pair, shows the public key and saves it in `wireguard_server_public_key_file`.
2. Create the peers with that public key. Each peer needs a file `<name>.peer` in `wireguard_peers_dir`:

   ```ini
   [Peer]
   PublicKey = ...
   PresharedKey = ...            # optional
   AllowedIPs = 10.0.0.2/32
   ```

3. Set `wireguard_peers_dir` and run the role again.

To remove a peer, delete its file or rename it to `<name>.peer.disabled`, and run the role.

If peers connect from the internet, forward UDP 51820 on your router to the server.

> **Warning: back up `/etc/wireguard/wg0.key`.** If the server is rebuilt or rolled back to a snapshot without it, a new key is created and every client needs the new public key.

### What peers reach

| From | To | Allowed by |
|------|----|------------|
| peer | the server itself | `firewall_rules` of the firewall role (everything without that role) |
| the server itself | peer | always |
| peer | network behind the server | `wireguard_forward` |
| network behind the server | peer | `wireguard_forward` |
| peer | peer | `wireguard_forward` |

Keys of each rule. Replies are always allowed, everything else is dropped and logged:

| Key | Description |
|-----|-------------|
| `name` | **required**. Unique. Letters, digits, `-`, `_`, `.`. |
| `sources` | **required**. IPv4 addresses or CIDRs that open the connection. |
| `destinations` | **required**. IPv4 addresses or CIDRs they may reach. |
| `port` | Port, range (`"8000-8100"`) or a list. Without it: every port and protocol, also ping. |
| `proto` | `tcp` (default) or `udp`, for `port`. |

- The rules decide what the server lets through. The `AllowedIPs` in the client's configuration decide what the client sends into the tunnel. Both must include the destination.
- **Peers to a network:** by default they appear there with the server's address (`wireguard_masquerade`), so that network needs no route to the VPN.
- **A network to peers:** its router (or the hosts) needs a route to `10.0.0.0/24` through the server.

## Client

```yaml
wireguard_mode: client
wireguard_client_conf: "{{ inventory_dir }}/files/wireguard/peers/{{ inventory_hostname }}/client.conf"
```

The file is copied as it is to `/etc/wireguard/wg0.conf`. A `DNS =` line needs the `resolvconf` command (see the [dns](../dns/README.md) role).

## Lockout protection

The role refuses `AllowedIPs` that contain the address Ansible connects from, for example `0.0.0.0/0` on a client managed from another network: its answers would go into the tunnel and the connection would break. Hosts in the controller's own network, or already managed through the tunnel, are not affected. Turn the check off with `wireguard_lockout_check: false`.

## Files in git

| File | Secret | In git |
|------|--------|--------|
| `<name>.peer` without `PresharedKey`, `server_public.key` | no | as it is |
| `<name>.peer` with `PresharedKey` | yes | `ansible-vault encrypt` |
| `client.conf`, private keys, QR codes | yes | `ansible-vault encrypt`, or keep them out |

The role decrypts vaulted `.peer` and `client.conf` files itself.

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `wireguard_mode` | **required** | `server` or `client`. |
| `wireguard_interface` | `wg0` | Name of the tunnel interface. |
| `wireguard_address` | `10.0.0.1/24` | Server: address in the tunnel, with the size of the VPN network. |
| `wireguard_listen_port` | `51820` | Server: UDP port. |
| `wireguard_peers_dir` | `""` | Server: directory on the controller with the `.peer` files. |
| `wireguard_server_public_key_file` | `""` | Server: file on the controller that receives the public key. |
| `wireguard_forward` | `[]` | Server: what is allowed through the server. |
| `wireguard_masquerade` | `true` | Server: peers use the server's address in other networks. |
| `wireguard_client_conf` | `""` | Client: configuration on the controller. Required for `client`. |
| `wireguard_lockout_check` | `true` | Refuse routes that would cut off Ansible. |

## Day-to-day commands

```bash
wg show                                          # peers, last handshake, traffic
journalctl -k --grep "wireguard drop"            # refused traffic through the server
nft list table inet vladisadmin_wireguard        # active rules
```

- A changed peer is loaded without interrupting the others. A new address, port or network behind a peer restarts the tunnel.
- Restarting `nftables` also restarts the tunnel, and stopping it stops the tunnel: it never runs without its rules.

## Requirements

- Debian 13 (trixie) with its standard kernel
- `become: true`
- The `ansible.posix` collection

## Testing

Molecule tests (two Debian 13 containers) build a real tunnel together with the firewall role. They check allowed and refused traffic in both directions, masquerading, adding a peer without a restart, the rules after a restart of nftables and the refusal of invalid input. They run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
