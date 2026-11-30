# syntax=docker/dockerfile:1
FROM docker.io/athenaos/core:latest
USER root
WORKDIR /
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN pacman -Syu --needed --noconfirm python atuin pixi mise nix git sudo     && pacman -Scc --noconfirm
ARG CMD_RELEASE
ARG CMD_WITH_SKILL_RUNTIMES=0
COPY cmd-toolchain/ /opt/cmd-toolset/releases/${CMD_RELEASE}/cmd-toolchain/
COPY cmd-toolchain-athena/ /opt/cmd-toolset/releases/${CMD_RELEASE}/cmd-toolchain-athena/
COPY cmd-toolchain-athena/user/athena-account /usr/local/bin/athena-account
RUN [[ "$CMD_RELEASE" =~ ^[a-f0-9]{40}$ ]]     && release="/opt/cmd-toolset/releases/$CMD_RELEASE"     && cd "$release/cmd-toolchain"     && export MISE_DATA_DIR="$release/.mise/data" MISE_CACHE_DIR="$release/.mise/cache" MISE_STATE_DIR="$release/.mise/state" MISE_CONFIG_DIR="$release/.mise/config"     && export MISE_RUSTUP_HOME="$release/.mise/rustup" MISE_CARGO_HOME="$release/.mise/cargo" RUSTUP_HOME="$release/.mise/rustup" CARGO_HOME="$release/.mise/cargo" RUSTUP_INIT_SKIP_PATH_CHECK=yes     && mise trust --yes "$PWD/mise.toml"     && mise install     && pixi install --locked     && if [ "$CMD_WITH_SKILL_RUNTIMES" = 1 ]; then mise exec -- pixi run --locked bash scripts/build-skill-runtimes.sh; fi     && mise exec -- node --version     && mise exec -- pnpm --version     && mise exec -- rustc --version     && find "$release" -type d -exec chmod a+rx {} +     && find "$release/cmd-toolchain/.pixi/envs/default/conda-meta" -maxdepth 1 -type f -name '*.json' -links 1 -exec chmod a+r {} +     && printf '%s\n' "$CMD_RELEASE" > "$release/.ready"     && ln -s "releases/$CMD_RELEASE" /opt/cmd-toolset/current     && for name in cmd-toolset cmd-toolset-cli cmd-toolchain cmd-toolset-runtime; do ln -s "/opt/cmd-toolset/current/cmd-toolchain/$name" "/usr/local/bin/$name"; done     && ln -s /usr/local/bin/cmd-toolset-cli /usr/local/bin/cmd-toolchain-athena     && chmod 755 /usr/local/bin/athena-account     && cmd-toolset-cli release     && cmd-toolset --check
ENV PYTHONDONTWRITEBYTECODE=1 ATHENA_TOOLCHAIN_ROLE=athena
USER 1002:1002
RUN HOME=/tmp cmd-toolset-cli control-status && HOME=/tmp cmd-toolset-cli doctor && HOME=/tmp cmd-toolset --check && HOME=/tmp cmd-toolset-runtime python --version && HOME=/tmp cmd-toolset-runtime node --version && HOME=/tmp cmd-toolset-runtime pnpm --version && HOME=/tmp cmd-toolset-runtime rustc --version
RUN if [ "$CMD_WITH_SKILL_RUNTIMES" = 1 ]; then HOME=/tmp cmd-toolset-runtime rea --version && HOME=/tmp cmd-toolset-runtime skills --version && HOME=/tmp cmd-toolset-runtime safe-anything --version && HOME=/tmp cmd-toolset-runtime cli-hub --version; fi
USER root
LABEL com.cmd.toolchain="athena" com.cmd.base="athenaos/core"
