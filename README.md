# vladisadmin.infra

[![Lint](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/lint.yml/badge.svg)](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/lint.yml)
[![Molecule](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/molecule.yml/badge.svg)](https://github.com/Vladimir284/ansible-collection-infra/actions/workflows/molecule.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A collection of Ansible roles for infrastructure provisioning and configuration.

## Roles

| Role | Description |
|------|-------------|
| [user](roles/user/README.md) | Create a user with optional SSH keys, sudo / passwordless sudo and key-only SSH login. |

Each role has its own `README.md` in `roles/<role_name>/` with variables and examples.

## Installation

Requires `ansible-core >= 2.16`. Roles target **Debian 13 (trixie)**.

Add the collection to your project's `requirements.yml`:

```yaml
collections:
  - name: https://github.com/Vladimir284/ansible-collection-infra.git
    type: git
    version: v0.1.0   # tag, branch or commit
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

```bash
pip install ansible-core ansible-lint yamllint molecule "molecule-plugins[docker]" pre-commit
pre-commit install
```

- Create a new role: `cd roles && ansible-galaxy role init <role_name>`
- Lint: `yamllint . && ansible-lint`
- Test a role: `cd roles/<role_name> && molecule test`
- Release: bump `version` in `galaxy.yml`, update `CHANGELOG.md`, then push a matching tag (`v1.2.3`).

## License

[MIT](LICENSE)