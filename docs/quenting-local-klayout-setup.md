# Project-local KLayout setup (Windows)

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

The official download page currently lists 0.30.14 as unavailable for Windows and 0.30.13 as the newest Windows ZIP. The script pins that available Windows archive rather than assuming the Linux/macOS version is also available for Windows.

## Verify

```powershell
$env:QUENTING_KLAYOUT_EXECUTABLE
& $env:QUENTING_KLAYOUT_EXECUTABLE -v
python -m idiot.quenting.host_preflight
```

The `.tools/` directory is Git-ignored. Do not commit downloaded binaries or extracted tool files.

## DRC is a separate configuration

KLayout alone is not a process design kit. A real DRC run additionally requires a trusted process-specific rule deck and an approved exact PDK manifest digest:

- `QUENTING_DRC_DECK_PATH`
- `QUENTING_DRC_OUTPUT_ROOT`
- `QUENTING_DRC_PDK_DIGEST`

Do not substitute a synthetic deck or fixture and call it foundry verification. A successful KLayout process still requires interpretation and review of the emitted report.
