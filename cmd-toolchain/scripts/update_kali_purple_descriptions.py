#!/usr/bin/env python3
"""Snapshot short descriptions from official Kali package pages.

This is a source-data generation script, never used by the TUI at runtime.
Only metadata is downloaded; no packages/repos are installed.
"""
from __future__ import annotations
import concurrent.futures
import html
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "cmd-toolchain/cmd_toolchain/data/kali_purple_tools.json"
ALIASES = {
    "7zip":"7zip","afflib-tools":"afflib","ewf-tools":"libewf",
    "edb-debugger":"edb","impacket-scripts":"impacket",
    "libhivex-bin":"hivex","libsmali-java":"smali",
    "md5deep":"hashdeep","pst-utils":"libpst",
    "python3-capstone":"capstone","python3-dfdatetime":"dfdatetime",
    "python3-dfvfs":"dfvfs","python3-dfwinreg":"dfwinreg",
    "python3-distorm3":"distorm3","rizin-cutter":"cutter",
    "upx-ucl":"upx","unrar-or-unar":"unar",
    "rz-ghidra":"rz-ghidra","zaproxy":"zaproxy",
    "gvm":"gvm","elastic":"elasticsearch",
}
CURATED = {
    "arkime":"Full-packet capture and network traffic investigation",
    "assetfinder":"Find subdomains and related domain assets",
    "defectdojo":"Vulnerability tracking and security findings management",
    "elastic":"Search and analyze security events using Elastic components",
    "elastic-agent":"Collect endpoint logs and telemetry for Elastic",
    "ewf-tools":"Read and process Expert Witness forensic image files",
    "forensic-artifacts":"Machine-readable definitions of forensic artifacts",
    "gvm":"Greenbone vulnerability management platform",
    "impacket-scripts":"Network protocol and security testing scripts",
    "kali-autopilot":"Automate security testing scenarios on Kali",
    "libhivex-bin":"Read and inspect Windows registry hive files",
    "libsmali-java":"Disassemble and assemble Android DEX bytecode",
    "malcolm":"Network traffic analysis and security monitoring stack",
    "nipper-ng":"Review router and firewall configuration security",
    "osrframework":"Search open-source identities and usernames",
    "plaso":"Build event timelines from forensic evidence",
    "rizin-cutter":"Graphical reverse engineering with Rizin",
    "tcpick":"Reconstruct and inspect TCP data streams",
    "thehive":"Security incident and case management platform",
    "velociraptor":"Endpoint digital forensics and incident response",
    "wazuh":"Endpoint monitoring and security analytics platform",
    "winregfs":"Browse Windows registry hives through FUSE",
    "xmount":"Expose forensic disk images using FUSE",
    "zaproxy":"Find web application security weaknesses with OWASP ZAP",
    "cryptsetup-initramfs":"Debian boot-time disk encryption integration",
    "cryptsetup-nuke-password":"Specialized Kali disk encryption modification",
    "7zip":"Compress and extract archives using 7-Zip",
    "unrar-or-unar":"Extract RAR and other archive formats",
    "upx-ucl":"Pack and unpack executable program files",
    "python3-capstone":"Python bindings for Capstone disassembly",
    "python3-dfdatetime":"Python forensic date and time parsing",
    "python3-dfvfs":"Python virtual filesystem access for forensic tools",
    "python3-dfwinreg":"Python Windows registry forensic analysis",
    "python3-distorm3":"Python x86 disassembly library",
    "readpe":"Inspect Windows Portable Executable file structures",
    "creddump7":"Extract credentials from forensic Windows data",
    "metacam":"Inspect image metadata for forensic clues",
    "rephrase":"Decrypt and recover encrypted text passphrases",
    "forensics-colorize":"Highlight forensic evidence in text output",
    "rkhunter":"Scan host for signs of known rootkits",
    "pst-utils":"Extract messages and content from Outlook PST files",
    "md5deep":"Calculate recursive file hashes for evidence checking",
    "afflib-tools":"Process Advanced Forensic Format disk images",
    "grokevt":"Extract event records from Windows event logs",
    "sentrypeer":"Monitor and detect suspicious SIP traffic",
    "openvas":"Scan hosts for known security vulnerabilities",
    "cyberchef":"Decode, encode and transform investigation data",
    "witnessme":"Capture and document web application screenshots",
    "nasty":"Interact with Windows authentication hash data",
    "maltego":"Visualize entity relationships during investigations",
    "regripper":"Extract forensic artifacts from Windows registry hives",
    "exifprobe":"Inspect file and image metadata",
    "osquery":"Query endpoint operating system telemetry with SQL",
    "sigma":"Portable security detection-rule format and tooling",
    "suricata":"Network intrusion detection and traffic analysis",
    "zeek":"Analyze network protocols and security telemetry",
    "yara":"Match files and memory using malware detection rules",
    "ghidra":"Reverse engineer executable files and firmware",
    "guymager":"Create forensic disk images with checksums",
    "hashrat":"Calculate hashes of files and directories",
}
BAD_PATTERNS = ("updated on:", "installed size:", "root@kali:",
                "tool documentation", "screenshots", "packages and binaries",
                "how to install:")

