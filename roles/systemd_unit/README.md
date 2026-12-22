# vladisadmin.infra.systemd_unit

Runs your scripts on a schedule on Debian 13 (trixie), with a systemd service and timer per job: a cron replacement with logs in the journal.

All jobs of a host are one list, `systemd_unit_jobs`, usually in `host_vars/<host>.yml`.

## Example

```yaml
# host_vars/vm-db-01.yml
systemd_unit_jobs:
  - name: backup-nextcloud
    script: "{{ playbook_dir }}/scripts/backup-compose.sh"
    schedule: "*-*-* 02:00"
    environment:
      COMPOSE_FILE: /opt/nextcloud/docker-compose.yml
      BACKUP_DEST: /srv/backups/nextcloud
    packages: [rsync]

  - name: backup-gitea
    script: "{{ playbook_dir }}/scripts/backup-compose.sh"
    schedule: "*-*-* 02:30"
    environment:
      COMPOSE_FILE: /opt/gitea/docker-compose.yml
      BACKUP_DEST: /srv/backups/gitea

  - name: old-cleanup
    state: absent
```

```yaml
- hosts: all
  become: true
  roles:
    - role: vladisadmin.infra.systemd_unit
```

## Job keys

| Key | Default | Description |
|-----|---------|-------------|
| `name` | **required** | Name of the job, its script, service and timer. Letters, digits, `-` and `_`. |
| `state` | `present` | `absent` stops the job and removes its script, service and timer. |
| `script` | **required when present** | Script on the controller. Files ending in `.j2` are rendered as Ansible templates. |
| `schedule` | **required when present** | When to run: a systemd `OnCalendar` expression (see below). |
| `description` | the name | Shown in `systemctl status`. |
| `user` | `root` | User the script runs as. Must already exist (e.g. created by the user role). |
| `environment` | none | Optional environment variables for the script, for settings like paths, files and targets. Leave it out (or empty) when the script needs none. |
| `packages` | `[]` | Debian packages the script needs, installed before the job is set up. |

Unknown keys (typos like `shedule`) make the role fail.

### Schedules

| `schedule` | Runs |
|------------|------|
| `hourly` / `daily` / `weekly` | at the start of every hour / day (00:00) / Monday 00:00 |
| `*-*-* 03:00` | every day at 03:00 |
| `Mon..Fri *-*-* 07:30` | weekdays at 07:30 |
| `*-*-* *:00/15` | every 15 minutes |
| `*-*-01 04:00` | the 1st of every month at 04:00 |

Check an expression on any Debian host with `systemd-analyze calendar "<expression>"`; the role does the same and fails on invalid ones.

### Environment in scripts

`environment` is optional: the role sets no variables of its own, and a job without `environment` runs its script with systemd's minimal default environment. A script that needs no settings works as it is:

```yaml
  - name: apt-cleanup
    script: "{{ playbook_dir }}/scripts/apt-cleanup.sh"
    schedule: weekly
```

When a script does take settings, read them with a default or fail clearly when one is missing:

```bash
#!/bin/bash
set -euo pipefail
COMPOSE_FILE="${COMPOSE_FILE:?COMPOSE_FILE not set}"   # required
BACKUP_DEST="${BACKUP_DEST:-/srv/backups}"             # default
```

Values may contain spaces, quotes and `%`; the role escapes them for systemd.

## What the role creates

| File | Content |
|------|---------|
| `/usr/local/libexec/systemd_unit/<name>` | the script (root-owned, `0755`, not in `PATH`) |
| `/etc/systemd/system/<name>.service` | runs the script once (`Type=oneshot`) as `user` with `environment` |
| `/etc/systemd/system/<name>.timer` | starts the service on `schedule`; enabled at boot |

- `Persistent=true`: a run missed while the host was off happens after boot.
- Runs never overlap: while a run is still going, the timer does not start another.
- A changed schedule restarts the timer; a changed script is used from the next run.

## Safety

The role installs each script and sets up its service and timer. What the script itself does (the directories it uses, its logging, its error handling and so on) is up to you: the role does not inspect script contents. A script that fails shows up in `systemctl --failed` and the journal.

The role checks all jobs before changing anything and fails with a clear message on:

- duplicate or invalid names, unknown keys, a missing `script` or `schedule`
- invalid schedules, users that do not exist
- names of units it did not create (for example `ssh` or `systemd-journald`): every unit it writes starts with `# Managed by vladisadmin.infra.systemd_unit`, and units without that line are never overwritten or removed

Jobs that are not in the list are never touched. To remove a job, set `state: absent` (you can delete the item after the next run).

## Day-to-day commands

```bash
systemctl list-timers                     # next and last run of every job
journalctl -u backup-gitea                # output of a job
systemctl start backup-gitea.service      # run a job now (waits until it finishes)
systemctl --failed                        # jobs whose last run failed
```

## Requirements

- Debian 13 (trixie) with systemd
- `become: true`

## Testing

Molecule tests (Debian 13 container) run jobs as root and as another user, a templated script, jobs without any environment, `state: absent`, and the refusal of invalid input. They run automatically in GitHub Actions on every push and pull request. See `molecule/default/`.

## License

MIT
