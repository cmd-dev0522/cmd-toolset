"""CMD CachyOS guarded Hyprland rice lifecycle.

Safe defaults: read-only planning, no guessed uninstallers, no changes without
a supported Btrfs/Snapper rollback path. A root-owned login watchdog handles
delayed verification and schedules rollback on failed graphical startup.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import hashlib
import os
import pwd
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

RICES = {
    "hyprland_illogical_impulse": "end4",
    "hyprland_ryoku": "ryoku",
    "hyprland_caelestia": "caelestia",
    "hyprland_ambxst": "ambxst",
    "hyprland_custom_rice": "custom",
}
HOME_PATHS = (
    ".config/hypr", ".config/quickshell", ".config/caelestia",
    ".config/waybar", ".config/rofi", ".config/wofi",
    ".config/hyprlock", ".config/hypridle", ".config/kitty",
    ".config/fuzzel", ".config/autostart", ".config/systemd/user",
    ".local/share/ambxst", ".local/state/ryoku",
)
STATE = Path("/var/lib/cmd-cachyos-stack/rice-lifecycle.json")
WATCHDOG_SOURCE = Path(__file__).with_name("rice_watchdog.py")
WATCHDOG_DEST = Path("/usr/local/libexec/cmd-cachyos-rice-watchdog.py")
SYSTEM_SERVICE = Path("/etc/systemd/system/cmd-cachyos-rice-check.service")
SYSTEM_TIMER = Path("/etc/systemd/system/cmd-cachyos-rice-check.timer")
SESSION_DIR = Path("/usr/share/wayland-sessions")


class RiceSafetyError(RuntimeError):
    """A rice operation cannot proceed without a safe, verifiable rollback."""


def execute(command, *, check=True, user=None, capture=True):
    actual = list(map(str, command))
    if user and os.geteuid() == 0 and user != "root":
        actual = ["runuser", "-u", user, "--", *actual]
    return subprocess.run(
        actual, check=check, text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
    )


def root_fstype():
    result = execute(["findmnt", "-n", "-o", "FSTYPE", "--target", "/"], check=False)
    return (result.stdout or "").strip() if result.returncode == 0 else ""


def rollback_capabilities():
    """Fail closed for overlay roots, unsupported rollback layouts or missing tools."""
    messages = []
    filesystem = root_fstype()
    if filesystem != "btrfs":
        messages.append(f"root filesystem is {filesystem or "unknown"}, not Btrfs")
    if not shutil.which("snapper"):
        messages.append("snapper executable unavailable")
    if not Path("/etc/snapper/configs/root").is_file():
        messages.append("Snapper root configuration missing")
    if not shutil.which("btrfs"):
        messages.append("btrfs-progs executable unavailable")
    cmdline = Path("/proc/cmdline").read_text(encoding="utf-8") if Path("/proc/cmdline").exists() else ""
    if re.search(r"\brootflags=[^\s]*subvol(?:=|id=)", cmdline):
        messages.append("boot command line pins a root subvolume; Snapper rollback may not boot")
    fstab = Path("/etc/fstab")
    if fstab.exists():
        for line in fstab.read_text(encoding="utf-8").splitlines():
            bits = line.split()
            if not line.lstrip().startswith("#") and len(bits) >= 4 and bits[1] == "/":
                if re.search(r"(?:^|,)subvol(?:id)?=", bits[3]):
                    messages.append("root fstab pins a subvolume; Snapper rollback boot path unverified")
    if os.path.ismount("/boot") and not Path("/boot").exists():
        messages.append("boot partition is unavailable")
    return {
        "supported": not messages,
        "filesystem": filesystem or "unknown",
        "reasons": messages,
        "snapshot_provider": "snapper:root",
    }


def load_state():
    if not STATE.exists():
        return {}
    raw=json.loads(STATE.read_text(encoding="utf-8"))
    if not isinstance(raw,dict):
        raise RiceSafetyError("Rice state is not a JSON object")
    return raw


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if STATE.parent.is_symlink() or (STATE.exists() and STATE.is_symlink()):
        raise RiceSafetyError("Rice state path must not be a symlink")
    fd, temp = tempfile.mkstemp(prefix=".rice-",dir=STATE.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            json.dump(state,stream,sort_keys=True,indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp,0o600)
        os.replace(temp,STATE)
    finally:
        Path(temp).unlink(missing_ok=True)


def preserved_greeter():
    target=Path("/etc/systemd/system/display-manager.service")
    return str(target.resolve()) if target.exists() else ""


def user_config_backup(home, directory):
    """Archive only known rice paths; not the user's entire home directory."""
    home=Path(home).resolve(strict=True)
    directory=Path(directory)
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    paths = []
    for relative in HOME_PATHS:
        p=home/relative
        if p.exists() or p.is_symlink():
            paths.append(relative)
    archive=directory/"user-rice-config.tar.gz"
    with tarfile.open(archive,"w:gz",dereference=False) as stream:
        for name in paths:
            stream.add(home/name,arcname=name,recursive=True)
    archive.chmod(0o600)
    return str(archive),paths


