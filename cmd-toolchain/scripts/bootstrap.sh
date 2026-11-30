#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if ! command -v mise >/dev/null || ! command -v pixi >/dev/null; then
    if command -v pacman >/dev/null; then
        sudo pacman -S --needed mise pixi
    else
        echo "Install mise and pixi using your OS-supported package manager, then rerun." >&2
        exit 1
    fi
fi
mise trust --yes "$PWD/mise.toml"
mise install
pixi install
pixi run check
