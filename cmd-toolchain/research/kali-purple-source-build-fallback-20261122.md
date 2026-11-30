# Kali Purple source-build fallback audit

Date: 2026-11-22. Research only; no system modifications or builds.

A missing exact package name does not mean the tool has no source code.
Verified GitHub repositories are upstream candidates, not verified binaries.

## Route breakdown

| Route | Count | Plan |
|---|---:|---|
| arch | 5 | Native Arch packages; no build necessary |
| alias | 8 | Existing package under another name; verify executable |
| python | 8 | Isolated Python build via pixi/mise after dependency review |
| source | 11 | Source-build candidate; inspect release, dependencies, PKGBUILD |
| service | 8 | Platform or service; prefer OCI/Compose or vendor setup |
| special | 3 | Kali/Debian-specific; do not auto build on Arch |

## Complete 43-item matrix

| Kali name | Strategy | Source | Last GitHub push | Build/packaging note |
|---|---|---|---|---|
| `7zip` | arch | [source](https://archlinux.org/packages/extra/x86_64/7zip/) / [GitHub](https://github.com/ip7z/7zip) | 2026-11-07T11:22:53Z | Arch extra/7zip package exists |
| `afflib-tools` | alias | [source](https://github.com/sshock/AFFLIBv3) | 2026-11-02T02:47:18Z | BlackArch afflib, verify included CLI utilities |
| `arkime` | service | [source](https://github.com/arkime/arkime) | 2026-11-20T20:02:54Z | Upstream native build available but complex packet-capture/index service |
| `creddump7` | python | [source](https://github.com/CiscoCXSecurity/creddump7) | 2020-10-02T13:25:16Z | Legacy Python forensic utility; manually inspect dependencies |
| `cryptsetup-initramfs` | special | [source](https://salsa.debian.org/cryptsetup-team/cryptsetup) | - | Debian initramfs hook not appropriate for CachyOS mkinitcpio/dracut |
| `cryptsetup-nuke-password` | special | [source](https://salsa.debian.org/pkg-security-team/cryptsetup-nuke-password) | - | Kali-specific destructive LUKS modification; never auto install |
| `defectdojo` | service | [source](https://github.com/DefectDojo/django-DefectDojo) | 2026-11-21T17:57:09Z | Official Docker Compose service stack recommended |
| `edb-debugger` | alias | [source](https://github.com/eteran/edb-debugger) | 2026-11-19T15:22:11Z | BlackArch edb, check exact tool equivalence |
| `elastic` | service | [source](https://github.com/elastic/elasticsearch) | 2026-11-21T17:30:26Z | Elasticsearch is only a component of Elastic Security; check licenses |
| `elastic-agent` | service | [source](https://github.com/elastic/elastic-agent) | 2026-11-21T17:03:32Z | Go source can build; managed service/enrollment separate |
| `ewf-tools` | alias | [source](https://github.com/libyal/libewf-legacy) | 2026-11-15T15:45:15Z | Nix libewf, confirm which EWF binaries are provided |
| `forensic-artifacts` | python | [source](https://github.com/ForensicArtifacts/artifacts) | 2026-11-01T06:41:10Z | Mostly machine-readable forensic data and Python validator |
| `forensics-colorize` | source | [source](https://github.com/jessek/colorize) | 2021-09-29T02:00:31Z | Small legacy script; verify license and interpreter |
| `gvm` | service | [source](https://github.com/greenbone/gvmd) | 2026-11-20T09:57:28Z | Greenbone gvmd is only one component; full service stack required |
| `impacket-scripts` | alias | [source](https://github.com/fortra/impacket) | 2026-11-18T19:45:40Z | BlackArch impacket-ba or isolated Fortra impacket |
| `kali-autopilot` | special | [source](https://gitlab.com/kalilinux/packages/kali-autopilot) | - | Kali-specific GitLab package; requires Arch port rather than generic build |
| `libhivex-bin` | alias | [source](https://github.com/libguestfs/hivex) | 2026-11-19T09:46:51Z | Nix hivex, verify executables |
| `libsmali-java` | source | [source](https://github.com/google/smali) | 2026-08-25T14:50:51Z | Google-maintained smali; Java/Gradle |
| `malcolm` | service | [source](https://github.com/cisagov/Malcolm) | 2026-11-19T22:21:31Z | Official Docker/Podman Compose or ISO deployment |
| `md5deep` | alias | [source](https://github.com/jessek/hashdeep) | 2025-09-20T21:28:41Z | BlackArch hashdeep, verify md5deep executable |
| `metacam` | source | [source](https://salsa.debian.org/pkg-security-team/metacam) | - | Legacy upstream website and Debian source; possible C build patches |
| `nipper-ng` | source | [source](https://github.com/arpitn30/nipper-ng) | 2022-06-28T09:36:50Z | Old C code on third-party GitHub mirror |
| `osrframework` | python | [source](https://pypi.org/project/osrframework/) | - | Original GitHub repository unavailable; PyPI and third-party forks exist |
| `plaso` | python | [source](https://github.com/log2timeline/plaso) | 2026-11-21T15:32:46Z | Python forensic tool; substantial native dependencies |
| `pst-utils` | arch | [source](https://archlinux.org/packages/extra/x86_64/libpst/) | - | Arch extra/libpst provides readpst, lspst, pst2ldif |
| `python3-capstone` | alias | [source](https://github.com/capstone-engine/capstone) | 2026-11-21T19:08:42Z | Existing Nix capstone Python bindings |
| `python3-dfdatetime` | python | [source](https://github.com/log2timeline/dfdatetime) | 2026-10-31T06:06:28Z | Isolated Python package |
| `python3-dfvfs` | python | [source](https://github.com/log2timeline/dfvfs) | 2026-10-31T07:42:49Z | Isolated Python package |
| `python3-dfwinreg` | python | [source](https://github.com/log2timeline/dfwinreg) | 2026-10-31T07:12:25Z | Isolated Python package |
| `python3-distorm3` | python | [source](https://github.com/gdabah/distorm) | 2023-10-10T22:28:13Z | Older Python/C extension; review Python 3.14 compatibility |
| `readpe` | source | [source](https://github.com/mentebinaria/readpe) | 2026-08-25T19:22:31Z | Native PE parser and CLI tools |
| `rephrase` | source | [source](https://salsa.debian.org/pkg-security-team/rephrase) | - | Legacy upstream website and Debian source package |
| `rizin-cutter` | alias | [source](https://github.com/rizinorg/cutter) | 2026-11-13T11:28:02Z | Nix cutter package exists |
| `rkhunter` | arch | [source](https://archlinux.org/packages/extra/x86_64/rkhunter/) / [GitHub](https://github.com/Rootkit-Hunter/rkhunter) | 2024-11-12T14:37:24Z | Arch extra/rkhunter exists |
| `tcpick` | source | [source](https://github.com/athomason/tcpick) | 2012-01-12T07:04:37Z | Old C GitHub mirror last modified 2012; needs compatibility review |
| `thehive` | service | [source](https://github.com/TheHive-Project/TheHive) | 2025-07-25T13:57:27Z | Old GitHub repo archived; maintained vendor distribution differs |
| `unrar / unar` | arch | [source](https://archlinux.org/packages/extra/x86_64/unarchiver/) | - | Split into Arch extra/unrar and extra/unarchiver |
| `upx-ucl` | arch | [source](https://archlinux.org/packages/extra/x86_64/upx/) / [GitHub](https://github.com/upx/upx) | 2026-11-21T13:04:11Z | Arch extra/upx exists |
| `velociraptor` | source | [source](https://github.com/Velocidex/velociraptor) | 2026-11-21T13:05:51Z | Go source builds; server and agent configuration separate |
| `wazuh` | service | [source](https://github.com/wazuh/wazuh) | 2026-11-21T12:07:36Z | Official Docker stack recommended |
| `winregfs` | source | [source](https://codeberg.org/jbruchon/winregfs) | - | Codeberg source, FUSE filesystem tool |
| `xmount` | source | [source](https://github.com/mika/xmount) | 2013-07-23T08:04:59Z | Legacy FUSE source; GitHub mirror last modified 2013 |
| `zaproxy` | source | [source](https://github.com/zaproxy/zaproxy) | 2026-11-20T16:24:45Z | OWASP ZAP Java/Gradle app, not ZAP Python client |

## Safe CMD Toolset integration requirements

- Source priority should include already installed packages and official
  Arch/CachyOS packages, existing BlackArch or Chaotic binaries, then Nix.
- Keep a source build as last resort. Pin a reviewed upstream release commit
  and download/checksum all build inputs before attempting installation.
- Use makepkg in an isolated clean user build environment for C/C++/Java/Go.
  Use pixi/mise for Python and lock dependencies per project.
- A verified GitHub URL does not prove source builds without patches.
  New source adapters need documented builds, runtime checks and tests.
- Forensics tools used on potentially untrusted input should be sandboxed.
- Do not automatically enable services, modify LUKS or inject Debian hooks.
- Multi-service projects require explicit Compose planning and resource checks.
- Maintain install manifests and update/uninstall/rollback behavior for outputs.
