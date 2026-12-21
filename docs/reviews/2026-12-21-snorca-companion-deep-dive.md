# Snorca "Patch Installer 18 Companion": feature-by-feature build/skip review

Date: 2026-12-21
Scope: read-only review of `ace-label-installer/` in Mnemonic3D/Snorca-MultiAce at `6151d262e8` (2026-12-17), compared with decay71/multiACE v2.00 and the Davinci-U1 rig. Nothing was run from the Snorca clone and the printer was not contacted.

Path shorthand used below:

- `SN/` = `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/ext/snorca/`
- `PAY/` = `SN/ace-label-installer/src/payload/`
- `D200/` = `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/rel200/multiace/` (decay71 v2.00 tarball; file hashes match the ones the Companion pins as "stock 2.00")
- `LOGS/` = `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/dec/` (klippy logs copied from the printer on 2026-12-18)

## Verdict

Build none of it now. Every Companion feature either serves the Snorca slicer (which the rig does not use), serves printers with no ACE, or needs PAXX build 24 (the rig is on build 23). Two small items are worth sending upstream to decay71.

| Feature | What it actually does | Do we have the problem? | Recommendation | Effort |
|---|---|---|---|---|
| `compat`: per-tool Pressure Advance | Lets a print calibrate PA on some heads and keep the slicer's PA on the others. Stock ignores all slicer PA once flow calibration is on. | No evidence. Flow calibration was off in every logged snapshot and slicer PA was being applied. | Skip. If wanted later, ask decay71 for it; do not carry an `extruder.py` patch. | Upstream issue: 1 h. Own patch: 2-3 days, printer-safety-critical. |
| `compat`: direct-feed route | Lets preflight run on a printer with no connected ACE (hand-fed heads). | No. The rig has 2 ACEs in multi mode. | Skip. | n/a |
| `compat`: skip disconnected ACEs in preflight (a bug fix bundled in the patch) | Stops a disconnected ACE's stale slot data from being planned into a print. | Plausible. The rig has a known "one ACE on a dead handle" failure mode. Not confirmed. | Upstream issue to decay71. | 1 h |
| `speed`: faster direct-feed preparation | Skips most of the g-code rewrite when every filament is hand-fed. | No. It only triggers when no ACE slot is used. | Skip. | n/a |
| `gzip`: compressed uploads | Adds a gzip upload endpoint that only the Snorca slicer calls. | No. Prints are sliced in Snapmaker Orca; nothing calls this endpoint. | Skip. If Snorca is adopted, ask decay71 for gzip upload support. | Upstream issue: 1 h. Own sidecar: 1-2 days. |
| `screen`: touchscreen "ACE" label | Draws the word "ACE" under toolhead icons by injecting a closed binary into the stock GUI. | No, and it would refuse to load on build 23. | Skip. Never install the binary. Filament identity per head already reaches the stock screen via decay71. | n/a |

Two facts that frame all of this:

- The Companion's own README says "The Patch Installer 18 Companion Windows and Linux downloads were withdrawn" (`SN/ace-label-installer/README.md:3`), and `SN/docs/snorca-guide.md:9` says the version 18 slicer was withdrawn too. The reason is not stated.
- The installer needs root SSH with a password and trusts the host key on first use (`SN/ace-label-installer/src/printer.go:194-234`). It refuses anything that is not hash-identical to decay71 1.97/2.00 plus the PAXX build 24 `print_task_config.py` (`PAY/pressure-advance.py:21,115`).

## 1. `compat`: per-tool Pressure Advance

### What it solves

On the U1, "flow calibration" is the firmware's per-head Pressure Advance measurement. When the print preference `flow_calibrate` is on, the stock extruder ignores every `SET_PRESSURE_ADVANCE` from the slicer for the whole print, on all heads:

- decay71 v2.00 `D200/klipper/kinematics/extruder_ace.py:341-346`: if `print_task_config['flow_calibrate'] == True` and the state is `printing` or `paused`, it replies "flow calibration enabled, so not take effect." and returns.
- decay71 documents the same behaviour for the PAXX `extruder.py` in `D200/web/backend/preflight_core.py:2723-2727`.

So the choice is all-or-nothing: calibrate every used head, or use the slicer's PA on every head. A head that you chose not to calibrate gets neither a measurement nor the slicer's value.

The patch changes four things:

