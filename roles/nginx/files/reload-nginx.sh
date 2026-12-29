#!/bin/sh
# Managed by vladisadmin.infra.nginx
# Certbot runs this after a renewal, so nginx uses the new certificate.
set -e
nginx -t -q
systemctl reload nginx
