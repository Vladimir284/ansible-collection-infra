# vladisadmin.infra.ssh_harden

Strict sshd hardening for Debian 13 (trixie). After this role:

- **only users with a `Match User` block from the [user](../user/README.md) role can log in**, and only with a public key
- root can never log in over SSH
- password and keyboard-interactive login are off for everyone, with no exceptions
- **one wrong key ends the connection** (`MaxAuthTries 1`)
- TCP, agent, Unix socket and X11 forwarding, gateway ports and tunnels are off
- the fingerprint of the key used for each login is logged (`LogLevel VERBOSE`)
- sessions that stop responding are closed after 2 x 300 s; logins must finish within 30 s

Interactive shells, commands, `sftp`, `scp` and `rsync` over SSH keep working. Outgoing SSH from the host is not affected.

There are no variables to relax any of this.

## How it works

The role installs `/etc/ssh/sshd_config.d/00-harden.conf`, which loads before all other drop-ins:

- `PubkeyAuthentication no` is set globally. The user role's `Match User <name>` block re-enables it for that user: the user role is the allowlist.
- All other settings sit in a `Match all` block. When several `Match` blocks set the same keyword, sshd uses the first one, so no later drop-in can relax them. This includes the user role's `user_sshd_password_authentication: true` and cloud images' `50-cloud-init.conf` with `PasswordAuthentication yes`.

Before sshd is touched, the role:

1. **refuses to lock out Ansible** (lockout guard): the login user must have a `Match User` block with `PubkeyAuthentication yes`, and must not be root. Otherwise the role fails without changing anything.
2. validates the drop-in with `sshd -t`
3. checks the effective config for the login user with `sshd -T`. If it would lose key access, the previous drop-in is restored and sshd is not reloaded.

sshd is then **reloaded, not restarted**: open sessions, including Ansible's own connection, stay up.

## Requirements

- Debian 13 (trixie) with `openssh-server`
- The login user (normally `ansible`, from the bootstrap playbook) created by the user role with `user_sshd_config: true` (the default)
- `become: true`

## Role variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ssh_harden_login_user` | `""` | User Ansible logs in as, checked by the lockout guard. Empty means it is detected (`whoami` over the connection). |

## Clients

With `MaxAuthTries 1`, the client must offer the right key first. `ssh-agent` with several keys offers them one by one, so pin the key:

```
# ~/.ssh/config
Host vm-example
    HostName 192.168.1.10
    User alice
    IdentityFile ~/.ssh/alice
    IdentitiesOnly yes
```

For Ansible: `ansible_ssh_private_key_file` plus `ansible_ssh_common_args: -o IdentitiesOnly=yes`.

If you still get locked out, use the provider's console (Proxmox, Hetzner, Oracle Cloud), which does not go through SSH.

## Example

Run the user roles first, then harden:

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.user
      vars:
        user_name: alice
        user_password: "{{ vault_alice_password }}"
        user_ssh_authorized_keys:
          - "ssh-ed25519 AAAA... alice@laptop"
    - role: vladisadmin.infra.ssh_harden
```

The bootstrap playbook logs in with a password or as root, so run it before hardening, once per new machine.

## Testing

Molecule tests (Debian 13 container) check the effective sshd config per user with `sshd -T` and the lockout guard. They run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