1. **Per-head gate.** `SET_PRESSURE_ADVANCE` is dropped only for heads whose bit is set in `print_task_config['flow_calib_extruders']`. Other heads keep the slicer's PA, but only when the open file carries a Snorca marker on line 3 (`PAY/multiace-pressure-advance-2.00.patch:454-470` for PAXX `extruder.py`, `PAY/multiace-pressure-advance-2.00-ace.patch:64-82` for decay71 `extruder_ace.py`).
2. **Two new G-code commands** (`...2.00.patch:393-452`). `SNORCA_CHECK_PA_HEADS` errors out if the file's head mask differs from the live preferences. `SNORCA_CALIBRATE_LOADED_TOOL` runs `FLOW_CALIBRATE` only if the head is active and its filament sensor reports filament.
3. **Preflight plumbing.** `/api/preflight/print` accepts `flow_cal_heads` (`...2.00.patch:166-172,174-198`), and `preflight_core.py` writes `FLOW_CALIBRATE_EXTRUDERS=<mask>` into the preferences line and the check command into the file header (`...2.00.patch:239-250,320-389`).
4. **Capability probe.** `/api/snorca/pa-version` and a `flow_cal_heads_supported` field in the preflight report (`...2.00.patch:92-100,178-188`). The slicer reads that field at `SN/src/slic3r/Utils/MultiACE.cpp:1127-1148`.

### What decay71 v2.00 already covers

- `pa_sync`: a spool's stored PA beats the measurement, and decay71 applies it directly to the stepper to get around the same stock gate (`D200/klipper/extras/ace.py:16929-17010`, `_set_head_pa` docstring).
- It already reads `flow_calib_extruders` when deciding whether to defer a head's calibration until after the auto-load (`D200/klipper/extras/ace.py:22594-22617`).
- It already moves the calibration block behind the auto-load so heads are loaded when measured (`D200/web/backend/preflight_core.py:2752` onward).

The remaining gap is narrow: slicer PA on unchecked heads while other heads are being calibrated. v2.01.1 has not closed it (`git show v2.01.1:multiace/klipper/kinematics/extruder_ace.py` line 348 is the same global gate).

### Does the rig have the problem?

No evidence that it does.

- `LOGS/klippylogs_klippy.log*` contain 18 `print_task_config` dumps. All 18 show `'flow_calibrate': False`.
- The same logs have 2,127 `extruderN: pressure_advance: ...` lines (502 + 912 + 713), for example `extruder3: pressure_advance: 0.024000`. That is the slicer's PA being applied.
- `pa_sync = true` appears in the logged config.
- The six most recent jobs in `ts/jobs.json` were all sliced by Snapmaker Orca, and the three captured file heads start with the plain Orca header, not a multiACE preflight header. So the Snorca per-tool PA dialog is not in use.

Caveat: these logs were copied on 2026-12-18 around the v2.00 upgrade, so they mostly reflect 1.27b-era prints.

Read-only check to confirm on the printer:

```
curl -s "http://$DAVINCI_U1_HOST:7125/printer/objects/query?print_task_config" | jaq '.result.status.print_task_config | {flow_calibrate, flow_calib_extruders}'
```

`flow_calibrate: false` means the gate is inactive and the problem cannot occur. It only matters if the user starts turning flow calibration on for some heads.

One thing the logs do show: build 23's `print_task_config` already has the `flow_calib_extruders` field (5 dumps show `[True, True, True, True]`, 13 show all `False`). Whether build 23 accepts `FLOW_CALIBRATE_EXTRUDERS=` on `SET_PRINT_PREFERENCES` is not confirmed; that needs the file on the printer (`grep -n FLOW_CALIBRATE_EXTRUDERS /home/lava/klipper/klippy/extras/print_task_config.py`).

### Recommendation

Skip. If mixed calibration becomes wanted, file an upstream issue with decay71 asking for a per-head gate in `extruder_ace.py` keyed on `flow_calib_extruders`. decay71 already owns that file and already reads that field, so it is a small change for them.

Do not carry it as an overlay. It would mean patching `kinematics/extruder.py` and `extruder_ace.py`, the two files the mode switch copies over the live extruder, on every decay71 and PAXX upgrade. That is printer-safety-critical, and the benefit is zero while `flow_calibrate` stays off. A sidecar plugin cannot do this: the gate lives inside Klipper.

Licence: Snorca is AGPL-3.0 and this project is GPL-3.0, so any own version must be written from the behaviour described above, not from the patch text.

## 2. `compat`: direct-feed route and the disconnected-ACE fix

### Direct-feed route

