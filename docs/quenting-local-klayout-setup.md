# Project-local KLayout setup (Windows)

KLayout is an optional external tool. Quenting does not install or update it automatically.

**Official download page:** https://www.klayout.de/build.html

Choose the Windows 64-bit ZIP archive (`klayout-0.30.13-win64.zip`), not the installer. The official page lists 0.30.14 as unavailable for Windows and publishes the ZIP checksum for 0.30.13. The ZIP contains the executable and required DLLs and can be run after extraction without a system installation.

Quenting uses a portable KLayout ZIP under `.tools/klayout/`. It does not run the KLayout installer, write to Program Files, modify the machine PATH, or require administrator privileges.

## Provision KLayout in this checkout

From the repository root, open PowerShell and dot-source the bootstrap:

```powershell
. .\scripts\setup_klayout.ps1
```

Dot-sourcing is intentional: it leaves `QUENTING_KLAYOUT_EXECUTABLE` and the local executable directory in the current PowerShell process environment. Start Quenting Studio from that same shell so its process inherits the setting.

The script:

1. downloads the pinned official Windows 64-bit portable ZIP (currently 0.30.13);
2. checks the archive against the MD5 published on KLayout's official download page;
3. extracts it into `.tools/klayout/0.30.13/`;
4. probes `klayout_app.exe -v`;
5. sets process-local `QUENTING_KLAYOUT_EXECUTABLE` and PATH values.

The setup is deliberately pinned to the Windows package available on the official page. When a newer Windows ZIP becomes available, update the pinned version and checksum after reviewing the release page.

## Verify

```powershell
$env:QUENTING_KLAYOUT_EXECUTABLE
& $env:QUENTING_KLAYOUT_EXECUTABLE -v
python -m idiot.quenting.host_preflight
```

The `.tools/` directory is Git-ignored. Do not commit downloaded binaries or extracted tool files. To download manually, use the official page above; Quenting's setup script performs the same project-local extraction and checksum verification.

## DRC is a separate configuration

KLayout alone is not a process design kit. A real DRC run additionally requires a trusted process-specific rule deck and an approved exact PDK manifest digest:

- `QUENTING_DRC_DECK_PATH`
- `QUENTING_DRC_OUTPUT_ROOT`
- `QUENTING_DRC_PDK_DIGEST`

Do not substitute a synthetic deck or fixture and call it foundry verification. A successful KLayout process still requires interpretation and review of the emitted report.
