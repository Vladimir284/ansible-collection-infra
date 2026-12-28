# vladisadmin.infra.fail2ban

Bans addresses with failed SSH logins, and optionally unwanted nginx requests, on Debian 13 (trixie) with **fail2ban** and nftables.

- A banned address reaches **no** TCP or UDP port of the host, and its open connections stop working.
- SSH is protected by default. nginx jails are off until you turn them on.
- Repeat offenders get longer bans. Bans survive a restart.
- Everything is logged to the journal; no mails.

## Example

```yaml
# group_vars/all.yml
fail2ban_ignoreip:
  - 192.168.160.0/24        # admin network, with the Ansible controller
```

```yaml
# host_vars/vm-web-01.yml
fail2ban_jails:
  nginx-botsearch:
    enabled: true
  nginx-http-auth:
    enabled: true
    maxretry: 10
    bantime: 30m
```

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.firewall
    - role: vladisadmin.infra.nginx
    - role: vladisadmin.infra.fail2ban      # after nginx: its jails need the log files
```

> **Warning: `fail2ban_ignoreip` is empty by default, so you can ban yourself.** An SSH client that offers wrong keys counts as failing, and a ban also locks out Ansible. List the addresses you manage the hosts from. Otherwise wait until the ban ends, or unban yourself on the console.

> **Warning: the jail configuration belongs to the role.** It removes everything in `/etc/fail2ban/jail.d` and `fail2ban.d`, all `*.local` files in `filter.d` and `action.d`, and overwrites `jail.local` and `fail2ban.local`.

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `fail2ban_ignoreip` | `[]` | Addresses or CIDRs (IPv4 and IPv6) that are never banned. The host itself never is. |
| `fail2ban_maxretry` | `5` | Failures that lead to a ban ... |
| `fail2ban_findtime` | `10m` | ... within this time. |
| `fail2ban_bantime` | `1h` | Length of the first ban. |
| `fail2ban_bantime_increment` | `true` | Double the length with every further ban of the same address. |
| `fail2ban_bantime_max` | `1w` | Longest ban with the increment. |
| `fail2ban_jails` | `{}` | Changes per jail (see below). |

Times are seconds, or a number with `s`, `m`, `h`, `d` or `w`.

## Jails

| Jail | Default | Counts | Careful |
|------|---------|--------|---------|
| `sshd` | on | failed SSH logins | An unknown user counts twice per attempt. |
| `recidive` | on | bans by the other jails: 5 within a day = 1 week | |
| `nginx-http-auth` | off | wrong user or password on `auth_basic` pages | People mistype. |
| `nginx-botsearch` | off | 404 on typical bot targets (`/wp-login.php`, `/phpmyadmin`, webmail, `cgi-bin`) | |
| `nginx-limit-req` | off | requests over a `limit_req` in your nginx configuration | Does nothing without `limit_req`. |
| `nginx-forbidden` | off | requests refused by a `deny` rule | Also people who open a page they may not see. |
| `nginx-bad-request` | off | every 400 answer | **Also 400s of an application behind the proxy**, e.g. an invalid form. |

Keys of each jail; what you leave out keeps its default:

| Key | Description |
|-----|-------------|
| `enabled` | `true` or `false`. |
| `maxretry`, `findtime`, `bantime` | Like the variables above, for this jail only. |
| `logpath` | nginx jails only: list of log files, wildcards allowed. Default: `/var/log/nginx/*access.log` or `*error.log`. Set it for sites that log to other names. |

Unknown jails and keys (typos) make the role fail.

If nginx is behind another proxy or a CDN, it sees the address of that proxy: a ban would then block all visitors. Do not enable nginx jails there.

## Day-to-day commands

```bash
fail2ban-client status                 # running jails
fail2ban-client status sshd            # failures and banned addresses
fail2ban-client banned                 # all bans
fail2ban-client unban 192.168.130.50   # unban in all jails
journalctl -u fail2ban                 # what happened
nft list table inet f2b-table          # the active block lists
```

## Requirements

- Debian 13 (trixie)
- `become: true`
- nftables. Works with or without the [firewall](../firewall/README.md) role: bans are in fail2ban's own table.

## Testing

Molecule tests (Debian 13 container) connect from several addresses in a second network namespace. They cause real SSH and nginx failures and check that those addresses are banned on every port, that ignored addresses and harmless requests are not, that bans survive a restart, unbanning, the long ban of repeat offenders and the refusal of invalid input. They run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