def restore_user_config(home, archive, original_paths):
    """Restore rice config without discarding post-install user files.

    Before extracting the recorded backup, move every managed top-level path
    into a separate recovery quarantine on the same home filesystem. This
    includes newly created config paths absent from the original archive.
    A failed extraction attempts to put every quarantined path back.
    """
    home = Path(home).resolve(strict=True)
    archive = Path(archive)
    if not archive.is_file() or archive.is_symlink():
        raise RiceSafetyError("Recorded recovery archive missing")
    original = set(original_paths)
    if not original.issubset(HOME_PATHS) or len(original) != len(original_paths):
        raise RiceSafetyError("Invalid recorded rice configuration paths")
    archived = set()
    with tarfile.open(archive, "r:gz") as stream:
        for item in stream.getmembers():
            normalized = Path(item.name)
            if item.name.startswith("/") or ".." in normalized.parts:
                raise RiceSafetyError("Unsafe archive entry")
            roots = [
                name for name in HOME_PATHS
                if normalized == Path(name) or Path(name) in normalized.parents
            ]
            if not roots:
                raise RiceSafetyError(f"Unexpected archive member {item.name}")
            if item.name in HOME_PATHS:
                archived.add(item.name)
            if item.isdev() or item.isfifo() or item.issym() and item.linkname.startswith("/"):
                raise RiceSafetyError("Unsafe archive device or absolute symlink")
    if not original.issubset(archived):
        raise RiceSafetyError("Recovery archive is missing one or more recorded paths")

    def guarded(path):
        for ancestor in path.parents:
            if ancestor == home:
                return
            if ancestor.is_symlink():
                raise RiceSafetyError(f"Symlinked rice config parent: {ancestor}")
        raise RiceSafetyError("Rice config path escapes the target home")

    def remove_path(path):
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)

    recovery_root = home / ".local/state/cmd-cachyos-stack/rice-recovery"
    guarded(recovery_root)
    if recovery_root.is_symlink():
        raise RiceSafetyError("Recovery directory must not be a symlink")
    recovery_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    quarantine = recovery_root / (
        dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-" + os.urandom(4).hex()
    )
    quarantine.mkdir(mode=0o700)
    moved = []
    try:
        top_level_paths = [
            name for name in HOME_PATHS
            if not any(Path(parent) in Path(name).parents for parent in HOME_PATHS)
        ]
        for name in top_level_paths:
            source = home / name
            guarded(source)
            if not source.exists() and not source.is_symlink():
                continue
            target = quarantine / name
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.replace(source, target)
            moved.append(name)
        with tarfile.open(archive, "r:gz") as stream:
            stream.extractall(path=home, filter="data")
    except BaseException as original_error:
        errors = []
        for name in reversed(HOME_PATHS):
            path = home / name
            if path.exists() or path.is_symlink():
                try:
                    remove_path(path)
                except OSError as error:
                    errors.append(f"{name}: {error}")
        for name in moved:
            source = quarantine / name
            target = home / name
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)
            except OSError as error:
                errors.append(f"{name}: {error}")
        if errors:
            raise RiceSafetyError(
                "Config extraction failed, and restoring quarantined files also failed: "
                + "; ".join(errors) + f"; recovery files at {quarantine}"
            ) from original_error
        raise RiceSafetyError(
            f"Config extraction failed; previous files restored: {original_error}"
        ) from original_error
    # Never delete the quarantine: it preserves post-install edits for recovery.
    return original_paths


