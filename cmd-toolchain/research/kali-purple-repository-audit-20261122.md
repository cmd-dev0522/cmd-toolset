# Kali Purple: BlackArch > Chaotic-AUR > Nix package availability audit

Audited 2026-11-22. Read-only index lookup; no packages installed.

## Sources

Kali metapackages: https://www.kali.org/tools/kali-meta/
BlackArch tools (2868 entries): https://www.blackarch.org/tools.html
Chaotic-AUR DB (3273 entries): https://builds.garudalinux.org/repos/chaotic-aur/x86_64/chaotic-aur.db
Nixpkgs unstable (152230 attribute entries): https://releases.nixos.org/nixpkgs/nixpkgs-26.11pre1125786.680275f0bb6a/packages.json.br

## Strict exact-name matching (after rejecting unrelated Nix name collisions)

141 unique tool/package targets. Kali Respond depends on the kali-tools-forensics
metapackage, which is expanded into its 100 tool dependencies and excluded as
a standalone installable application. Featured platforms are supplemental.

BlackArch-first: 55
Chaotic-first: 1 (extundelete)
Nix-first: 42
No verified exact-name match: 43 (some have related/renamed alternatives)

Three exact-name matches exist in Chaotic-AUR: bytecode-viewer, chkrootkit,
and extundelete. The first two are also packaged in BlackArch.

Nix index false positives deliberately rejected: elastic (animation library),
velociraptor (unrelated R package), zaproxy (Python API client only).

This lists existence in published indexes, not confirmed current compatibility,
binary availability, systemd readiness, or safe runtime configuration.

## Group coverage

| Group | Count | BlackArch | Chaotic | Nix | Unmatched |
|---|---:|---:|---:|---:|---:|
| identify | 16 | 8 | 0 | 3 | 5 |
| protect | 5 | 0 | 0 | 3 | 2 |
| detect | 2 | 2 | 0 | 0 | 0 |
| respond | 6 | 2 | 0 | 2 | 2 |
| recover | 8 | 5 | 1 | 2 | 0 |
| forensics | 100 | 40 | 1 | 32 | 27 |
| featured | 17 | 5 | 0 | 4 | 8 |

## Complete package matrix

B means exact package in BlackArch; C means exact in Chaotic-AUR; N means
a suitable Nix package name. Alternatives require their own PKGBUILD/
store-path/command verification, not an automatic install.

### Identify

| Tool | B | C | N | First exact choice | Alternative/caution |
|---|---|---|---|---|---|
| `amass` | Yes | - | Yes | blackarch | - |
| `assetfinder` | Yes | - | Yes | blackarch | - |
| `cisco-auditing-tool` | Yes | - | - | blackarch | - |
| `defectdojo` | - | - | - | unverified | Upstream container/source deployment recommended |
| `exploitdb` | - | - | Yes | nix | - |
| `hb-honeypot` | - | - | Yes | nix | - |
| `kali-autopilot` | - | - | - | unverified | Kali-specific orchestration package; not available as a direct match |
| `maltego` | Yes | - | Yes | blackarch | - |
| `maryam` | Yes | - | - | blackarch | - |
| `nipper-ng` | - | - | - | unverified | BlackArch nipper is an older package; equivalence not verified |
| `osrframework` | - | - | - | unverified | - |
| `spiderfoot` | Yes | - | - | blackarch | - |
| `tiger` | Yes | - | Yes | blackarch | - |
| `wapiti` | Yes | - | Yes | blackarch | - |
| `witnessme` | - | - | Yes | nix | - |
| `zaproxy` | - | - | - | unverified | Nix pythonPackages.zaproxy is the OWASP ZAP API client, NOT the scanner. |

### Protect

| Tool | B | C | N | First exact choice | Alternative/caution |
|---|---|---|---|---|---|
| `clamav` | - | - | Yes | nix | - |
| `cryptsetup` | - | - | Yes | nix | - |
| `cryptsetup-initramfs` | - | - | - | unverified | Kali/Debian initramfs integration, not a standalone Arch package |
| `cryptsetup-nuke-password` | - | - | - | unverified | Kali-specific cryptsetup extension, no verified equivalent |
| `fwbuilder` | - | - | Yes | nix | - |

### Detect

| Tool | B | C | N | First exact choice | Alternative/caution |
|---|---|---|---|---|---|
| `grokevt` | Yes | - | - | blackarch | - |
| `sentrypeer` | Yes | - | - | blackarch | - |

### Respond

