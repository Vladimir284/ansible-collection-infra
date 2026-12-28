# vladisadmin.infra.firewall

Host firewall with **nftables** on Debian 13 (trixie): inbound rules from variables, SSH access that your rules cannot break, and an automatic rollback so a bad change cannot lock you out.

- Inbound: everything is dropped unless a rule allows it.
- Outbound: everything is allowed (optionally: only what your rules allow).
- Forwarding: dropped (no routing, no Docker), except for interfaces another role filters, such as a WireGuard tunnel.
- IPv4 and IPv6 in one ruleset.

## Example

```yaml
# group_vars/all.yml: who may SSH to the hosts (required)
firewall_ssh_sources:
  - 192.168.160.0/24
```

```yaml
# host_vars/vm-web-01.yml: what this host serves
firewall_rules:
  - name: http
    port: 80
  - name: https
    port: 443
  - name: node-exporter
    port: 9100
    sources: [192.168.130.10]
```

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.firewall
```

> **Warning: put each host's rules in its `host_vars`.** Ansible does not merge lists: a `firewall_rules` in `host_vars` replaces the one in `group_vars` completely, it does not add to it. Knowing which list a host ends up with is the sysadmin's job.

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `firewall_ssh_sources` | **required** | Addresses or CIDRs (IPv4 and IPv6) allowed to SSH. Must include the Ansible controller. `["0.0.0.0/0", "::/0"]` = anywhere. |
| `firewall_rules` | `[]` | Inbound rules (see below). |
| `firewall_output_policy` | `accept` | `accept`: all outbound traffic is allowed. `drop`: only `firewall_output_rules` (see below). |
| `firewall_output_rules` | `[]` | Outbound rules: same keys, with `destinations` instead of `sources`. |
| `firewall_forward_interfaces` | `[]` | Interfaces whose forwarded traffic is accepted here because another role filters it, e.g. `[wg0]` with the [wireguard](../wireguard/README.md) role. Without such a role, everything may be forwarded there. |
| `firewall_log_dropped` | `true` | Log dropped packets to the journal (rate-limited, prefix `firewall drop in:` / `out:`). |
| `firewall_rollback_timeout` | `60` | Seconds until a change is rolled back unless it is confirmed (see Lockout protection). At least 20. |
| `firewall_try` | `false` | Apply the rules for `firewall_rollback_timeout` seconds only, then restore the previous ones. |
| `firewall_ssh_port` | `0` | SSH port to allow. `0` = the port of the current Ansible connection (22 without SSH). |
| `firewall_ssh_client` | `""` | Address the lockout guard expects in `firewall_ssh_sources`. Empty = the address Ansible connects from. |

### Rule keys

| Key | Default | Description |
|-----|---------|-------------|
| `name` | **required** | Name of the rule, shown as a comment in the ruleset. Letters, digits, `-`, `_`, `.`. Unique. |
| `port` | **required** | Port (`443`), range (`"8000-8100"`) or a list of them (`[80, 443]`). |
| `proto` | `tcp` | `tcp`, `udp` or `[tcp, udp]`. |
| `sources` | `[]` (anywhere) | Addresses or CIDRs, IPv4 and IPv6 mixed. Outbound rules: `destinations`. |
| `action` | `accept` | `accept`, `drop` (silently, the client waits for a timeout) or `reject` (refused at once). |

Unknown keys (typos like `sorces`) make the role fail.

## How the rules are checked

Top to bottom; the first rule that matches decides:

| # | Rule | Set by |
|---|------|--------|
| 1 | replies to existing connections: accept; invalid packets: drop; loopback: accept | role |
| 2 | essential ICMP and ICMPv6 (ping rate-limited, IPv6 neighbour discovery) | role |
| 3 | SSH from `firewall_ssh_sources` | role |
| 4 | **`firewall_rules`, in list order** | you |
| 5 | everything else: log and drop | role |

So:

- **Order matters.** A `drop` or `reject` rule only works before the `accept` rule it makes an exception to. Unmatched traffic is dropped anyway, so you need them only for exceptions:

  ```yaml
  firewall_rules:
    - name: block-old-proxy      # first: this host may not connect
      port: 443
      sources: [192.168.130.66]
      action: reject
    - name: https                # then: everyone else may
      port: 443
  ```

- **Your rules cannot block SSH**: the SSH rule comes before them. To limit SSH, narrow `firewall_ssh_sources`.
- **Outbound** with `firewall_output_policy: drop`: replies, loopback and ICMP are allowed, everything else only through `firewall_output_rules`. Remember DNS (53 tcp/udp), NTP (123 udp) and apt (80/443), for example:

  ```yaml
  firewall_output_policy: drop
  firewall_output_rules:
    - name: dns
      port: 53
      proto: [tcp, udp]
      destinations: [192.168.130.10, 192.168.130.8]
    - name: ntp
      port: 123
      proto: udp
    - name: web
      port: [80, 443]
  ```

## Lockout protection

Before anything is changed, the role fails with a clear message if:

- `firewall_ssh_sources` is missing or empty
- the address Ansible connects from is not in `firewall_ssh_sources`
- a rule is invalid, or `nft` rejects the generated rules (`nft -c`)
- another firewall is active or enabled: `ufw`, `firewalld`, `netfilter-persistent` (iptables-persistent), `shorewall`, `shorewall6`, `ferm`, or legacy iptables rules are loaded. Remove it first, e.g. `apt purge ufw`
- a rollback from an earlier run is still pending

Then every change is applied like "commit confirmed" on network gear:

1. A rollback is scheduled in `firewall_rollback_timeout` seconds (a systemd timer, `firewall-rollback.timer`).
2. The new rules are loaded.
3. Ansible closes its SSH connection and opens a **new** one (an open session would survive any rules).
4. If that works, the rollback is cancelled. If not, the previous rules come back by themselves.

If everything fails, log in through the **Proxmox console** (or another out-of-band console) and run `systemctl start firewall-rollback.service` if it is still pending, or `nft delete table inet vladisadmin_firewall` to remove the firewall.

### Try mode

`firewall_try: true` loads new rules for `firewall_rollback_timeout` seconds without confirming them; the previous ones then come back. Use it to test a ruleset from another machine:

```bash
ansible-playbook site.yml -l vm-web-01 -e firewall_try=true -e firewall_rollback_timeout=300
```

Do not reboot during the try: the boot would load the new rules and the rollback timer would be gone.

## What the role creates

| Item | Content |
|------|---------|
| `/etc/nftables.conf` | the ruleset, loaded at boot by `nftables.service` (enabled by the role) |
| table `inet vladisadmin_firewall` | the only table the role touches; it is replaced as a whole on every change, other tables are left alone |

- A run changes nothing if the rules are unchanged and the table is loaded.
- Changes made by hand with `nft` are overwritten at the next change of the rules.
- `systemctl stop nftables` flushes **all** rules (Debian's unit does `nft flush ruleset`): the host is then open.

## Day-to-day commands

```bash
nft list table inet vladisadmin_firewall     # active rules, with rule names as comments
journalctl -k --grep "firewall drop"         # dropped packets
systemctl list-timers firewall-rollback.timer   # pending rollback (try mode)
```

## Requirements

- Debian 13 (trixie)
- `become: true`
- No Docker: published container ports bypass the input rules and forwarding is dropped.

## Testing

Molecule tests (Debian 13 container) connect from a second network namespace and check open, dropped and rejected ports, try mode with the automatic rollback, the refusal of a run while a rollback is pending, and the refusal of invalid input, a controller outside `firewall_ssh_sources` and another active firewall. They run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
