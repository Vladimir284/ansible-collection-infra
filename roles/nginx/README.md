# vladisadmin.infra.nginx

nginx on Debian 13 (trixie) with **your own configuration files**, TLS certificates from files, self-signed or Let's Encrypt, and an automatic restore when a new configuration is broken.

- You write plain nginx configuration; the role copies it, tests it and reloads nginx.
- If anything fails, the last working configuration comes back.
- Certificates: your own, self-signed ones created on the host, or Let's Encrypt with automatic renewal (also for hosts on a private LAN, through Cloudflare DNS).

## Example

```text
files/nginx/vm-web-01/          copied over /etc/nginx
├── conf.d/                     optional
├── sites-enabled/app.conf
└── snippets/proxy.conf         optional
```

```yaml
# host_vars/vm-web-01.yml
nginx_config_dir: "{{ inventory_dir }}/files/nginx/{{ inventory_hostname }}"
nginx_tls: files
nginx_tls_certs:
  - name: app
    domains: [app.lan, 192.168.130.20]
```

```nginx
# files/nginx/vm-web-01/sites-enabled/app.conf
server {
    listen 443 ssl;
    server_name app.lan;
    ssl_certificate     /etc/nginx/ssl/app.crt;
    ssl_certificate_key /etc/nginx/ssl/app.key;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

> **Warning: `conf.d`, `sites-enabled` and `snippets` belong to the role.** Files on the host that are not in `nginx_config_dir` are removed from them, including Debian's default site and snippets. Other files in `/etc/nginx` stay.

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `nginx_config_dir` | **required** | Absolute path on the controller, copied over `/etc/nginx`. |
| `nginx_tls` | `none` | `none`, `files` or `certbot` (see below). |
| `nginx_tls_certs` | `[]` | Certificates for `files`. |
| `nginx_tls_selfsigned_days` | `825` | Lifetime of self-signed certificates. |
| `nginx_certbot_email` | `""` | Let's Encrypt account address. Required for `certbot`. |
| `nginx_certbot_certs` | `[]` | Certificates for `certbot`: `name` and `domains`. |
| `nginx_certbot_challenge` | `http` | `http` or `cloudflare`. |
| `nginx_certbot_cloudflare_token` | `""` | Cloudflare API token (use Ansible Vault). Required for `cloudflare`. |
| `nginx_certbot_cloudflare_wait` | `30` | Seconds to wait for the DNS record. |
| `nginx_certbot_staging` | `false` | `true`: untrusted test certificates without the strict rate limits. |
| `nginx_certbot_server` | Let's Encrypt | ACME directory URL, for another ACME CA. |
| `nginx_log_retention_days` | `14` | Days the logs in `/var/log/nginx` are kept. |

## `nginx_tls: files`

Installed as `/etc/nginx/ssl/<name>.crt` and `<name>.key`. What you set decides what happens:

| You set | Result |
|---------|--------|
| only `name` (and `domains`) | The host creates its own private key and a self-signed certificate. **The key never leaves the host.** Browsers warn. |
| `cert` | Your certificate for the key that is already on the host (own CA, see below). |
| `cert` and `key` | Both are uploaded, e.g. a wildcard certificate used by several hosts. Encrypt the key with `ansible-vault encrypt`. |

- `domains`: names and IP addresses in the self-signed certificate. Default: the inventory hostname.
- A self-signed certificate is replaced by the first run in its last 30 days, or when `domains` changes. The key stays.
- Uploaded certificates do not renew themselves. The role warns in the last 30 days, and refuses an expired certificate or one that does not belong to its key.

### Sign with your own CA, keep the key on the host

1. Run the role with only `name` and `domains`.
2. Create a signing request from the certificate on the host:

   ```bash
   ssh vm-web-01 'sudo openssl x509 -x509toreq -copy_extensions copy \
     -in /etc/nginx/ssl/app.crt -key /etc/nginx/ssl/app.key' > app.csr
   ```

3. Sign it with your CA:

   ```bash
   openssl x509 -req -in app.csr -CA ca.crt -CAkey ca.key -copy_extensions copy -days 397 -out app.crt
   ```

4. Set `cert: "{{ inventory_dir }}/files/certs/app.crt"` and run the role again.

Devices that trust your CA show no warning.

## `nginx_tls: certbot`

Certificates are stored in `/etc/letsencrypt/live/<name>/`; use `fullchain.pem` and `privkey.pem` in your site. `certbot.timer` renews them and nginx is reloaded after each renewal.

### Public host: `http`

```yaml
nginx_tls: certbot
nginx_certbot_email: admin@example.com
nginx_certbot_certs:
  - name: app
    domains: [app.example.com]
```

Let's Encrypt connects to port 80 of the host, so the domains must point to it and port 80 must be open to the internet. The role answers on port 80 for these domains (`conf.d/01-acme.conf`) and redirects everything else to https: write only the `listen 443 ssl` part yourself.

### Any host, also on a private LAN: `cloudflare`

```yaml
nginx_tls: certbot
nginx_certbot_challenge: cloudflare
nginx_certbot_cloudflare_token: "{{ vault_cloudflare_token }}"
nginx_certbot_email: admin@example.com
nginx_certbot_certs:
  - name: app
    domains: [app.example.com, "*.lab.example.com"]
```

Certbot proves control of the domain with a temporary DNS record, so nothing has to reach the host from the internet. The host needs outbound internet access. The domain must use Cloudflare DNS.

Create the token in Cloudflare under **My Profile > API Tokens** with the template **Edit zone DNS** (permission Zone / DNS / Edit), limited to the zones you need. Renewals need it too, so it is stored on the host in `/etc/letsencrypt/cloudflare.ini` (root only). Anyone who becomes root there can change the DNS of those zones.

### Notes

- Try new settings with `nginx_certbot_staging: true` first. Setting it back to `false` requests the real certificate.
- Certbot runs only for a new certificate or when its domains, challenge or CA change.
- Certificates you remove from the list stay on the host and keep renewing. Remove one with `certbot delete --cert-name <name>`.

## Broken configurations

1. The working `/etc/nginx` is saved to `/var/lib/vladisadmin-nginx/backup.tar`.
2. Certificates and configuration are installed, and `nginx -t` tests them.
3. nginx is reloaded, without dropping connections.

If a step fails, the backup is restored and the run fails with the reason. A run that was cut off halfway is finished by the next one.

`nginx -t` checks the syntax and files, not whether your sites work.

## Logging

`conf.d/00-logging.conf` logs to `/var/log/nginx/access.log` in the `combined` format with the host and timings (`rt` request, `uct`/`uht`/`urt` upstream) appended. For a log per site: `access_log /var/log/nginx/app.log timed;`.

If you bring your own `nginx.conf`: keep `include /etc/nginx/conf.d/*.conf;` and leave out `access_log`, otherwise requests are logged twice.

## Requirements

- Debian 13 (trixie)
- `become: true`
- Open ports: the role does not touch the firewall. With the [firewall](../firewall/README.md) role, add 80 and 443 to `firewall_rules`.

## Testing

Molecule tests (four Debian 13 containers) cover no TLS, uploaded and self-signed certificates, and both certbot challenges with a renewal, against [Pebble](https://github.com/letsencrypt/pebble) (Let's Encrypt's test server) and a fake Cloudflare API. They also check that broken configurations are rolled back and invalid input is refused. They run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
