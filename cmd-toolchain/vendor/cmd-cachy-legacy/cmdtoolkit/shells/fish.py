from __future__ import annotations

from .base import ShellAdapter


class FishShellAdapter(ShellAdapter):
    name = "fish"

    def render(self):
        motd = self.context.command("motd")
        return f"""status is-interactive; or return
if set -q CMD_CACHY_FISH_INIT
    return
end
set -g CMD_CACHY_FISH_INIT 1
fish_add_path -g $HOME/.local/bin $HOME/.cargo/bin $HOME/.pixi/bin
if test -r /etc/profile.d/nix-daemon.fish
    source /etc/profile.d/nix-daemon.fish
end
command -q mise; and mise activate fish | source
command -q direnv; and direnv hook fish | source
command -q zoxide; and zoxide init fish | source
command -q thefuck; and thefuck --alias | source
command -q atuin; and atuin init fish | source
command -q starship; and starship init fish | source
command -q {motd}; and {motd}
"""
