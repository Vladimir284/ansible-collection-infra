# Changelog

All notable changes to this collection are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.6.0] - 2026-12-29

### Added

- `nginx` role: nginx with your own configuration files, certificates from files, self-signed or Let's Encrypt (http or Cloudflare DNS challenge), and automatic restore of a broken configuration.
- `fail2ban` role: ban addresses with failed SSH logins, optionally also unwanted nginx requests, on all ports with nftables.
- `wireguard` role: WireGuard VPN server with one file per peer and rules for what they reach, or WireGuard client.
- `firewall` role: `firewall_forward_interfaces` leaves the forwarded traffic of an interface to another role, e.g. `wireguard`.
- `reset_identity` playbook: new SSH host keys, machine-id and random seed for a VM cloned from a template.

## [0.5.0] - 2026-12-22

### Added

- `firewall` role: host firewall with nftables, with built-in SSH access, lockout checks, automatic rollback and a try mode.

### Changed

- `systemd_unit` role: `environment` is optional for every job; an empty `environment:` or `packages:` now means none instead of failing validation. The README states that what a script does (paths, logging, ...) is up to the sysadmin.

### Note

- 0.4.0 was never published: its tag pointed at a commit that still had version 0.3.0. Its changes below are released with 0.5.0.

## [0.4.0] - 2026-12-18

### Added

- `systemd_unit` role: run scripts on a schedule with systemd services and timers.

### Fixed

- `dns` role: remove the `original.resolvconf` record the resolvconf package creates on installation, so old nameservers are not mixed into /etc/resolv.conf until the next reboot.

## [0.3.0] - 2026-12-18

### Added

- `ntp` role: time synchronisation with chrony, as an NTP client or a LAN NTP server.
- `hostname` role: set the hostname and its /etc/hosts entries.
- `dns` role: DNS servers and search domains via resolvconf and /etc/network/interfaces.
- `ssh_harden` role: strict sshd hardening with a lockout guard.
- Dependency on `community.general` (used by the `dns` role).

## [0.2.0] - 2026-12-17

### Added

- `bootstrap` playbook: first-time setup of the Ansible user on machines without cloud-init.

## [0.1.0] - 2026-12-09

### Added

- Initial collection structure.
- `user` role: create a user with optional SSH keys, sudo access and key-only SSH login.