def config_fingerprints(home):
    """Fingerprint managed directories without following links or reading outside home."""
    home = Path(home).resolve(strict=True)
    result = {}
    for relative in HOME_PATHS:
        path = home / relative
        if not path.exists() and not path.is_symlink():
            continue
        digest = hashlib.sha256()
        roots = [path]
        if path.is_dir() and not path.is_symlink():
            roots = [path, *sorted(path.rglob("*"))]
        for node in roots:
            name = str(node.relative_to(home))
            digest.update(name.encode("utf-8"))
            if node.is_symlink():
                digest.update(b"SYMLINK")
                digest.update(os.readlink(node).encode("utf-8"))
            elif node.is_file():
                digest.update(b"FILE")
                with node.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(chunk)
            elif node.is_dir():
                digest.update(b"DIR")
        result[relative] = digest.hexdigest()
    return result


def managed_config_uninstall(home, installed_transaction):
    """Remove only unchanged paths recorded as installed by CMD and restore originals."""
    home = Path(home).resolve(strict=True)
    expected = installed_transaction.get("after_fingerprints")
    if not isinstance(expected, dict):
        raise RiceSafetyError("No managed post-install fingerprints; upstream uninstall required")
    current = config_fingerprints(home)
    changed = [
        name for name, old_hash in expected.items()
        if current.get(name) != old_hash
    ]
    if changed:
        raise RiceSafetyError(
            "Rice configuration changed since installation; refusing destructive cleanup: "
            + ", ".join(changed)
        )
    original = set(installed_transaction.get("paths", []))
    for name in expected:
        if name not in HOME_PATHS:
            raise RiceSafetyError("Unknown managed configuration path: " + name)
    
    for name in sorted(expected,key=lambda x:len(Path(x).parts),reverse=True):
        path=home/name
        for ancestor in path.parents:
            if ancestor == home:
                break
            if ancestor.is_symlink():
                raise RiceSafetyError("Refusing to remove through a symlinked parent")
        if not path.exists() and not path.is_symlink():
            continue
        if path.is_symlink():
            raise RiceSafetyError("Refusing to remove symlinked managed directory")
        if path.is_dir():
            shutil.rmtree(path)
        elif path.is_file():
            path.unlink()
    restore_user_config(home,installed_transaction["config_archive"],list(original))
    return list(expected)


def rollback_transaction(transaction, *, rollback_system=True):
    """Restore files and tell Snapper to boot the prior system next restart.

    Never forcibly reboot a live desktop. Snapper changes the default
    subvolume; effectiveness depends on verified bootloader configuration.
    """
    if not transaction:
        raise RiceSafetyError("No recorded rice transaction to roll back")
    if rollback_system:
        cap=rollback_capabilities()
        if not cap["supported"]:
            raise RiceSafetyError("Cannot perform system rollback: "+"; ".join(cap["reasons"]))
    failures=[]
    try:
        restore_user_config(
            transaction["user_home"],transaction["config_archive"],
            transaction.get("paths",[]),
        )
    except Exception as error:
        failures.append(f"user config restore: {error}")
    if rollback_system:
        number=str(transaction.get("snapshot",""))
        if not number.isdigit():
            failures.append("invalid Snapper snapshot reference")
        else:
            outcome=execute(["snapper","-c","root","rollback",number],check=False)
            if outcome.returncode:
                failures.append("Snapper rollback: "+str(outcome.stdout)[-1000:])
    if failures:
        raise RiceSafetyError("; ".join(failures))
    return "Recovery restored user configuration and scheduled system rollback; REBOOT REQUIRED"


