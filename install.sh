#!/usr/bin/env bash
# One installation per Arch machine; build and run as the designated maintainer.
set -Eeuo pipefail
umask 022
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
prefix=/opt/cmd-toolset
bin=/usr/local/bin
mode=install
test_prefix=false
with_skill_runtimes=false
while (($#)); do
    case "$1" in
        --plan) mode=plan ;;
        --with-skill-runtimes) with_skill_runtimes=true ;;
        --update) mode=update ;;
        --rollback) mode=rollback ;;
        --migrate-user) mode=migrate ;;
        --test-prefix) shift; prefix="${1:?Missing test prefix}"; test_prefix=true ;;
        --help|-h)
            echo "Usage: ./install.sh [--plan|--update|--rollback|--migrate-user] [--with-skill-runtimes]"
            echo "Test without system changes: ./install.sh --test-prefix /absolute/temporary/path"
            exit 0 ;;
        *) echo "Unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done
[[ "$prefix" = /* && "$prefix" != / && "$prefix" != *$'\n'* ]] || exit 2
if $test_prefix; then bin="$prefix/bin"; fi
if [[ "$(id -u)" = 0 ]]; then
    echo "Run as the designated ordinary user, not root. Administrative steps prompt separately." >&2
    exit 1
fi
command -v pacman >/dev/null || { echo "Arch-based systems only." >&2; exit 1; }
# Restrict OS based on os-release, not just a coincidentally installed pacman.
grep -Eq '^(ID|ID_LIKE)=("?)(arch|archlinux|cachyos|cachy|endeavouros|endeavour|athena|athenaos|manjaro|garuda)([ "]+|$)' /etc/os-release ||
    { echo "Unsupported OS: requires Arch Linux or derivative." >&2; exit 1; }

migrate_user() {
    local name link target
    [[ -x "$bin/cmd-toolset" && -x "$bin/cmd-toolset-cli" ]] || { echo "Install shared CMD Toolset first." >&2; return 1; }
    [[ ! -L "$HOME/.local/bin" ]] || { echo "Review symlinked user bin directory manually." >&2; return 1; }
    for name in cmd-toolset cmd-toolset-cli cmd-toolchain; do
        link="$HOME/.local/bin/$name"
        if [[ -L "$link" ]]; then
            target="$(readlink "$link")"
            if [[ "$target" = "$bin/$name" ]]; then continue; fi
            if [[ "$target" = */cmd-toolchain/"$name" || "$target" = */cmd-toolset/venv/bin/"$name" ]]; then
                ln -sfn -- "$bin/$name" "$link"
                echo "Migrated $link"
            else
                echo "Review PATH shadow manually: $link"
            fi
        elif [[ -e "$link" ]]; then
            echo "Review existing local command manually: $link"
        fi
    done
    echo "Verify with: type -a cmd-toolset cmd-toolset-cli"
}
if [[ "$mode" = migrate ]]; then
    $test_prefix && { echo "Migration is disabled for test prefixes."; exit 2; }
    migrate_user; exit
fi

if [[ "$mode" = plan ]]; then
    printf 'Shared prefix: %s\nCommand directory: %s\nMaintainer: %s\n' "$prefix" "$bin" "$(id -un)"
    echo "Install missing host packages (git, mise, pixi); build pinned Pixi and Mise environments."
    echo "Verify release; atomically switch current; retain previous release for rollback."
    echo "No repository provisioning or full system upgrade is performed by this installer."
    exit
fi

