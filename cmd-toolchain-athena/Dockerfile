# syntax=docker/dockerfile:1
# Athena Core + unified CMD Toolchain + Athena-specific CLI.
FROM docker.io/athenaos/core:latest
USER root
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN pacman -Syu --needed --noconfirm python atuin pixi mise nix git \
    && pacman -Scc --noconfirm
COPY cmd-toolchain/ /opt/cmd-toolchain/
COPY cmd-toolchain-athena/ /opt/cmd-toolchain-athena/
COPY cmd-toolchain-athena/user/athena-account /usr/local/bin/athena-account
RUN chmod 755 /usr/local/bin/athena-account /opt/cmd-toolchain/cmd-toolset /opt/cmd-toolchain/cmd-toolset-cli \
    /opt/cmd-toolchain/cmd-toolchain /opt/cmd-toolchain-athena/cmd-toolchain-athena \
    && ln -sf /opt/cmd-toolchain/cmd-toolset /usr/local/bin/cmd-toolset \
    && ln -sf /opt/cmd-toolchain/cmd-toolset-cli /usr/local/bin/cmd-toolset-cli \
    && ln -sf /opt/cmd-toolchain/cmd-toolchain /usr/local/bin/cmd-toolchain \
    && ln -sf /opt/cmd-toolchain-athena/cmd-toolchain-athena /usr/local/bin/cmd-toolchain-athena
ENV PYTHONDONTWRITEBYTECODE=1 ATHENA_TOOLCHAIN_ROLE=athena
LABEL com.cmd.toolchain="athena" com.cmd.base="athenaos/core"
