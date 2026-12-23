#!/bin/sh
set -eu

# Do not run a mail listener without a mounted certificate and matching private key.
test -s /run/picho-mail/tls/fullchain.pem || {
  echo "picho-postfix: missing /run/picho-mail/tls/fullchain.pem" >&2
  exit 1
}
test -s /run/picho-mail/tls/privkey.pem || {
  echo "picho-postfix: missing /run/picho-mail/tls/privkey.pem" >&2
  exit 1
}
if [ ! -r /run/picho-mail/tls/privkey.pem ]; then
  echo "picho-postfix: TLS private key is not readable" >&2
  exit 1
fi

postfix check
exec /usr/sbin/postfix start-fg