Stock decay71 preflight returns HTTP 409 "no slots are loaded on the printer" when no ACE slot is loaded (`D200/web/backend/main.py`, hunk at `PAY/multiace-pressure-advance-2.00.patch:76-90`). The patch adds `_snorca_direct_context` (`...2.00.patch:29-74`), which builds a plan from heads whose filament sensor reports filament and which have a material and colour declared. It only activates when every ACE is disconnected or absent (`...2.00.patch:46-53`).

The rig has two connected ACEs, so this path can never activate. Skip.

### Disconnected-ACE fix (worth upstreaming)

One hunk is a genuine bug fix unrelated to Snorca. Stock `_live_slots_async` skips an ACE only when it has no presence sensor (`D200/web/backend/main.py:1366`). The patch also skips units with `connected is False` or `unit_present is False`, with the comment "Disconnected units can retain RFID and override data from their last poll" (`...2.00.patch:12-21`).

Relevance to the rig: the project memory records a failure mode where a USB hub reset leaves one ACE on a dead handle with stale `ready` state. A preflight run in that state could plan a print onto slots of an ACE that is not reachable. This is inference; it has not been observed on the rig, and it only matters if decay71 preflight is used to start prints.

Recommendation: file an upstream issue with decay71 describing the behaviour. It is a one-line condition for them. Effort about 1 hour, no risk to the printer.

## 3. `speed`: faster direct-feed preparation

### What it solves

decay71's g-code rewrite (`rewrite_head_mode_to_file`, `D200/tools/post_process_virtual_toolheads.py:2523`) scans the file several times: cooling standbys, post-toolchange unretracts, the purge matrix and the body tool sequence. On the printer's CPU this is slow for large files.

The patch defines `direct_only` as: there is an assignment, there are no colour copies, and every entry has `kind == 'pin'` (`PAY/multiace-direct-feed-2.00.patch:44-47`). A `pin` is a hand-fed head (`D200/tools/post_process_virtual_toolheads.py:752-754`). When `direct_only` is true it:

- skips the unretract scan, the purge matrix and the body-tool scan (`...direct-feed-2.00.patch:59-76`),
- copies every line that does not start with `M`, `S`, `T` or `;` straight through (`...direct-feed-2.00.patch:85-90`),
- lets the auto-load injector return early when the file has no relevant marker (`...direct-feed-2.00.patch:98-134`). That fast path only runs when `only_heads` is a collection, which is head mode; multi mode passes `None` (`D200/tools/post_process_virtual_toolheads.py:5055,5079`).

### Does the rig have the problem?

No. With two ACEs in multi mode every assignment is `kind == 'ace'`, so `direct_only` is always false and the patch changes nothing. The only line that runs for everyone is a byte-counting micro-optimisation (`...direct-feed-2.00.patch:84`).

Whether preflight preparation is slow on the rig at all is unmeasured, because the logged prints did not go through preflight.

### Recommendation

Skip. If preflight is adopted later and preparation time becomes a complaint, measure it first, then raise it with decay71. Any own change here rewrites print g-code, so it is printer-safety-critical.

## 4. `gzip`: compressed uploads

### What it solves

Stock `/api/preflight` takes a multipart upload and reads the whole file into memory before writing it (`data = await file.read()`, `D200/web/backend/main.py:1568`), with a 110 MB cap (`main.py:1223-1224`).

The patch adds `GET` and `POST /api/preflight/gzip-v1` (`PAY/receiver-variants.json`, patch for stock 2.00). The POST takes a raw gzip body with `X-Snorca-Size` and `X-Snorca-Sha256` headers, inflates it in 64 KiB blocks straight to disk, enforces size limits and verifies the SHA-256. It then runs the same preflight as the stock endpoint.

Only the Snorca slicer calls it: it probes the endpoint for files of 256 KiB or more and falls back to the stock upload when the probe fails (`SN/src/slic3r/Utils/MultiACE.cpp:1026-1082`).

So the benefit is fewer bytes on the wire and lower peak memory in the web backend, for Snorca users.

### Does the rig have the problem?

No. Nothing on the rig calls this endpoint. The recent jobs are 26-44 MB Snapmaker Orca files, which is small on a wired LAN.

It could matter in one case: sending prints through the Cloudflare tunnel, where large request bodies are slower and may hit a body-size limit. That is not how prints are sent today (inference from the job history, not confirmed).

### Recommendation

Skip. If Snorca becomes the slicer, file an upstream issue with decay71 asking for gzip upload support on `/api/preflight`, ideally as standard `Content-Encoding: gzip` and streaming to disk.