| Tool | B | C | N | First exact choice | Alternative/caution |
|---|---|---|---|---|---|
| `ewf-tools` | - | - | - | unverified | Nix libewf; verify ewf command tools |
| `ghidra` | - | - | Yes | nix | - |
| `guymager` | Yes | - | Yes | blackarch | - |
| `hashrat` | Yes | - | Yes | blackarch | - |
| `impacket-scripts` | - | - | - | unverified | BlackArch impacket-ba; Nix pythonPackages.impacket |
| `netsniff-ng` | - | - | Yes | nix | - |

### Recover

| Tool | B | C | N | First exact choice | Alternative/caution |
|---|---|---|---|---|---|
| `ddrescue` | - | - | Yes | nix | - |
| `ext3grep` | - | - | Yes | nix | - |
| `extundelete` | - | Yes | Yes | chaotic | - |
| `myrescue` | Yes | - | Yes | blackarch | - |
| `recoverdm` | Yes | - | Yes | blackarch | - |
| `recoverjpeg` | Yes | - | Yes | blackarch | - |
| `scrounge-ntfs` | Yes | - | Yes | blackarch | - |
| `undbx` | Yes | - | Yes | blackarch | - |

### Forensics

| Tool | B | C | N | First exact choice | Alternative/caution |
|---|---|---|---|---|---|
| `7zip` | - | - | - | unverified | Nix p7zip (alternative packaging) |
| `afflib-tools` | - | - | - | unverified | BlackArch afflib; verify included tools |
| `apktool` | - | - | Yes | nix | - |
| `autopsy` | Yes | - | Yes | blackarch | - |
| `binwalk` | - | - | Yes | nix | - |
| `binwalk3` | - | - | Yes | nix | - |
| `bulk-extractor` | Yes | - | - | blackarch | - |
| `bytecode-viewer` | Yes | Yes | Yes | blackarch | - |
| `cabextract` | - | - | Yes | nix | - |
| `chkrootkit` | Yes | Yes | - | blackarch | - |
| `creddump7` | - | - | - | unverified | - |
| `dc3dd` | Yes | - | Yes | blackarch | - |
| `dcfldd` | Yes | - | Yes | blackarch | - |
| `ddrescue` | - | - | Yes | nix | - |
| `dumpzilla` | Yes | - | - | blackarch | - |
| `edb-debugger` | - | - | - | unverified | BlackArch edb; Nix edb |
| `ewf-tools` | - | - | - | unverified | Nix libewf; verify ewf command tools |
| `exifprobe` | - | - | Yes | nix | - |
| `exiv2` | - | - | Yes | nix | - |
| `ext3grep` | - | - | Yes | nix | - |
| `ext4magic` | Yes | - | Yes | blackarch | - |
| `extundelete` | - | Yes | Yes | chaotic | - |
| `fcrackzip` | - | - | Yes | nix | - |
| `firmware-mod-kit` | Yes | - | - | blackarch | - |
| `foremost` | - | - | Yes | nix | - |
| `forensic-artifacts` | - | - | - | unverified | - |
| `forensics-colorize` | - | - | - | unverified | - |
| `galleta` | Yes | - | Yes | blackarch | - |
| `gdb` | - | - | Yes | nix | - |
| `gpart` | - | - | Yes | nix | - |
| `gparted` | - | - | Yes | nix | - |
| `grokevt` | Yes | - | - | blackarch | - |
| `guymager` | Yes | - | Yes | blackarch | - |
| `hashdeep` | Yes | - | Yes | blackarch | - |
| `inetsim` | Yes | - | - | blackarch | - |
| `jadx` | - | - | Yes | nix | - |
| `javasnoop` | Yes | - | - | blackarch | - |
| `libhivex-bin` | - | - | - | unverified | Nix hivex (related library/tools) |
| `libsmali-java` | - | - | - | unverified | - |
| `lvm2` | - | - | Yes | nix | - |
| `lynis` | - | - | Yes | nix | - |
| `mac-robber` | Yes | - | Yes | blackarch | - |
| `magicrescue` | Yes | - | Yes | blackarch | - |
| `md5deep` | - | - | - | unverified | BlackArch hashdeep (related tool family) |
| `mdbtools` | Yes | - | Yes | blackarch | - |
| `memdump` | Yes | - | - | blackarch | - |
| `metacam` | - | - | - | unverified | - |
| `missidentify` | Yes | - | Yes | blackarch | - |
| `myrescue` | Yes | - | Yes | blackarch | - |
| `nasm` | - | - | Yes | nix | - |
| `nasty` | - | - | Yes | nix | - |
| `ollydbg` | Yes | - | - | blackarch | - |
| `parted` | - | - | Yes | nix | - |
| `pasco` | Yes | - | Yes | blackarch | - |
| `pdf-parser` | Yes | - | Yes | blackarch | - |
| `pdfid` | Yes | - | Yes | blackarch | - |
| `plaso` | - | - | - | unverified | - |
| `polenum` | - | - | Yes | nix | - |
| `pst-utils` | - | - | - | unverified | - |
| `python3-capstone` | - | - | - | unverified | Nix python313Packages.capstone (Python bindings) |
| `python3-dfdatetime` | - | - | - | unverified | - |
| `python3-dfvfs` | - | - | - | unverified | - |
| `python3-dfwinreg` | - | - | - | unverified | - |
| `python3-distorm3` | - | - | - | unverified | - |
| `radare2` | - | - | Yes | nix | - |
| `readpe` | - | - | - | unverified | - |
| `recoverdm` | Yes | - | Yes | blackarch | - |
| `recoverjpeg` | Yes | - | Yes | blackarch | - |
| `reglookup` | Yes | - | - | blackarch | - |
| `regripper` | Yes | - | Yes | blackarch | - |
| `rephrase` | - | - | - | unverified | - |
| `rifiuti` | - | - | Yes | nix | - |
| `rifiuti2` | Yes | - | - | blackarch | - |
| `rizin-cutter` | - | - | - | unverified | Nix cutter (Rizin-powered GUI) |
| `rkhunter` | - | - | - | unverified | - |
| `rsakeyfind` | Yes | - | - | blackarch | - |
| `rz-ghidra` | - | - | Yes | nix | - |
| `safecopy` | Yes | - | Yes | blackarch | - |
| `samdump2` | Yes | - | Yes | blackarch | - |
| `scalpel` | Yes | - | Yes | blackarch | - |
| `scrounge-ntfs` | Yes | - | Yes | blackarch | - |
| `sleuthkit` | - | - | Yes | nix | - |
| `sqlitebrowser` | - | - | Yes | nix | - |
| `ssdeep` | - | - | Yes | nix | - |
| `tcpdump` | - | - | Yes | nix | - |
| `tcpflow` | - | - | Yes | nix | - |
| `tcpick` | - | - | - | unverified | - |
| `tcpreplay` | - | - | Yes | nix | - |
| `truecrack` | Yes | - | Yes | blackarch | - |
| `undbx` | Yes | - | Yes | blackarch | - |
| `unhide` | - | - | Yes | nix | - |
| `unrar / unar` | - | - | - | unverified | Kali alternative dependency; audit unrar and unar individually |
| `upx-ucl` | - | - | - | unverified | - |
| `vinetto` | Yes | - | - | blackarch | - |
| `wce` | Yes | - | Yes | blackarch | - |
| `winregfs` | - | - | - | unverified | - |
| `wireshark` | - | - | Yes | nix | - |
| `xmount` | - | - | - | unverified | - |
| `xplico` | Yes | - | - | blackarch | - |
| `yara` | - | - | Yes | nix | - |

