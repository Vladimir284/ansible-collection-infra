#!/bin/sh
# Test job: write who ran it and the environment it got.
set -eu
printf 'user=%s\ngreeting=%s\n' "$(id -un)" "${GREETING:-none}" > "${MARKER_FILE:?MARKER_FILE not set}"