if [[ "$mode" != rollback ]]; then
    missing=()
    for name in git mise pixi; do
        command -v "$name" >/dev/null || missing+=("$name")
    done
    if ((${#missing[@]})); then
        $test_prefix && { echo "Missing bootstrap prerequisites: ${missing[*]}"; exit 1; }
        sudo pacman -S --needed "${missing[@]}"
    fi
    [[ -z "$(git -C "$root" status --porcelain --untracked-files=no)" ]] ||
        { echo "Commit tracked changes before publishing a shared release." >&2; exit 1; }
    if [[ "$mode" = update ]]; then git -C "$root" pull --ff-only; fi
fi
if [[ ! -d "$prefix" ]]; then
    if $test_prefix; then mkdir -p "$prefix" "$bin"
    else sudo install -d -m 0755 -o "$(id -u)" -g "$(id -g)" "$prefix"; fi
fi
[[ ! -L "$prefix" && -O "$prefix" && -w "$prefix" ]] ||
    { echo "Shared prefix must be owned by the designated maintainer." >&2; exit 1; }
[[ "$(stat -c %a "$prefix")" = 755 ]] || { echo "Shared prefix must be mode 0755." >&2; exit 1; }
mkdir -p "$prefix/releases"
[[ ! -L "$prefix/releases" ]] || exit 1
exec 9>"$prefix/.install.lock"
flock -x 9

switch_link() {
    local name="$1" target="$2"
    local temp="$prefix/.$name.$$"
    [[ "$target" =~ ^releases/[a-f0-9]{40}$ && -f "$prefix/$target/.ready" ]] || return 1
    ln -s -- "$target" "$temp"
    mv -Tf -- "$temp" "$prefix/$name"
}
if [[ "$mode" = rollback ]]; then
    [[ -L "$prefix/previous" && -L "$prefix/current" ]] || { echo "No previous release." >&2; exit 1; }
    old="$(readlink "$prefix/current")"; prev="$(readlink "$prefix/previous")"
    switch_link current "$prev"; switch_link previous "$old"
    echo "Rolled back to $prev"; exit
fi

# Preserve an opted-in shared skill runtime across ordinary upgrades.
if [[ -f "$prefix/current/cmd-toolchain/.skill-runtimes/.ready" ]]; then
    with_skill_runtimes=true
fi
sha="$(git -C "$root" rev-parse HEAD)"
relative="releases/$sha"
release="$prefix/$relative"
if [[ ! -f "$release/.ready" ]]; then
    [[ ! -e "$release" ]] || { echo "Incomplete release exists: $release; inspect before retrying." >&2; exit 1; }
    mkdir "$release"
    trap 'echo "Build failed; active version unchanged. Inspect $release." >&2' ERR
    git -C "$root" archive HEAD | tar -x -C "$release"
    (
        cd "$release/cmd-toolchain"
        # Shared runtime locations are isolated from every user's home and PATH.
        export MISE_DATA_DIR="$release/.mise/data"
        export MISE_CACHE_DIR="$release/.mise/cache"
        export MISE_STATE_DIR="$release/.mise/state"
        export MISE_CONFIG_DIR="$release/.mise/config"
        export MISE_RUSTUP_HOME="$release/.mise/rustup"
        export MISE_CARGO_HOME="$release/.mise/cargo"
        export RUSTUP_HOME="$MISE_RUSTUP_HOME"
        export CARGO_HOME="$MISE_CARGO_HOME"
        export RUSTUP_INIT_SKIP_PATH_CHECK=yes
        mise trust --yes "$PWD/mise.toml"
        mise install
        mise exec -- node --version
        mise exec -- pnpm --version
        mise exec -- rustc --version
        [[ "$(realpath "$(mise where rust)")" = "$release/"* ]] ||
            { echo "Rust points outside the release." >&2; exit 1; }
        pixi install --locked
        pixi run --locked check >/dev/null
        pixi run --locked cli version
        pixi run --locked cli catalog list --group security >/dev/null
        pixi run --locked cli kali list >/dev/null
        if $with_skill_runtimes; then
            mise exec -- pixi run --locked bash scripts/build-skill-runtimes.sh
        fi
    )
    # Keep environments at their final path: no relocation of Pixi prefixes.
    find "$release" -type d -exec chmod a+rx {} +
    # Pixi generates private, single-link conda-forge package metadata.
    # These are public package records, not user credentials.
    meta="$release/cmd-toolchain/.pixi/envs/default/conda-meta"
    if [[ -d "$meta" ]]; then
        find "$meta" -maxdepth 1 -type f -name '*.json' -links 1 -user "$(id -u)" -exec chmod a+r {} +
    fi
    # Files installed with umask 022 must be readable by other users.
    if find "$release/cmd-toolchain/.pixi/envs/default" -type f ! -perm -004 -print -quit | grep -q .; then
        echo "Shared Pixi environment contains private files; refusing publication." >&2; exit 1
    fi
    printf '%s\n' "$sha" >"$release/.ready"
fi
if $with_skill_runtimes && [[ ! -f "$release/cmd-toolchain/.skill-runtimes/.ready" ]]; then
    echo "This release has no built skill runtimes; build a new committed release with --with-skill-runtimes." >&2
    exit 1
fi
# Check collisions before publishing. Never overwrite unrelated commands.
for name in cmd-toolset cmd-toolset-cli cmd-toolchain cmd-toolset-runtime; do
    dest="$bin/$name"; target="$prefix/current/cmd-toolchain/$name"
    if [[ -e "$dest" || -L "$dest" ]]; then
        [[ -L "$dest" && "$(readlink "$dest")" = "$target" ]] ||
            { echo "Unrelated command exists: $dest; refusing overwrite." >&2; exit 1; }
    fi
done
for name in cmd-toolset cmd-toolset-cli cmd-toolchain cmd-toolset-runtime; do
    dest="$bin/$name"; target="$prefix/current/cmd-toolchain/$name"
    if [[ ! -L "$dest" ]]; then
        if $test_prefix; then ln -s -- "$target" "$dest"
        else sudo ln -s -- "$target" "$dest"; fi
    fi
done
if [[ -L "$prefix/current" ]]; then
    old="$(readlink "$prefix/current")"
    [[ "$old" = "$relative" ]] || switch_link previous "$old"
fi
switch_link current "$relative"
trap - ERR
echo "Installed shared version $sha"
if ! $test_prefix; then migrate_user; fi
