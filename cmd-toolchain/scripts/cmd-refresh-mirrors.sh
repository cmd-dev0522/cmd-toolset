#!/usr/bin/env bash
# Refresh CachyOS + Arch mirrors only. No package database sync or upgrade.
# Interactive: sudo bash /home/cmd/Projects/cmd-toolset/cmd-toolchain/scripts/cmd-refresh-mirrors.sh
# Explicit:    sudo bash /home/cmd/Projects/cmd-toolset/cmd-toolchain/scripts/cmd-refresh-mirrors.sh --country PH
# Strict:      sudo bash /home/cmd/Projects/cmd-toolset/cmd-toolchain/scripts/cmd-refresh-mirrors.sh --country PH --strict
set -Eeuo pipefail

usage() {
    cat <<'HELP'
CMD Toolset - Arch/CachyOS mirror refresh

Usage:
  cmd-refresh-mirrors.sh                 Prompt for country and mirror scope
  cmd-refresh-mirrors.sh --country CC    Start mirror ranking in country CC (neighbors allowed)
  cmd-refresh-mirrors.sh --country CC --strict
                                        Use mirrors from CC only
  cmd-refresh-mirrors.sh --auto          Use vendor geolocation detection
  cmd-refresh-mirrors.sh --help          Show this help

CC is a 2-letter country code: PH=Philippines, SG=Singapore,
JP=Japan, HK=Hong Kong, TW=Taiwan, AU=Australia, US=United States.

The country sets RATE_MIRRORS_ENTRY_COUNTRY; --strict also sets
RATE_MIRRORS_INCLUDE_COUNTRIES. Strict mode may fail if the selected
country has no usable mirrors. Existing mirror lists are backed up and
restored on failure. No pacman sync, package install, or system upgrade.
HELP
}

country=''
strict=false
auto=false
country_supplied=false
while (($#)); do
    case "$1" in
        --country)
            if (($# < 2)); then
                printf 'Missing country after --country.\n' >&2
                exit 2
            fi
            country="$2"
            country_supplied=true
            shift 2
            ;;
        --strict)
            strict=true
            shift
            ;;
        --auto)
            auto=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            printf 'Unknown option: %s\n' "$1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ "$auto" == true && ("$country_supplied" == true || "$strict" == true) ]]; then
    printf 'Use --auto alone or choose a country, not both.\n' >&2
    exit 2
fi

if [[ "$auto" != true && "$country_supplied" != true ]]; then
    if [[ ! -r /dev/tty ]]; then
        printf 'No interactive terminal. Pass --country CC or --auto.\n' >&2
        exit 2
    fi
    printf 'Country code (PH Philippines, SG Singapore, JP Japan, AU Australia) [PH]: ' >/dev/tty
    IFS= read -r country </dev/tty || exit 2
    country="${country:-PH}"
    printf 'Only use mirrors located in that country? [y/N]: ' >/dev/tty
    IFS= read -r scope </dev/tty || exit 2
    case "${scope,,}" in
        y|yes) strict=true ;;
        ''|n|no) strict=false ;;
        *) printf 'Answer y or n for country-only restriction.\n' >&2; exit 2 ;;
    esac
fi

if [[ "$auto" != true ]]; then
    country="${country^^}"
    if [[ ! "$country" =~ ^[A-Z]{2}$ ]]; then
        printf 'Invalid country code: %s (use two letters, e.g., PH or SG).\n' "$country" >&2
        exit 2
    fi
    export RATE_MIRRORS_ENTRY_COUNTRY="$country"
    if [[ "$strict" == true ]]; then
        export RATE_MIRRORS_INCLUDE_COUNTRIES="$country"
        printf 'Mirror country: %s (strict, no other countries)\n' "$country"
    else
        unset RATE_MIRRORS_INCLUDE_COUNTRIES
        printf 'Mirror entry country: %s (neighbors and faster mirrors permitted)\n' "$country"
    fi
else
    unset RATE_MIRRORS_ENTRY_COUNTRY RATE_MIRRORS_INCLUDE_COUNTRIES
    printf 'Mirror country: automatic detection\n'
fi

if (( EUID != 0 )); then
    printf 'Root access required. Run this script in your own terminal with sudo.\n' >&2
    exit 1
fi

if ! command -v cachyos-rate-mirrors >/dev/null 2>&1; then
    printf 'cachyos-rate-mirrors is not installed. No files changed.\n' >&2
    exit 1
fi

mirror_dir=/etc/pacman.d
stamp="$(date +%Y%m%d-%H%M%S)"
backup_dir="/var/backups/cmd-toolset/mirrors-${stamp}"
mkdir -p -- "$backup_dir"

names=(mirrorlist cachyos-mirrorlist cachyos-v3-mirrorlist cachyos-v4-mirrorlist)
for name in "${names[@]}"; do
    if [[ -f "$mirror_dir/$name" ]]; then
        cp -a -- "$mirror_dir/$name" "$backup_dir/$name"
    fi
done
printf 'Backed up existing mirror lists to: %s\n' "$backup_dir"

restore_mirrors() {
    printf 'Mirror update failed or was invalid. Restoring backup...\n' >&2
    for name in "${names[@]}"; do
        if [[ -f "$backup_dir/$name" ]]; then
            cp -a -- "$backup_dir/$name" "$mirror_dir/$name"
        else
            rm -f -- "$mirror_dir/$name"
        fi
    done
}

# The vendor helper ranks the Arch and CachyOS mirrors and prepares v3/v4.
if ! cachyos-rate-mirrors; then
    restore_mirrors
    exit 1
fi

for name in "${names[@]}"; do
    path="$mirror_dir/$name"
    if [[ ! -s "$path" ]] || ! grep -Eq '^Server[[:space:]]*=[[:space:]]*https://' "$path"; then
        printf 'No valid HTTPS server found in %s\n' "$path" >&2
        restore_mirrors
        exit 1
    fi
done

printf '\nUpdated mirror lists (top three of each):\n'
for name in "${names[@]}"; do
    printf '\n%s\n' "$mirror_dir/$name"
    grep '^Server[[:space:]]*=' "$mirror_dir/$name" | head -3 || true
done
printf '\nMirror ranking completed. Backup: %s\n' "$backup_dir"
printf 'No packages were installed, no database was synced, and no system upgrade was run.\n'