def fetch(tool):
    key=tool["id"]
    slug=ALIASES.get(key, key)
    if key in CURATED and key in {"arkime","thehive","malcolm","wazuh",
                                "elastic","defectdojo","gvm","velociraptor"}:
        return key, CURATED[key], "curated (official upstream project)"
    url=f"https://www.kali.org/tools/{slug}/"
    try:
        request=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(request,timeout=9) as response:
            page=response.read().decode("utf-8",errors="replace")
        paragraphs=re.findall(r"<p(?:\s[^>]*)?>(.*?)</p>",page,re.I|re.S)
        for paragraph in paragraphs[:25]:
            value=html.unescape(re.sub(r"<[^>]+>"," ",paragraph))
            value=re.sub(r"\s+"," ",value).strip()
            if (len(value)<23 or any(value.lower().startswith(prefix)
                                     for prefix in BAD_PATTERNS)):
                continue
            # Kali package descriptions often begin with a concise title,
            # followed by multi-paragraph detail. Prefer one short phrase.
            summary=re.split(r"(?<=\.)\s+(?=[A-Z])",value,maxsplit=1)[0].strip()
            summary=re.split(r"\s{2,}",summary,maxsplit=1)[0].strip()
            if len(summary)>88:
                summary=summary[:85].rsplit(" ",1)[0] + "…"
            if len(summary)<12: continue
            return key, summary, url
    except Exception:
        pass
    if key in CURATED:
        return key,CURATED[key],"curated (maintainer reviewed)"
    # Do not make a false specific claim. Category is a grounded fact from
    # the auditable metapackage list.
    group=(tool["groups"] or ["security"])[0]
    return key,f"{group.title()} security tool; detailed description not verified","category-only fallback"

def main():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        found=dict((key,(desc,source))
                   for key,desc,source in pool.map(fetch,manifest["tools"]))
    from collections import Counter
    counts=Counter("kali" if source.startswith("https://www.kali.org/")
                   else "curated" if source.startswith("curated")
                   else "missing"
                   for desc,source in found.values())
    for tool in manifest["tools"]:
        desc,source=found[tool["id"]]
        # Custom, security-domain vetted wording wins for ambiguous package names.
        if tool["id"] in CURATED:
            desc=CURATED[tool["id"]]
            if not source.startswith("https://www.kali.org/"):
                source="curated"
        tool["short_description"]=desc
        tool["description_source"]=source
    MANIFEST.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",
                        encoding="utf-8")
    print("SHORT_DESCRIPTION_SOURCE_COUNTS",dict(counts),flush=True)
    for tool in manifest["tools"]:
        if "not verified" in tool["short_description"]:
            print("FALLBACK",tool["id"],flush=True)
    print("DESCRIPTION_RECORDS",len(found),"MANIFEST",MANIFEST,flush=True)

if __name__=="__main__":
    main()
