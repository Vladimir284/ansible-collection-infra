#!/bin/sh
# Usage: self_signed.sh DIR NAME DAYS SAN
# Creates DIR/NAME.key once and a self-signed DIR/NAME.crt for it. An existing
# certificate stays while it fits the key and the SAN and has 30 days left.
# Prints "changed" when it wrote something.
set -eu
umask 077
base="$1/$2" name="$2" days="$3" san="$4"

if [ ! -s "$base.key" ]; then
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$base.key.new"
  mv "$base.key.new" "$base.key"
fi

if [ -s "$base.crt" ] \
  && [ "$(cat "$base.san" 2>/dev/null)" = "$san" ] \
  && openssl x509 -in "$base.crt" -noout -checkend 2592000 >/dev/null \
  && [ "$(openssl x509 -in "$base.crt" -noout -pubkey)" = "$(openssl pkey -in "$base.key" -pubout)" ]; then
  exit 0
fi

# CA:FALSE: a device that trusts this certificate trusts only this host.
openssl req -x509 -new -key "$base.key" -sha256 -days "$days" -subj "/CN=$name" \
  -addext "basicConstraints=critical,CA:FALSE" \
  -addext "keyUsage=critical,digitalSignature" \
  -addext "extendedKeyUsage=serverAuth" \
  -addext "subjectAltName=$san" \
  -out "$base.crt.new"
chmod 0644 "$base.crt.new"
mv "$base.crt.new" "$base.crt"
printf '%s\n' "$san" > "$base.san"
echo changed