def require_snapshot():
    cap=rollback_capabilities()
    if not cap["supported"]:
        raise RiceSafetyError(
            "Protected rice switching unavailable: "+"; ".join(cap["reasons"])
            + ". No installation or uninstallation was started."
        )
    if os.geteuid()!=0:
        raise RiceSafetyError("Protected rice switching needs root/sudo")
    result=execute(["snapper","-c","root","list","--columns","number"],check=False)
    if result.returncode:
        raise RiceSafetyError("Snapper root list failed: "+str(result.stdout)[-400:])


def create_transaction(user, old, target):
    require_snapshot()
    name=pwd.getpwnam(user)
    home=Path(name.pw_dir)
    tag=dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+os.urandom(3).hex()
    directory=Path("/var/lib/cmd-cachyos-stack/rice-transactions")/tag
    directory.mkdir(mode=0o700,parents=True,exist_ok=False)
    snapshot=execute([
        "snapper","-c","root","create","-t","single","-p",
        "-d",f"CMD CachyOS before rice {old or "none"} -> {target or "none"}",
    ])
    snap=(snapshot.stdout or "").strip().splitlines()[-1].strip()
    if not snap.isdigit():
        raise RiceSafetyError("Snapper did not return a valid snapshot number")
    archive,paths=user_config_backup(home,directory)
    (directory/"installed-packages.txt").write_text(
        execute(["pacman","-Qqe"],check=False).stdout or "",encoding="utf-8"
    )
    (directory/"greeter.txt").write_text(preserved_greeter(),encoding="utf-8")
    return {
        "id":tag,"user":user,"user_home":str(home),"previous":old or "",
        "target":target or "","snapshot":int(snap),"config_archive":archive,
        "paths":paths,"greeter":preserved_greeter(),
        "created":dt.datetime.now(dt.timezone.utc).isoformat(),
        "status":"installing","failure_checks":0,"login_started":False,
    }


