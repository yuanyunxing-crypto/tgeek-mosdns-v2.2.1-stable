#!/bin/sh
set -eu
cd "$(dirname "$0")"
# Verify the dispatcher before invoking it.
sha256sum -c SHA256SUMS >/dev/null
exec sh setup.sh
