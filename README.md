# vladisadmin.infra

[![Lint](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/lint.yml/badge.svg)](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/lint.yml)
[![Molecule](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/molecule.yml/badge.svg)](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/molecule.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A collection of Ansible roles for infrastructure provisioning and configuration.

## Roles

| Role | Description |
|------|-------------|
| [user](roles/user/README.md) | Create a user with optional SSH keys, sudo / passwordless sudo and key-only SSH login. |
| [ntp](roles/ntp/README.md) | Time synchronisation with chrony, as an NTP client or a LAN NTP server. |
| [hostname](roles/hostname/README.md) | Set the hostname and its /etc/hosts entries (loopback and private address). |
| [dns](roles/dns/README.md) | DNS servers and search domains via resolvconf and /etc/network/interfaces. |
| [ssh_harden](roles/ssh_harden/README.md) | Strict sshd hardening: key-only login for users allowed by the user role, no root, no passwords, no forwarding. |
| [systemd_unit](roles/systemd_unit/README.md) | Run scripts on a schedule with systemd services and timers (a list of jobs per host). |
| [firewall](roles/firewall/README.md) | Host firewall with nftables: inbound rules from variables, built-in SSH access, lockout checks and automatic rollback. |
| [nginx](roles/nginx/README.md) | nginx with your own configuration files, TLS from files, self-signed or Let's Encrypt (http or Cloudflare DNS), and restore of broken configurations. |
| [fail2ban](roles/fail2ban/README.md) | Ban addresses with failed SSH logins, optionally also unwanted nginx requests, on all ports with nftables. |
| [wireguard](roles/wireguard/README.md) | WireGuard VPN server with one file per peer and rules for what they reach, or WireGuard client. |

Each role has its own `README.md` in `roles/<role_name>/` with variables and examples.

## Playbooks

| Playbook | Description |
|----------|-------------|
| [bootstrap](playbooks/bootstrap.yml) | First-time setup of the `ansible` user (key-only SSH, passwordless sudo) on machines without cloud-init. |
| [reset_identity](playbooks/reset_identity.yml) | Give a VM cloned from a template its own SSH host keys and machine-id. |

### bootstrap

Set the public key in your own project, for example in `group_vars/all/main.yml` next to your inventory:

```yaml
bootstrap_ssh_authorized_keys:
  - "ssh-ed25519 AAAA... ansible@controller"
```

Run the playbook once per new machine, using a login that already exists:

```bash
# root with an SSH key (default)
ansible-playbook -i inventory.yml vladisadmin.infra.bootstrap -l newvm

# another sudo user with a password (-k needs sshpass)
ansible-playbook -i inventory.yml vladisadmin.infra.bootstrap -l newvm -e bootstrap_login_user=debian -k -K
```

| Variable | Default | Description |
|----------|---------|-------------|
| `bootstrap_ssh_authorized_keys` | **required** | Public keys for the new user. Other keys of that user are removed. |
| `bootstrap_login_user` | `root` | Existing login used for the first connection. Use this instead of `-u`. |
| `bootstrap_user` | `ansible` | User to create. |
| `bootstrap_password` | none | Optional password from Ansible Vault. Not needed for SSH or sudo. |

The playbook finishes by logging in as the new user and becoming root, so the matching private key must be available (for example in `ssh-agent`).

### reset_identity

Clones of a template share its SSH host keys and machine-id. Give each clone its own, once, after the bootstrap:

```bash
ansible-playbook -i inventory.yml vladisadmin.infra.reset_identity -l newvm
```

It replaces the SSH host keys, the machine-id and the systemd random seed, updates `known_hosts` on the controller and reboots the VM.

- **`-l` is required**, so it never runs on the whole inventory by accident.
- **Once per VM:** a second run changes nothing. A clone of a VM that was already reset is recognised by its new hardware UUID (Proxmox gives every clone one) and is reset again.
- Other names of the VM in `known_hosts` than its inventory name and `ansible_host` are not updated: `ssh-keygen -R <name>`.
- **Not changed:** the IP address, the hostname (see the [hostname](roles/hostname/README.md) role), and other secrets in the template such as WireGuard, TLS or user SSH keys. The playbook warns when it finds some.

| Variable | Default | Description |
|----------|---------|-------------|
| `reset_identity_reboot` | `true` | Reboot at the end. Services use the new machine-id only after a reboot. |
| `reset_identity_force` | `false` | Reset again although it was already done. |

## Installation

Requires `ansible-core >= 2.16`. Roles target **Debian 13 (trixie)**.

Add the collection to your project's `requirements.yml`:

```yaml
collections:
  - name: https://github.com/Vladimir284/ansible-collection-infra.git
    type: git
    version: v0.6.0   # tag, branch or commit
```

Then install it:

```bash
ansible-galaxy collection install -r requirements.yml
```

## Usage

Call any role by its fully qualified name:

```yaml
- hosts: all
  roles:
    - role: vladisadmin.infra.<role_name>
```

## Development

All tools are installed into a project-local virtual environment (`.venv/`, ignored by git), so nothing is installed system-wide. Role tests (Molecule) need Docker and run in GitHub Actions only.

```bash
# one-time setup
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pre-commit install
```

Start every work session in this repo by activating the environment:

```bash
source .venv/bin/activate   # leave with: deactivate
```

- Create a new role: `cd roles && ansible-galaxy role init <role_name>`
- Run all checks: `pre-commit run --all-files`
- Test a role: push or open a pull request; the Molecule workflow tests every role that has a `molecule/` scenario
- Update hook versions: `pre-commit autoupdate`
- Release (example for 1.2.3):
  1. On `develop`: set `version: 1.2.3` in `galaxy.yml` and move the `Unreleased` entries in `CHANGELOG.md` under `## [1.2.3] - <date>`.
  2. Merge `develop` into `main` (pull request) and wait for the checks.
  3. Tag the merged `main`, not `develop`: `git switch main && git pull && git tag v1.2.3 && git push origin v1.2.3`.
  The release workflow refuses a tag that does not match `galaxy.yml` or has no `CHANGELOG.md` entry.

To remove everything, delete the `.venv/` directory.

## License

[MIT](LICENSE)
