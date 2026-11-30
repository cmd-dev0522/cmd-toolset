from __future__ import annotations

from .base import ShellAdapter


class ZshShellAdapter(ShellAdapter):
    name = "zsh"

    def render(self):
        motd = self.context.command("motd")
        return f"""[[ -o interactive ]] || return 0
[[ -n ${{CMD_CACHY_ZSH_INIT:-}} ]] && return 0
CMD_CACHY_ZSH_INIT=1
export PATH=\"$HOME/.local/bin:$HOME/.cargo/bin:$HOME/.pixi/bin:$PATH\"
[[ -r /etc/profile.d/nix-daemon.sh ]] && source /etc/profile.d/nix-daemon.sh
(( $+commands[mise] )) && eval \"$(mise activate zsh)\"
(( $+commands[direnv] )) && eval \"$(direnv hook zsh)\"
(( $+commands[zoxide] )) && eval \"$(zoxide init zsh)\"
(( $+commands[thefuck] )) && eval \"$(thefuck --alias)\"
(( $+commands[atuin] )) && eval \"$(atuin init zsh)\"
(( $+commands[starship] )) && eval \"$(starship init zsh)\"
command -v {motd} >/dev/null 2>&1 && {motd}
"""
