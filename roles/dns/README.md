# vladisadmin.infra.dns

Sets the DNS servers and search domains on Debian 13 (trixie) hosts networked by ifupdown (`/etc/network/interfaces`), using `resolvconf`.

With `resolvconf`, `/etc/resolv.conf` is generated from the `dns-nameservers` and `dns-search` lines of the interface in `/etc/network/interfaces`. The role:

1. installs and enables `resolvconf`
2. writes `dns-nameservers` and `dns-search` into the `iface <interface> inet` stanza. Other stanzas and options are left alone, and an empty `dns_search` removes the `dns-search` line.
3. loads the same settings into `resolvconf` right away, so `/etc/resolv.conf` is correct after the first run. Networking is **not** restarted, so the SSH session stays up.
4. removes the `original.resolvconf` record that the `resolvconf` package creates from the previous `/etc/resolv.conf` on installation, so old nameservers are not mixed in until the next reboot.

After a reboot or `ifup`, the interface brings the same settings from `/etc/network/interfaces`.

## Requirements

- Debian 13 (trixie) with ifupdown: the interface needs an `iface <name> inet` stanza in `/etc/network/interfaces` (files in `interfaces.d/` are not read)
- `systemd-resolved` not running
- Collection `community.general` (installed automatically as a dependency of `vladisadmin.infra`)
- `become: true`

The role fails with a clear message if one of these is missing.

## Role variables

| Variable | Default | Description |
|----------|---------|-------------|
| `dns_nameservers` | **required** | DNS servers, in order of preference. |
| `dns_search` | `[]` | Search domains, e.g. `[home.arpa]`. `ping web01` then resolves `web01.home.arpa`. |
| `dns_interface` | interface of the default route | `iface` stanza that carries the DNS settings. |

> **Warning:** the system resolver (glibc) uses only the first 3 nameservers. With more, the role prints a `WARNING` task listing the ignored ones; the run continues.

## Example

```yaml
# group_vars/all.yml
dns_nameservers: [192.168.1.1, 9.9.9.9]
dns_search: [home.arpa]
```

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.dns
```

Result in `/etc/network/interfaces`:

```
iface ens18 inet static
    address 192.168.1.10/24
    gateway 192.168.1.1
    dns-nameservers 192.168.1.1 9.9.9.9
    dns-search home.arpa
```

## Testing

Molecule tests (Debian 13 containers with a sample `/etc/network/interfaces`) run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

Docker bind-mounts `/etc/resolv.conf` into containers; the test's `prepare.yml` unmounts it so `resolvconf` can replace it. Real hosts do not need this.

## License

MIT
