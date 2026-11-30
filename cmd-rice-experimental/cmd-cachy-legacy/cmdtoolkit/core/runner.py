from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path


class CommandRunner:
    def __init__(self, log_path: Path):
        self.log_path = log_path

    def log(self, message: str):
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] {message}"
        print(line)
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a") as handle:
                handle.write(f"{line}\n")
        except PermissionError:
            return

    def run(self, command, check=True, capture=False, user=None, env=None, input_text=None):
        if isinstance(command, str):
            shown = command
            shell = True
        else:
            shown = " ".join(map(str, command))
            shell = False
        effective = command
        if user and os.geteuid() == 0 and user != "root":
            if shell:
                effective = ["runuser", "-u", user, "--", "bash", "-lc", command]
            else:
                effective = ["runuser", "-u", user, "--", *map(str, command)]
            shell = False
        suffix = f"  [as {user}]" if user else ""
        self.log(f"$ {shown}{suffix}")
        process = subprocess.run(
            effective,
            shell=shell,
            text=True,
            input=input_text,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.STDOUT if capture else None,
            env=env,
        )
        if check and process.returncode:
            if capture and process.stdout:
                print(process.stdout, end="")
            raise subprocess.CalledProcessError(process.returncode, effective, output=process.stdout if capture else None)
        return process