class RiceLifecycle:
    def __init__(self, application):
        self.app=application
        self.user=application.context.user

    def enabled(self):
        from cmdtoolkit.core.rice_policy import enabled_rices
        return enabled_rices(self.app.context.config,self.app.stages())

    def active(self):
        state=load_state()
        return state.get("active","")

    def detect(self):
        """Advisory heuristic only. Never uninstall on heuristics alone."""
        home=self.app.context.user_home()
        evidence=[]
        candidates={
            "caelestia":(home/".config/quickshell/caelestia",home/".config/caelestia"),
            "end4":(home/".config/illogical-impulse",home/".config/quickshell/ii"),
            "ryoku":(home/".config/ryoku",home/".local/share/ryoku"),
            "ambxst":(home/".local/share/ambxst",home/".config/quickshell/ambxst"),
        }
        for key,locations in candidates.items():
            if any(p.exists() for p in locations):
                evidence.append(key)
        if any(self.app.repositories.installed(name,quiet=True) for name in self.app.hyprland.NOCTALIA_PACKAGES):
            evidence.append("noctalia")
        return sorted(set(evidence))

    def status(self):
        cap=rollback_capabilities()
        try:
            state=load_state()
        except PermissionError:
            state={"active":"protected (use sudo for lifecycle transaction details)"}
        return {
            "active":state.get("active") or "untracked",
            "detected":self.detect(),
            "selected":list(self.enabled()),
            "transaction":state.get("transaction") or {},
            "rollback":cap,
            "greeter":preserved_greeter(),
        }

    def preview(self):
        value=self.status()
        selected=value["selected"]
        print("RICE LIFECYCLE / read-only")
        print("Tracked active rice:",value["active"])
        print("Detected components:",", ".join(value["detected"]) or "none")
        print("Selected target:",", ".join(selected) or "none")
        print("System rollback:", "SUPPORTED" if value["rollback"]["supported"] else "BLOCKED")
        for why in value["rollback"]["reasons"]:
            print("  -",why)
        print("Greeter:",value["greeter"] or "not found")
        print("Upstream uninstall: End-4 and Ryoku supported; Caelestia/Ambxst require a verified recovery.")
        print("Rice changes require a supported snapshot and explicit root confirmation.")
        return value

    def uninstall_upstream(self,name):
        """Only invoke independently documented upstream uninstallers."""
        home=self.app.context.user_home()
        if name=="end4":
            setup=home/".local/share/cmd-cachyos-stack/rices/illogical-impulse/setup"
            if not setup.is_file():
                raise RiceSafetyError("End-4 setup uninstaller not present")
            return self.app.context.runner.run([str(setup),"uninstall"],user=self.user)
        if name=="ryoku":
            binary=shutil.which("ryoku-shell-install")
            if not binary:
                raise RiceSafetyError("Ryoku upstream uninstaller not present")
            return self.app.context.runner.run([binary,"--uninstall"],user=self.user)
        if name=="noctalia":
            self.app.hyprland.remove_noctalia()
            self.app.hyprland.clean_noctalia_themes()
            return None
        raise RiceSafetyError(
            f"No verified upstream uninstaller for {name}. "
            "Do not delete shared Hyprland or Quickshell files automatically."
        )

    def _legacy_destructive_switch_disabled(self,target,*,confirmed=False):
        raise RiceSafetyError("Legacy destructive rice switching has been disabled")
        if not confirmed:
            raise RiceSafetyError("Add --confirm to authorize a rice switch")
        from cmdtoolkit.core.rice_policy import is_rice_stage
        try:
            stage = self.app.registry.get(target)
        except KeyError as error:
            raise RiceSafetyError("Unknown rice stage: "+target) from error
        if not is_rice_stage(stage):
            raise RiceSafetyError("Stage is not a Hyprland rice: "+target)
        rice_name = RICES.get(target,target)
        health_process = getattr(stage,"rice_health_process","")
        if target not in RICES and not re.fullmatch(r"[A-Za-z0-9_-]{2,40}",str(health_process)):
            raise RiceSafetyError(
                "External rice requires rice_health_process to verify graphical login"
            )
        prior=load_state()
        if prior.get("transaction",{}).get("status") in ("installing","pending-login","rollback-pending"):
            raise RiceSafetyError("Previous rice transaction unresolved; verify or roll back first")
        self.app.require_root()
        require_snapshot()
        old=prior.get("active","")
        clues=self.detect()
        if not old and clues:
            raise RiceSafetyError(
                "Existing rice components are untracked ("+", ".join(clues)+"). "
                "Refusing to replace an unknown installation automatically."
            )
        old_metadata = prior.get("active_transaction", {})
        if old and old != rice_name and old not in ("end4", "ryoku", "noctalia"):
            if not old_metadata.get("after_fingerprints"):
                raise RiceSafetyError(
                    "Previous " + old + " has no verified upstream uninstaller or "
                    "CMD-managed ownership manifest; refusing an unsafe switch"
                )
        transaction=create_transaction(self.user,old,rice_name)
        if health_process:
            transaction["health_process"] = health_process
        progress={
            "active":old,
            "active_transaction":old_metadata,
            "transaction":transaction,
        }
        save_state(progress)
        try:
            if old and old!=rice_name:
                if old not in ("end4", "ryoku", "noctalia"):
                    managed_config_uninstall(self.app.context.user_home(), old_metadata)
                else:
                    self.uninstall_upstream(old)
            result=stage.run()
            if result not in (None,0):
                raise RiceSafetyError(f"{target} installer exited with {result}")
            self.basic_checks(target)
            transaction["after_fingerprints"] = config_fingerprints(
                self.app.context.user_home()
            )
            current=preserved_greeter()
            if current!=transaction["greeter"]:
                raise RiceSafetyError("Upstream installer changed the active greeter")
            transaction["status"]="pending-login"
            progress["transaction"]=transaction
            save_state(progress)
            self.install_watchdog()
            print("Rice installed. Pending real Hyprland login and shell health verification.")
            return 0
        except BaseException as original:
            transaction["status"]="rollback-pending"
            transaction["error"]=str(original)
            save_state(progress)
            try:
                note=rollback_transaction(transaction)
                print(note)
            except Exception as rollback_error:
                raise RiceSafetyError(f"Switch failed: {original}; automatic rollback ALSO failed: {rollback_error}") from original
            raise RiceSafetyError(f"Switch failed: {original}. System rollback scheduled; reboot required.") from original

    def switch(self, target, *, confirmed=False):
        """Use per-user profiles; never remove packages or other rice configs."""
        from .rice_profiles import UserRiceProfiles
        return UserRiceProfiles(self.app).activate(target, confirmed=confirmed)

    def basic_checks(self,target):
        if not shutil.which("Hyprland") and not shutil.which("hyprland"):
            raise RiceSafetyError("Hyprland executable missing after rice installation")
        if target=="hyprland_caelestia":
            if not shutil.which("qs"):
                raise RiceSafetyError("Quickshell (qs) not installed after Caelestia")
            if not (self.app.context.user_home()/".config/quickshell/caelestia").exists():
                raise RiceSafetyError("Caelestia shell configuration missing")
        elif target=="hyprland_ambxst":
            if not shutil.which("ambxst"):
                raise RiceSafetyError("Ambxst executable not found")
        elif target=="hyprland_illogical_impulse":
            if not (self.app.context.user_home()/".config/hypr").is_dir():
                raise RiceSafetyError("End-4 Hyprland configuration missing")

    def install_watchdog(self):
        if not WATCHDOG_SOURCE.is_file():
            raise RiceSafetyError("Rice login watchdog source missing")
        WATCHDOG_DEST.parent.mkdir(parents=True,exist_ok=True,mode=0o755)
        shutil.copyfile(WATCHDOG_SOURCE,WATCHDOG_DEST)
        WATCHDOG_DEST.chmod(0o755)
        library_copy = WATCHDOG_DEST.with_name("rice_lifecycle.py")
        shutil.copyfile(Path(__file__), library_copy)
        library_copy.chmod(0o644)
        SYSTEM_SERVICE.write_text(
            "[Unit]\nDescription=CMD CachyOS rice post-login health and rollback\n"
            "[Service]\nType=oneshot\nExecStart=/usr/bin/python3 "
            + str(WATCHDOG_DEST) + "\n",encoding="utf-8",
        )
        SYSTEM_TIMER.write_text(
            "[Unit]\nDescription=CMD CachyOS rice login health timer\n"
            "[Timer]\nOnBootSec=120s\nOnUnitActiveSec=90s\nUnit=cmd-cachyos-rice-check.service\n"
            "[Install]\nWantedBy=timers.target\n",encoding="utf-8",
        )
        execute(["systemctl","daemon-reload"])
        execute(["systemctl","enable","--now","cmd-cachyos-rice-check.timer"])

    def verify(self):
        from cmdtoolkit.managers.rice_watchdog import check_transaction
        return check_transaction()

    def uninstall(self,*,confirmed=False):
        if not confirmed:
            raise RiceSafetyError("Add --confirm to authorize rice removal")
        state=load_state()
        old=state.get("active","")
        if not old:
            raise RiceSafetyError("No toolkit-managed rice has been verified")
        old_metadata=state.get("active_transaction",{})
        if old not in ("end4", "ryoku", "noctalia"):
            if not old_metadata.get("after_fingerprints"):
                raise RiceSafetyError(
                    "No verified upstream uninstaller or managed restore record for "+old
                )
        self.app.require_root()
        require_snapshot()
        transaction=create_transaction(self.user,old,"")
        state["transaction"]=transaction
        save_state(state)
        try:
            if old not in ("end4", "ryoku", "noctalia"):
                managed_config_uninstall(self.app.context.user_home(), old_metadata)
            else:
                self.uninstall_upstream(old)
            if preserved_greeter()!=transaction["greeter"]:
                raise RiceSafetyError("Greeter changed during uninstall")
            state["active"]=""
            state.pop("active_transaction", None)
            transaction["status"]="complete"
            save_state(state)
            return 0
        except BaseException:
            transaction["status"]="rollback-pending"
            save_state(state)
            rollback_transaction(transaction)
            raise

    def rollback(self):
        self.app.require_root()
        state=load_state()
        transaction=state.get("transaction",{})
        note=rollback_transaction(transaction)
        transaction["status"]="rollback-pending"
        save_state(state)
        print(note)
        return 0
