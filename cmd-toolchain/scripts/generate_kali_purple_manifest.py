#!/usr/bin/env python3
"""Convert saved audited data to a distributable, explicit Kali Purple catalog."""
from pathlib import Path
import json,re
root=Path(__file__).resolve().parents[2]
manifest_path=root/"cmd-toolchain/cmd_toolchain/data/kali_purple_tools.json"
existing=json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
descriptions={
    row["id"]:(row.get("short_description"),row.get("description_source"))
    for row in existing.get("tools",[])
}
audit=json.loads((root/"cmd-toolchain/research/kali-purple-repository-audit-20261122.json").read_text())
fallback=json.loads((root/"cmd-toolchain/research/kali-purple-source-build-fallback-20261122.json").read_text())
unmatched={row["tool"]:row for row in fallback["rows"]}
pins={
 "python3-dfdatetime":("log2timeline/dfdatetime","fb045b1f8a9cab229153933520f2d5d112cba18d","dfdatetime"),
 "python3-dfvfs":("log2timeline/dfvfs","bf5d2fd3131646306507490d0389783d69b57676","dfvfs"),
 "python3-dfwinreg":("log2timeline/dfwinreg","c6cabeee2ee5c4e24d88047ba30e3a2f34a0a904","dfwinreg"),
}
official={
 "7zip":"7zip",
 "pst-utils":"libpst",
 "rkhunter":"rkhunter",
 "upx-ucl":"upx",
}
toolset=[]
for row in audit["rows"]:
    name=row["name"]
    ident=re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")
    if ident=="unrar-unar":ident="unrar-or-unar"
    item={
        "id":ident,"name":name,"groups":row["groups"],
        "providers":{
            "blackarch": name if row["blackarch"] else None,
            "chaotic": name if row["chaotic"] else None,
            "nix":row["nix_attributes"][0] if row["nix"] and row["nix_attributes"] else None,
        },
        "preferred":row["preferred"],
        "strategy":"package" if row["preferred"]!="unverified" else "review",
        "source_url":None,
        "review_note":"",
    }
    if name in unmatched:
        old=unmatched[name]
        item["strategy"]=old["strategy"]
        item["source_url"]=old["upstream_source_url"] or None
        item["review_note"]=old["notes"]
        if name in official:
            item["providers"]["arch"]=official[name]
        if name in pins:
            repo,commit,mod=pins[name]
            item["recipe"]={
                "kind":"python-venv",
                "git_url":"https://github.com/"+repo+".git",
                "commit":commit,
                "module":mod,
                "reviewed":True,
                "review_note":"Git commit verified 2026-11-22. Python dependencies are resolved at install time; test in a sandbox.",
            }
    if ident in descriptions:
        description,source=descriptions[ident]
        if description:
            item["short_description"]=description
            item["description_source"]=source
    toolset.append(item)
ids=[x["id"] for x in toolset]
assert len(ids)==141 and len(set(ids))==141,[(x["name"],x["id"]) for x in toolset if ids.count(x["id"])>1]
assert len([x for x in toolset if x.get("recipe")])==3
manifest={
 "schema_version":1,
 "inventory_checked":"2026-11-22",
 "policy":"Native Arch if reviewed → BlackArch → Chaotic-AUR → Nixpkgs → reviewed source build. Unreviewed items defer.",
 "repo_priority":["arch","blackarch","chaotic","nix"],
 "source_documents":{
   "package_audit":"research/kali-purple-repository-audit-20261122.md",
   "source_audit":"research/kali-purple-source-build-fallback-20261122.md",
 },
 "tools":toolset,
}
path=root/"cmd-toolchain/cmd_toolchain/data/kali_purple_tools.json"
path.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n")
print("MANIFEST",path,len(toolset),"entries",len(path.read_bytes()),"pinned_python",list(pins))