### Featured

| Tool | B | C | N | First exact choice | Alternative/caution |
|---|---|---|---|---|---|
| `arkime` | - | - | - | unverified | Upstream source/container deployment to investigate |
| `cyberchef` | - | - | Yes | nix | - |
| `elastic` | - | - | - | unverified | Chaotic elasticsearch is a component; not the full Elastic Security stack |
| `elastic-agent` | - | - | - | unverified | - |
| `gvm` | - | - | - | unverified | BlackArch openvas and Nix gvm-tools/openvas-scanner are components only |
| `malcolm` | - | - | - | unverified | Upstream container deployment to investigate |
| `openvas` | Yes | - | - | blackarch | - |
| `osquery` | - | - | Yes | nix | - |
| `sigma` | Yes | - | - | blackarch | - |
| `snort` | Yes | - | Yes | blackarch | - |
| `suricata` | Yes | - | Yes | blackarch | - |
| `thehive` | - | - | - | unverified | Upstream container/source deployment to investigate |
| `velociraptor` | - | - | - | unverified | Nix rPackages.velociraptor is unrelated to the DFIR application. |
| `wazuh` | - | - | - | unverified | Upstream container deployment to investigate |
| `wireshark` | - | - | Yes | nix | - |
| `yara` | - | - | Yes | nix | - |
| `zeek` | Yes | - | Yes | blackarch | - |

## Implementation guidance for CMD Toolset

Do not automatically import Kali/Debian metapackages into Arch.
Use exact package IDs with provider annotations and group ownership;
do not assume name collisions are the same tool.
Prefer BlackArch or Chaotic when the reviewed package is available,
then Nixpkgs on a supported Linux platform as the requested fallback.
Consider official Arch/CachyOS packages first when already available.
Keep each selection disabled or deferred until its install source,
dependency conflicts, and required services are reviewed.
The source audit does not change any CMD Toolset installer or system package.
