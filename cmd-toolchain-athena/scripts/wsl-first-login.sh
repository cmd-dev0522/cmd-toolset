#!/usr/bin/env bash
# WSL login bridge; no desktop and no Docker requirement for WSL.
set -euo pipefail
if ! grep -qi microsoft /proc/version; then
  echo "This entrypoint is only for WSL" >&2
  exit 2
fi
if [ ! -x /usr/local/bin/athena-account ]; then
  echo "Athena account bootstrap is not installed in this WSL rootfs" >&2
  exit 2
fi
exec /usr/local/bin/athena-account login
