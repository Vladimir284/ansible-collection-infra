# vladisadmin.infra.user

Creates a local user on Debian 13 (trixie) and optionally:

- pushes SSH public keys to `~/.ssh/authorized_keys`
- adds the user to the `sudo` group
- grants passwordless sudo via `/etc/sudoers.d/<user>`
- controls the user's SSH login methods via `/etc/ssh/sshd_config.d/50-user-<user>.conf` (public key always allowed, password login disabled by default)

All optional settings are reversible: setting a flag back to `false` removes the corresponding file or group membership.

## Requirements

- Debian 13 (trixie)
- `openssh-server` installed (default `user_sshd_config: true`)
- Collection `ansible.posix` (installed automatically as a dependency of `vladisadmin.infra`)
- `become: true`

## Role variables

| Variable | Default | Description |
|----------|---------|-------------|
| `user_name` | **required** | Name of the user. |
| `user_shell` | `/bin/bash` | Login shell. |
| `user_create_home` | `true` | Create the home directory. Required for SSH keys. |
| `user_groups` | `[]` | Additional groups (appended, existing memberships kept). |
| `user_password` | `changeme` | Plaintext password, hashed by the role. **Store it in Ansible Vault.** Empty means no password is set. |
| `user_ssh_authorized_keys` | `[]` | Public keys to push. Empty means none are pushed. |
| `user_ssh_authorized_keys_exclusive` | `false` | Remove keys not listed in `user_ssh_authorized_keys`. |
| `user_sudo` | `true` | Add the user to the `sudo` group. |
| `user_sudo_nopasswd` | `false` | Passwordless sudo via `/etc/sudoers.d/<user>`. |
| `user_sshd_config` | `true` | Manage the `Match User` drop-in for this user. `false` removes it. |
| `user_sshd_password_authentication` | `false` | Allow SSH password login for this user. Public key login is always allowed. |

With the defaults and no `user_ssh_authorized_keys`, the user cannot log in over SSH at all (only locally / via `su`).

On hosts hardened by the [ssh_harden](../ssh_harden/README.md) role, this role's `Match User` block is what allows the user to log in with a key (`user_sshd_config: false` means no SSH login at all), and `user_sshd_password_authentication` has no effect: password login stays off.

### Password and Ansible Vault

> **Warning:** the default `user_password: changeme` is a placeholder. The role **fails** while it is in use, so always override it with a value from Ansible Vault (or `""` for no password).

Keep the real password in an encrypted vars file:

```bash
ansible-vault create group_vars/all/vault.yml
# vault_alice_password: "S3cure-Passw0rd"
```

and reference it:

```yaml
user_password: "{{ vault_alice_password }}"
```

The role hashes the password with SHA-512 using a per-host salt, so re-runs are idempotent and changing the vault value updates the password. On Python 3.13+ controllers, `password_hash` needs `passlib` (`pip install passlib`).

Set `user_password: ""` for accounts without a password (for example a key-only automation user). With `user_sudo: true` and no password, sudo is only usable together with `user_sudo_nopasswd: true`.

## Example playbooks

Regular admin user with a password and an SSH key:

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
```

Ansible automation user:

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.user
      vars:
        user_name: ansible
        user_password: ""
        user_sudo: false
        user_sudo_nopasswd: true
        user_ssh_authorized_keys:
          - "ssh-ed25519 AAAA... ansible@controller"
        user_ssh_authorized_keys_exclusive: true
```

## Testing

Molecule tests (Debian 13 container) run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
