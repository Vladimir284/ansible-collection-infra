# vladisadmin.infra.ntp

Keeps time in sync on Debian 13 (trixie) with [chrony](https://chrony-project.org/), either as:

- **client**: syncs its own clock from the upstream servers or pools
- **server**: also serves time to other hosts, so your VMs can sync from one LAN server

The role owns `/etc/chrony/chrony.conf` (Debian's default file with the upstream sources replaced). Switching a host from `server` back to `client` removes the server lines. Installing chrony removes `systemd-timesyncd`, which conflicts with it.

## Requirements

- Debian 13 (trixie)
- `become: true`

## Role variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ntp_mode` | `client` | `client` or `server`. |
| `ntp_servers` | `[]` | Upstream servers, each rendered as `server <entry> iburst`. |
| `ntp_pools` | `["2.debian.pool.ntp.org"]` | Upstream pools, each rendered as `pool <entry> iburst`. |
| `ntp_allow` | `[]` | Server mode only. Networks allowed to query, e.g. `192.168.1.0/24`. Empty means any address may query. |

At least one entry in `ntp_servers` or `ntp_pools` is required; the role fails otherwise.

`iburst` makes the first sync fast. To add other chrony options, put them in the entry itself: `"ntp1.lan prefer"` becomes `server ntp1.lan prefer iburst`.

For one-off settings on a single host, drop a file into `/etc/chrony/conf.d/*.conf`; it is included and not touched by the role.

## Best practices

- Use one pool, or at least 3 servers. With only 2 sources chrony cannot tell which one is wrong when they disagree.
- Let the VMs sync from a LAN server and only that server from the internet: less upstream traffic and all hosts agree on the same time.
- There is no local fallback: if the NTP server loses all upstreams, it stops serving time instead of serving its own drifting clock. Check it with `chronyc tracking` and `chronyc sources`.

## Example

Set the mode per group and apply the same role to every host:

```yaml
# group_vars/all.yml: every VM syncs from the LAN server
ntp_servers: [ntp.lan]
ntp_pools: []

# group_vars/ntp_servers.yml: the LAN server syncs from the internet
ntp_mode: server
ntp_servers: []
ntp_pools: [0.cz.pool.ntp.org]
ntp_allow: [192.168.1.0/24]
```

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.ntp
```

Without any variables, the role configures a client that syncs from the Debian pool.

## Testing

Molecule tests (Debian 13 containers: one client, two servers) run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
