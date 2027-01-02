#!/bin/bash

set -o errexit
set -o pipefail
set -o nounset
# set -o xtrace

MITMPROXY_PATH="/home/mitmproxy/.mitmproxy"

if [ -f "$MITMPROXY_PATH/mitmproxy-ca.pem" ]; then
  f="$MITMPROXY_PATH/mitmproxy-ca.pem"
else
  f="$MITMPROXY_PATH"
fi
gid=$(stat -c "%g" "$f")
if ! getent group "$gid" >/dev/null; then
  # `usermod -g` only accepts existing groups, so give the mitmproxy group this id first.
  groupmod -g "$gid" mitmproxy
fi
usermod -o \
    -u $(stat -c "%u" "$f") \
    -g "$gid" \
    mitmproxy \
    >/dev/null  # hide "usermod: no changes"

if [[ "$1" = "mitmdump" || "$1" = "mitmproxy" || "$1" = "mitmweb" ]]; then
  # Drop privileges if we are starting one of the mitmproxy tools.
  # Set HOME to /home/mitmproxy for config dir fix (mitmproxy/mitmproxy#7597)
  exec env HOME=/home/mitmproxy gosu mitmproxy "$@"
else
  exec "$@"
fi
