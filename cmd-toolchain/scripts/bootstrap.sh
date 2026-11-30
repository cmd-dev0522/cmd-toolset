#!/usr/bin/env bash
# Compatibility entrypoint: the root installer is the only production installer.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
exec "$root/install.sh" "$@"
