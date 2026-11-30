"""Root-owned delayed rice login watchdog.

Run from a systemd system timer after a guarded switch. The agent never
launches a compositor, restarts a greeter, or reboots a working session.
It commits only after healthy Hyprland logins; failures schedule Snapper
rollback and leave a reboot-required state.
"""
from __future__ import annotations

import fcntl
import os
import pwd
import subprocess
import sys
from pathlib import Path



sys.path.insert(0,str(Path(__file__).resolve().parent))
from rice_lifecycle import (
    RiceSafetyError, load_state, save_state, preserved_greeter,
    rollback_transaction,
)

LOCK = Path("/run/lock/cmd-cachyos-rice-watchdog.lock")


def running_processes(user):
    uid=pwd.getpwnam(user).pw_uid
    out=subprocess.run(
        ["ps","-eo","uid=,comm=,args="],
        check=False,capture_output=True,text=True,
    )
    lines=[]
    for line in (out.stdout or "").splitlines():
        parts=line.strip().split(None,2)
        if len(parts)<3:
            continue
        try:
            owner=int(parts[0])
        except ValueError:
            continue
        if owner==uid:
            lines.append((parts[1].lower(),parts[2].lower()))
    return lines


def graphics_status(target, processes, health_process=""):
    compositor=any(comm in ("hyprland","hyprland.bin") or "/hyprland " in args for comm,args in processes)
    if not compositor:
        return "awaiting-hyprland",False
    
    
    if health_process:
        expected = str(health_process).lower()
        return (
            ("healthy", True) if any(comm == expected for comm, args in processes)
            else ("shell-missing", False)
        )
    marker={
        "caelestia":lambda comm,args:comm in ("qs","quickshell") and "caelestia" in args,
        "end4":lambda comm,args:comm in ("qs","quickshell") and ("ii" in args or "illogical" in args),
        "ryoku":lambda comm,args:comm.startswith("ryoku") or "ryoku-shell" in args,
        "ambxst":lambda comm,args:comm=="ambxst" or "ambxst" in args,
        "custom":lambda comm,args:True,
    }.get(target,lambda comm,args:False)
    if any(marker(comm,args) for comm,args in processes):
        return "healthy",True
    return "shell-missing",False


def greeter_healthy():
    """A known system display manager must stay active after the rice change."""
    if not preserved_greeter():
        return True
    result=subprocess.run(
        ["systemctl","is-active","--quiet","display-manager.service"],
        check=False,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
    )
    return result.returncode==0


def check_transaction():
    """Check one pass. No false rollback simply because nobody logged in yet."""
    if os.geteuid()!=0:
        raise RiceSafetyError("Rice login watchdog must run as root")
    LOCK.parent.mkdir(exist_ok=True,parents=True)
    with LOCK.open("a+") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state=load_state()
        trx=state.get("transaction",{})
        if not trx or trx.get("status")!="pending-login":
            print("No pending rice login to verify")
            return 0
        failures=int(trx.get("failure_checks",0))
        current=preserved_greeter()
        if trx.get("greeter")!=current:
            reason="display-manager target changed after rice installation"
            outcome="failed"
        elif not greeter_healthy():
            reason="display-manager service failed during rice login verification"
            outcome="failed"
        else:
            sessions=running_processes(trx["user"])
            outcome,ok=graphics_status(
                trx.get("target",""),sessions,trx.get("health_process","")
            )
            if ok:
                trx["healthy_checks"]=int(trx.get("healthy_checks",0))+1
                trx["failure_checks"]=0
                trx["login_started"]=True
                if trx["healthy_checks"]>=2:
                    state["active"]=trx.get("target","")
                    trx["status"]="complete"
                    trx["verified"]=True
                    state["active_transaction"]=dict(trx)
                    save_state(state)
                    print("Rice login verified; active rice committed:",state["active"])
                    return 0
                save_state(state)
                print("Healthy Hyprland shell observed; awaiting stability check")
                return 0
            if outcome=="awaiting-hyprland":
                trx["healthy_checks"]=0
                save_state(state)
                print("Hyprland login has not been observed yet; preserving pending state")
                return 0
            reason=outcome

        trx["failure_checks"]=failures+1
        trx["healthy_checks"]=0
        trx["last_failure"]=reason
        if trx["failure_checks"]<3:
            save_state(state)
            print(f"Rice login unhealthy ({reason}); check {trx["failure_checks"]}/3")
            return 1
        trx["status"]="rollback-pending"
        trx["error"]="Automated login guard: "+reason
        save_state(state)
        try:
            note=rollback_transaction(trx)
            print(note)
            print("System snapshot rollback scheduled, REBOOT REQUIRED (not automatic)")
        except Exception as error:
            trx["status"]="rollback-failed"
            trx["error"]=str(error)
            save_state(state)
            print("CRITICAL: automatic rollback failed:",error)
            return 2
        return 1


if __name__=="__main__":
    raise SystemExit(check_transaction())