An own version without patching `main.py` is possible: a small sidecar that inflates and forwards to `127.0.0.1:7126/api/preflight`, plus an nginx `location = /multiace/api/preflight/gzip-v1`. The slicer hard-codes that path, so the plugin's normal `/plugin/<name>/` route is not enough. The nginx file is overwritten by decay71's installer, so this adds one more thing to re-apply after each upgrade. Effort 1-2 days. It is not printer-safety-critical, but it sits in the print-start path.

## 5. `screen`: touchscreen "ACE" label

### What it does

It shows the literal text "ACE" under each toolhead icon that an ACE feeds (`SN/docs/snorca-guide.md:101`). It does not show slot names, materials or colours.

Mechanism:

- `/etc/hooks/lmd.d/40-ace-label.sh` adds `libace-label.so` to `LD_PRELOAD` when the stock GUI starts (`PAY/40-ace-label.sh:21`).
- The library is an aarch64 ELF, not stripped, sha256 `932b3efb...0de7`. No source for it is in the repository (searched for its log strings across C, C++, Go, Python and shell files; none found).
- Its strings show what it does: it checks that `/usr/bin/gui` has sha256 `bd2d80e9...bda4`, runs a "code check" at the program's load address, subscribes to the Moonraker socket for `ace` fields `ace_heads`, `head_ace` and `aces`, and logs "label shown under head %d (%s) at x=%d y=%d". That is drawing into the GUI's own widget tree at build-specific addresses.

### Does the rig need it, and would it work?

No on both counts. The library and the installer both refuse any GUI other than the pinned build 24 binary (`PAY/unified.py:15,52-53`). The rig is on `2.0.0-paxx12-23`. That the build 23 GUI has a different hash is inference; confirm with `sha256sum /usr/bin/gui` on the printer.

### Can ACE slot labels reach the stock screen without a closed binary?

**Yes for filament identity. No for new text or widgets.**

- **Yes: filament type, colour, vendor and subtype per head.** decay71 already pushes each head's ACE slot identity into the stock `print_task_config` with the stock `SET_PRINT_FILAMENT_CONFIG` command, and reads the touchscreen's edits back (`D200/klipper/extras/ace_display.py:1-11`, `_push_rfid_info` at line 629, push lines at 681-782). The stock screen renders that with no injection. This is already running on the rig as part of decay71 v2.00.
- **No: an "ACE 2 / slot 3" style label, or any new text.** No documented hook lets Klipper, Moonraker or PAXX add a widget to the stock GUI. The Snorca library's need for a hash-pinned binary and an address check is the evidence: if a supported hook existed, it would not need them.
- **Open alternative for a full ACE view on the printer:** replace the stock GUI with HelixScreen. PAXX supports this as a config choice (`[components] gui: helixscreen`, referenced at `PAY/40-ace-label.sh:8,14`), and decay71's README points to a HelixScreen fork with multiACE support (`git show v2.00:README.md` lines 314-320). This project already has its own HelixScreen integration work (SP1-SP3 specs under `docs/superpowers/`).

### Recommendation

Skip, and do not install the binary. Preloading an unsourced library into the touchscreen process is a risk with a cosmetic payoff. If on-printer ACE visibility is wanted, the existing HelixScreen track is the open route.

## Decisions for the user

1. **File the disconnected-ACE preflight issue with decay71?** It is the one finding that could affect this rig. A draft would go under `docs/superpowers/specs/` first, like the existing Snorca draft.
2. **Is Snorca going to replace Snapmaker Orca here?** If yes, per-tool PA and gzip become relevant, and both should be requested from decay71 rather than patched locally. If no, nothing in the Companion applies.
3. **Run the two read-only checks** (`print_task_config` query above, and `sha256sum /usr/bin/gui`) the next time the printer is reachable, to turn the two inferences into facts.

## Unverified items

- Build 23's `/usr/bin/gui` and `print_task_config.py` hashes differ from the build 24 pins (inference from the version number).
- Build 23 accepts `FLOW_CALIBRATE_EXTRUDERS=` (only the status field was seen in logs).
- The stale-ACE preflight scenario has not been reproduced.
- Why the Companion downloads were withdrawn.
- Only the six most recent of 40 jobs in `ts/jobs.json` were checked for slicer; all six were Snapmaker Orca.
- The log evidence predates or straddles the v2.00 upgrade on 2026-12-18.
