from __future__ import annotations

from .base import ShellAdapter


class BashShellAdapter(ShellAdapter):
    name = "bash"

    def render(self):
        motd = self.context.command("motd")
        return f"""[[ $- == *i* ]] || return 0
[[ -n ${{CMD_CACHY_BASH_INIT:-}} ]] && return 0
CMD_CACHY_BASH_INIT=1
export PATH=\"$HOME/.local/bin:$HOME/.cargo/bin:$HOME/.pixi/bin:$PATH\"
[[ -r /etc/profile.d/nix-daemon.sh ]] && . /etc/profile.d/nix-daemon.sh
command -v mise >/dev/null 2>&1 && eval \"$(mise activate bash)\"
command -v direnv >/dev/null 2>&1 && eval \"$(direnv hook bash)\"
command -v zoxide >/dev/null 2>&1 && eval \"$(zoxide init bash)\"
command -v thefuck >/dev/null 2>&1 && eval \"$(thefuck --alias)\"
command -v atuin >/dev/null 2>&1 && eval \"$(atuin init bash)\"
command -v starship >/dev/null 2>&1 && eval \"$(starship init bash)\"
command -v {motd} >/dev/null 2>&1 && {motd}
"""
