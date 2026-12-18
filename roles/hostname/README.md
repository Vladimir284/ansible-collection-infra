# vladisadmin.infra.hostname

Sets the hostname on Debian 13 (trixie) and keeps `/etc/hosts` in line with it:

```
127.0.1.1     web01.home.arpa web01
192.168.1.10  web01.home.arpa web01
```

- `/etc/hostname` gets the short name, and the name is applied immediately (no reboot).
- The `127.0.1.1` line (Debian convention) is replaced, so an old name left by the installer or a VM template is renamed.
- The private address line maps the host's LAN address to its FQDN. If the address changes, the line is updated, not duplicated.
- All other lines in `/etc/hosts` (`localhost`, IPv6, your own entries) are left alone.
- If cloud-init is installed, `/etc/cloud/cloud.cfg.d/99-hostname.cfg` stops it from resetting the hostname and `/etc/hosts` on reboot.

With a domain set, `hostname -f` returns the FQDN.

## Requirements

- Debian 13 (trixie)
- `become: true`

## Role variables

| Variable | Default | Description |
|----------|---------|-------------|
| `hostname_name` | `inventory_hostname_short` | Short hostname. Letters, digits and `-`, max 63 characters. |
| `hostname_domain` | `""` | DNS domain, e.g. `home.arpa`. Empty means no FQDN, only the short name is used. |
| `hostname_ip` | address of the default route | Private address mapped to the FQDN in `/etc/hosts`. Empty means no such line. |

`hostname_ip` comes from the `default_ipv4` fact. The role gathers network facts itself when the play has `gather_facts: false`. Set it explicitly on hosts with several interfaces, if the default route is not the address you want.

If you have no domain of your own, `home.arpa` is reserved for home networks (RFC 8375).

## Example

```yaml
# group_vars/all.yml
hostname_domain: home.arpa
```

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.hostname
```

Host `web01` in the inventory becomes `web01.home.arpa`. Set `hostname_name` only when the inventory name is not the hostname you want.

## Testing

Molecule tests (Debian 13 containers, with and without a domain) run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

Docker bind-mounts `/etc/hostname` and `/etc/hosts` into containers; the test's `prepare.yml` unmounts them so they can be replaced. Real hosts do not need this.

## License

MIT
