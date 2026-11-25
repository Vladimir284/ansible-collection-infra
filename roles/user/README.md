# vladisadmin.infra.user

Creates a local user on Debian 13 (trixie) and optionally:

- pushes SSH public keys to `~/.ssh/authorized_keys`
- adds the user to the `sudo` group
- grants passwordless sudo via `/etc/sudoers.d/<user>`
- restricts the user's SSH login to public key only via `/etc/ssh/sshd_config.d/50-user-<user>.conf`

All optional settings are reversible: setting a flag back to `false` removes the corresponding file or group membership.

## Requirements

- Debian 13 (trixie)
- `openssh-server` installed when `user_sshd_pubkey_only: true`
- Collection `ansible.posix` (installed automatically as a dependency of `vladisadmin.infra`)
- `become: true`

## Role variables

| Variable | Default | Description |
|----------|---------|-------------|
| `user_name` | **required** | Name of the user. |
| `user_shell` | `/bin/bash` | Login shell. |
| `user_create_home` | `true` | Create the home directory. Required for SSH keys. |
| `user_groups` | `[]` | Additional groups (appended, existing memberships kept). |
| `user_password` | `""` | Pre-hashed password. Empty means no password is set. |
| `user_ssh_authorized_keys` | `[]` | Public keys to push. Empty means none are pushed. |
| `user_ssh_authorized_keys_exclusive` | `false` | Remove keys not listed in `user_ssh_authorized_keys`. |
| `user_sudo` | `true` | Add the user to the `sudo` group. |
| `user_sudo_nopasswd` | `false` | Passwordless sudo via `/etc/sudoers.d/<user>`. |
| `user_sshd_pubkey_only` | `false` | `Match User` block with `PubkeyAuthentication yes` and `PasswordAuthentication no`. |

> With `user_sudo: true` and no `user_password`, the user is in the `sudo` group but has no password to enter, so sudo is only usable together with `user_sudo_nopasswd: true`.

Generate a password hash with `mkpasswd -m sha-512` or `"{{ 'secret' | password_hash('sha512') }}"`, and keep it in Ansible Vault.

## Example playbooks

Regular admin user with a password and an SSH key:

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.user
      vars:
        user_name: alice
        user_password: "{{ vault_alice_password_hash }}"
        user_ssh_authorized_keys:
          - "ssh-ed25519 AAAA... alice@laptop"
        user_sshd_pubkey_only: true
```

Ansible automation user:

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.user
      vars:
        user_name: ansible
        user_sudo: false
        user_sudo_nopasswd: true
        user_ssh_authorized_keys:
          - "ssh-ed25519 AAAA... ansible@controller"
        user_ssh_authorized_keys_exclusive: true
        user_sshd_pubkey_only: true
```

## Testing

```bash
cd roles/user
molecule test
```

## License

MIT
