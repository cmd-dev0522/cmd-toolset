"""Safe package install plan (dry-run unless --apply)."""
import re
import shutil
import subprocess

VALID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.+_-]*$")

def command(profile, packages, provider=None):
    target = provider or profile.provider
    if target not in ("nix", "pacman"):
        raise ValueError("Invalid provider")
    if target == "pacman" and profile.family != "arch":
        raise ValueError("pacman only applies to Arch-family hosts")
    if not packages or len(packages) > 48 or any(not VALID.fullmatch(x) for x in packages):
        raise ValueError("Provide 1-48 valid package names")
    if target == "pacman":
        return ["sudo", "pacman", "-S", "--needed", *packages]
    return ["nix", "profile", "install", *["nixpkgs#" + x for x in packages]]

def execute(argv, *, apply=False):
    if not apply:
        return {"executed": False, "argv": argv, "reason": "dry-run; pass --apply"}
    if shutil.which(argv[0]) is None:
        raise RuntimeError(argv[0] + " is not available; bootstrap that package manager first")
    result = subprocess.run(argv, check=False)
    if result.returncode:
        message = "Installer returned " + str(result.returncode)
        if "pacman" in argv[:2]:
            message += (
                ". Pacman failed; review the error output above. "
                "If package or .sig downloads returned HTTP 404, mirrors and "
                "the local sync database may be out of step. On CachyOS, "
                "review a separate 'sudo cachyos-rate-mirrors' followed by "
                "'sudo pacman -Syu' before retrying this installation. "
                "CMD Toolset will not change mirrors, disable signatures, "
                "or run a system upgrade automatically."
            )
        raise RuntimeError(message)
    return {"executed": True, "argv": argv, "status": result.returncode}
