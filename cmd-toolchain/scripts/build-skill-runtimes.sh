#!/usr/bin/env bash
# Called only by a designated maintainer building a shared release.
set -Eeuo pipefail
umask 022
core="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
runtime="$core/.skill-runtimes"
[[ ! -e "$runtime" ]] || { echo "Existing runtime directory; refusing overwrite" >&2; exit 1; }
mkdir -p "$runtime/node" "$runtime/understand"
cp "$core/skills/runtime/package.json" "$core/skills/runtime/package-lock.json" "$runtime/node/"
(cd "$runtime/node"; npm ci --ignore-scripts --no-audit --no-fund)
# Use the same pinned catalog and isolated Git fetching as skill staging.
PYTHONPATH="$core" python - "$runtime/understand" <<'PY'
import subprocess,tempfile,tarfile,sys
from pathlib import Path
from cmd_toolchain import skill_manager as m
dest=Path(sys.argv[1]); row=m.catalog()["understand-anything"]
with tempfile.TemporaryDirectory() as tmp:
    repo=Path(tmp); m.fetch(repo,row["repository"],row["commit"])
    archive=m.git(repo,"archive",row["commit"],"understand-anything-plugin")
    import io
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for member in tar:
            p=m.safe_path(member.name)
            if not p.parts or p.parts[0]!="understand-anything-plugin":
                raise ValueError("Unexpected source path")
            relative=Path(*p.parts[1:])
            if not relative.parts: continue
            target=dest/relative
            if member.isdir(): target.mkdir(parents=True,exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(tar.extractfile(member).read());target.chmod(0o644)
            else: raise ValueError("Unsupported source archive entry")
PY
(cd "$runtime/understand"; pnpm install --frozen-lockfile --ignore-scripts; pnpm --filter @understand-anything/core build; node --input-type=module -e 'import("@understand-anything/core").then(m=>console.log("Core exports:",Object.keys(m).length))')
"$runtime/node/node_modules/.bin/rea" --version
"$runtime/node/node_modules/.bin/skills" --version
"$runtime/node/node_modules/.bin/safe-anything" --version
python -c 'import yaml; print("PyYAML",yaml.__version__)'
cli-hub --help >/dev/null
printf 'ready\n' > "$runtime/.ready"
