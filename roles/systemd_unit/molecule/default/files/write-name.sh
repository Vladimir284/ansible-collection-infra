#!/bin/sh
# Test job that needs no environment variables: the output file is named
# after the job (the script is installed as /usr/local/libexec/systemd_unit/<name>).
set -eu
printf 'user=%s\n' "$(id -un)" > "/tmp/$(basename "$0").out"
