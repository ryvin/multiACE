# Snorca-MultiAce "Patch Installer 18 Companion": feature-by-feature build/skip review

Date: 2026-12-21
Scope: read-only review of `ace-label-installer/` in Mnemonic3D/Snorca-MultiAce at `6151d262e8` (2026-12-17), compared with decay71/multiACE v2.00 and the Davinci-U1 rig. Nothing was run from the Snorca-MultiAce clone and the printer was not contacted.

Path shorthand used below:

- `SN/` = `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/ext/snorca/`
- `PAY/` = `SN/ace-label-installer/src/payload/`
- `D200/` = `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/rel200/multiace/` (decay71 v2.00 tarball; file hashes match the ones the Companion pins as "stock 2.00")
- `LOGS/` = `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/dec/` (klippy logs copied from the printer on 2026-12-18)

## Snapshot and how to read this

Everything here was true on **2026-12-21 for Snorca-MultiAce `6151d262e8`, decay71 v2.00 and a rig on PAXX `2.0.0-paxx12-23`** with two ACEs in multi mode, 0.4 high-flow nozzles and Snapmaker Orca as the slicer. File:line citations are pinned to those two trees and will drift.

Each recommendation is split into the part that holds across versions (**rule**) and the fact that currently decides it (**as of**), with the condition that reverses it (**flips if**) and a read-only **check**. Only one "skip" below rests on a rule alone (`screen`). The others are "not needed on today's rig", and say what would change that.

Rules used:

- **R1. No unsourced binary is loaded into a process on the printer.**
- **R2. Prefer upstream, then an HTTP-only sidecar, over a local patch to a decay71 or PAXX file.** Those files are replaced by every upgrade. This is a preference and can be outweighed by a real need.
- **R3. A patch to `kinematics/extruder*.py` or to the g-code rewrite is printer-safety-critical.** It needs a hardware test plan and is never taken for a hypothetical benefit.
- **R4. AGPL-3.0 code is not copied into this GPL-3.0 repo.** Own versions are written from behaviour.
- **R5. Do not build for a problem that has not been observed.** Record the cheap check that would observe it.

## Verdict

As of the snapshot, build none of it. Two items are worth sending upstream to decay71.

| Feature | What it does | Recommendation | Decided by | Flips if | Effort |
|---|---|---|---|---|---|
| `compat`: per-tool Pressure Advance | Lets a print calibrate PA on some heads and keep the slicer's PA on the others. Stock drops all slicer PA once flow calibration is on. | Skip for now. If needed, ask decay71 first (R2); an own patch is R3. | **Snapshot only:** `flow_calibrate` was `False` in all 18 logged dumps, so the gate was never active. | `flow_calibrate` is turned on with some heads left unchecked. Check in section 1. | Upstream issue: 1 h. Own patch: 2-3 days. |
| `compat`: direct-feed route | Lets preflight run on a printer with no connected ACE (hand-fed heads). | Skip for now. | **Rig configuration:** it activates only when every ACE is disconnected or absent. | The rig is run with all ACEs unplugged and prints go through preflight. | n/a |
| `compat`: skip disconnected ACEs in preflight (a bug fix bundled in the patch) | Stops a disconnected ACE's stale slot data from being planned into a print. | Upstream issue to decay71. | **Snapshot:** still unfixed in v2.00, v2.01.1 and `decay71/main` `ce7017c`. Relevance to the rig is plausible, not confirmed. | decay71 fixes it (drop the issue), or preflight is never used here (low priority). | 1 h |
| `speed`: faster direct-feed preparation | Skips most of the g-code rewrite when every filament is hand-fed. | Skip for now. | **Rig configuration:** it triggers only when no ACE slot is used. | Same as direct-feed, and preparation time is measured to be a problem. | n/a |
| `gzip`: compressed uploads | Adds a gzip upload endpoint that only the Snorca-MultiAce slicer calls. | Skip for now. If needed, ask decay71 first (R2). | **Snapshot only:** the slicer is Snapmaker Orca, so nothing calls the endpoint. | Snorca-MultiAce becomes the slicer, or large files are sent through the Cloudflare tunnel. | Upstream issue: 1 h. Own sidecar: 1-2 days. |
| `screen`: touchscreen "ACE" label | Draws the word "ACE" under toolhead icons by preloading a binary into the stock GUI. | Do not install. | **Rule R1.** The firmware build is irrelevant to this. | Source is published and the binary can be rebuilt from it. | n/a |

Facts about the Companion as a whole, as of `6151d262e8`:

- Its README says "The Patch Installer 18 Companion Windows and Linux downloads were withdrawn" (`SN/ace-label-installer/README.md:3`), and `SN/docs/snorca-guide.md:9` says the version 18 slicer was withdrawn too. The reason is not stated.
- The installer needs root SSH with a password and shows the host key fingerprint for acceptance on first connection, kept for that run only (`SN/ace-label-installer/src/printer.go:140,194-234`).
- It is pinned by hash to decay71 1.97/2.00 and the PAXX build 24 `print_task_config.py` (`PAY/pressure-advance.py:21,115`; `KNOWN` at `PAY/unified.py:14`), and refuses anything else. On the rig that means: refused today (build 23); accepted after a move to build 24 while decay71 stays at 2.00; refused again after any decay71 upgrade until Snorca-MultiAce adds that version. A hash-pinned patcher ties the upgrade schedule of two upstreams to a third party, which is the general case for R2.

## 1. `compat`: per-tool Pressure Advance

### What it solves

On the U1, "flow calibration" is the firmware's per-head Pressure Advance measurement. When the print preference `flow_calibrate` is on, the stock extruder ignores every `SET_PRESSURE_ADVANCE` from the slicer for the whole print, on all heads:

- decay71 v2.00 `D200/klipper/kinematics/extruder_ace.py:341-346`: if `print_task_config['flow_calibrate'] == True` and the state is `printing` or `paused`, it replies "flow calibration enabled, so not take effect." and returns.
- decay71 documents the same behaviour for the PAXX `extruder.py` in `D200/web/backend/preflight_core.py:2723-2727`.

So the choice is all-or-nothing: calibrate every used head, or use the slicer's PA on every head. A head that you chose not to calibrate gets neither a measurement nor the slicer's value.

The patch changes four things:

1. **Per-head gate.** `SET_PRESSURE_ADVANCE` is dropped only for heads whose bit is set in `print_task_config['flow_calib_extruders']`. Other heads keep the slicer's PA, but only when the open file carries a Snorca-MultiAce marker on line 3 (`PAY/multiace-pressure-advance-2.00.patch:454-470` for PAXX `extruder.py`, `PAY/multiace-pressure-advance-2.00-ace.patch:64-82` for decay71 `extruder_ace.py`).
2. **Two new G-code commands** (`...2.00.patch:393-452`). `SNORCA_CHECK_PA_HEADS` errors out if the file's head mask differs from the live preferences. `SNORCA_CALIBRATE_LOADED_TOOL` runs `FLOW_CALIBRATE` only if the head is active and its filament sensor reports filament.
3. **Preflight plumbing.** `/api/preflight/print` accepts `flow_cal_heads` (`...2.00.patch:166-172,174-198`), and `preflight_core.py` writes `FLOW_CALIBRATE_EXTRUDERS=<mask>` into the preferences line and the check command into the file header (`...2.00.patch:239-250,320-389`).
4. **Capability probe.** `/api/snorca/pa-version` and a `flow_cal_heads_supported` field in the preflight report (`...2.00.patch:92-100,178-188`). The slicer reads that field at `SN/src/slic3r/Utils/MultiACE.cpp:1127-1148`.

### What decay71 v2.00 already covers

- `pa_sync`: a spool's stored PA beats the measurement, and decay71 applies it directly to the stepper to get around the same stock gate (`D200/klipper/extras/ace.py:16929-17010`, `_set_head_pa` docstring).
- It already reads `flow_calib_extruders` when deciding whether to defer a head's calibration until after the auto-load (`D200/klipper/extras/ace.py:22594-22617`).
- It already moves the calibration block behind the auto-load so heads are loaded when measured (`D200/web/backend/preflight_core.py:2752` onward).

The remaining gap is narrow: slicer PA on unchecked heads while other heads are being calibrated. As of v2.01.1 and `decay71/main` `ce7017c` (2026-12-16) it is still open: `extruder_ace.py` has the same global gate at lines 345-348 in both.

### Does the rig have the problem?

As of the 2026-12-18 logs, no evidence that it does. This is a fact about how the printer was being used, not about the hardware or firmware, and it can change with one touchscreen setting.

- `LOGS/klippylogs_klippy.log*` contain 18 `print_task_config` dumps. All 18 show `'flow_calibrate': False`.
- The same logs have 2,127 `extruderN: pressure_advance: ...` lines (502 + 912 + 713), for example `extruder3: pressure_advance: 0.024000`. That is the slicer's PA being applied.
- `pa_sync = true` appears in the logged config.
- The six most recent jobs in `ts/jobs.json` were all sliced by Snapmaker Orca, and the three captured file heads start with the plain Orca header, not a multiACE preflight header. So the Snorca-MultiAce per-tool PA dialog is not in use.

Caveat: these logs were copied on 2026-12-18 around the v2.00 upgrade, so they mostly reflect 1.27b-era prints.

Read-only check to confirm on the printer:

```
curl -s "http://$DAVINCI_U1_HOST:7125/printer/objects/query?print_task_config" | jaq '.result.status.print_task_config | {flow_calibrate, flow_calib_extruders}'
```

How to read the result:

- `flow_calibrate: false`: the gate is inactive and the problem cannot occur. Skip stands.
- `flow_calibrate: true` with every used head checked in `flow_calib_extruders`: all heads are measured. Skip stands.
- `flow_calibrate: true` with a used head unchecked: that head gets neither a measurement nor the slicer's PA. **The answer flips** to "request it from decay71".

The value is per print, so run the check during or just after a print that used the settings in question.

One thing the logs do show: build 23's `print_task_config` already has the `flow_calib_extruders` field (5 dumps show `[True, True, True, True]`, 13 show all `False`). Whether build 23 accepts `FLOW_CALIBRATE_EXTRUDERS=` on `SET_PRINT_PREFERENCES` is not confirmed; that needs the file on the printer (`grep -n FLOW_CALIBRATE_EXTRUDERS /home/lava/klipper/klippy/extras/print_task_config.py`).

### Recommendation

**Skip for now. This rests only on the snapshot fact that `flow_calibrate` was off (R5).** There is no rule against the feature itself; if the check above flips, it is worth having.

What does hold across versions is how to get it:

- **First, upstream (R2).** Ask decay71 for a per-head gate in `extruder_ace.py` keyed on `flow_calib_extruders`. As of v2.00 decay71 owns that file and already reads that field, so it is a small change for them. Before filing, check the newest decay71 tag for the gate (`rg -n "flow calibration enabled" multiace/klipper/kinematics/extruder_ace.py`, then read the condition above it).
- **An own overlay is a last resort (R3).** It patches `kinematics/extruder.py` and `extruder_ace.py`, the files the mode switch copies over the live extruder, and has to be re-ported on every decay71 and PAXX upgrade.
- **A sidecar plugin cannot do this** on any version: the gate is inside Klipper's extruder object, out of reach of HTTP.
- **Own code is written from the behaviour described above, not from the patch text (R4).**

## 2. `compat`: direct-feed route and the disconnected-ACE fix

### Direct-feed route

Stock decay71 preflight returns HTTP 409 "no slots are loaded on the printer" when no ACE slot is loaded (`D200/web/backend/main.py`, hunk at `PAY/multiace-pressure-advance-2.00.patch:76-90`). The patch adds `_snorca_direct_context` (`...2.00.patch:29-74`), which builds a plan from heads whose filament sensor reports filament and which have a material and colour declared. It only activates when every ACE is disconnected or absent (`...2.00.patch:46-53`).

**Skip for now, on rig configuration alone.** As of the snapshot the rig has two connected ACEs, so this path cannot activate. It would become relevant if the rig were run with every ACE unplugged or absent and prints were started through decay71's preflight. Check: `curl -s "http://$DAVINCI_U1_HOST/multiace/api/state" | jaq '[.aces[] | {idx, connected, unit_present}]'` (field names as of v2.00, taken from the patch hunk).

### Disconnected-ACE fix (worth upstreaming)

One hunk is a genuine bug fix unrelated to Snorca-MultiAce. Stock `_live_slots_async` skips an ACE only when it has no presence sensor (`D200/web/backend/main.py:1366`). The patch also skips units with `connected is False` or `unit_present is False`, with the comment "Disconnected units can retain RFID and override data from their last poll" (`...2.00.patch:12-21`).

Relevance to the rig: the project memory records a failure mode where a USB hub reset leaves one ACE on a dead handle with stale `ready` state. A preflight run in that state could plan a print onto slots of an ACE that is not reachable. This is inference; it has not been observed on the rig, and it only matters if decay71 preflight is used to start prints.

Recommendation: file an upstream issue with decay71 describing the behaviour (R2). It is a one-line condition for them. Effort about 1 hour, no risk to the printer.

As of 2026-12-21 the condition is unchanged in v2.01.1 and `decay71/main` `ce7017c`. Before filing, check the newest tag: `git show <tag>:multiace/web/backend/main.py | rg -n -A12 "def _live_slots_async"` and look for a `connected` test. If it is there, drop the issue.

## 3. `speed`: faster direct-feed preparation

### What it solves

decay71's g-code rewrite (`rewrite_head_mode_to_file`, `D200/tools/post_process_virtual_toolheads.py:2523`) scans the file several times: cooling standbys, post-toolchange unretracts, the purge matrix and the body tool sequence. On the printer's CPU this is slow for large files.

The patch defines `direct_only` as: there is an assignment, there are no colour copies, and every entry has `kind == 'pin'` (`PAY/multiace-direct-feed-2.00.patch:44-47`). A `pin` is a hand-fed head (`D200/tools/post_process_virtual_toolheads.py:752-754`). When `direct_only` is true it:

- skips the unretract scan, the purge matrix and the body-tool scan (`...direct-feed-2.00.patch:59-76`),
- copies every line that does not start with `M`, `S`, `T` or `;` straight through (`...direct-feed-2.00.patch:85-90`),
- lets the auto-load injector return early when the file has no relevant marker (`...direct-feed-2.00.patch:98-134`). That fast path only runs when `only_heads` is a collection, which is head mode; multi mode passes `None` (`D200/tools/post_process_virtual_toolheads.py:5055,5079`).

### Does the rig have the problem?

Not in the snapshot configuration. With two ACEs in multi mode every assignment is `kind == 'ace'`, so `direct_only` is always false and the patch changes nothing. The only line that runs for everyone is a byte-counting micro-optimisation (`...direct-feed-2.00.patch:84`).

Whether preflight preparation is slow on the rig at all is unmeasured, because the logged prints did not go through preflight.

### Recommendation

**Skip for now, on rig configuration alone.** It flips only if the rig prints all-hand-fed jobs through preflight and the preparation time is measured to be a problem. Until it is measured there is nothing to fix (R5). If it is, raise it with decay71 (R2); any own change rewrites print g-code (R3).

## 4. `gzip`: compressed uploads

### What it solves

Stock `/api/preflight` takes a multipart upload and reads the whole file into memory before writing it (`data = await file.read()`, `D200/web/backend/main.py:1568`), with a 110 MB cap (`main.py:1223-1224`).

The patch adds `GET` and `POST /api/preflight/gzip-v1` (`PAY/receiver-variants.json`, patch for stock 2.00). The POST takes a raw gzip body with `X-Snorca-Size` and `X-Snorca-Sha256` headers, inflates it in 64 KiB blocks straight to disk, enforces size limits and verifies the SHA-256. It then runs the same preflight as the stock endpoint.

Only the Snorca-MultiAce slicer calls it: it probes the endpoint for files of 256 KiB or more and falls back to the stock upload when the probe fails (`SN/src/slic3r/Utils/MultiACE.cpp:1026-1082`).

So the benefit is fewer bytes on the wire and lower peak memory in the web backend, for Snorca-MultiAce users.

### Does the rig have the problem?

Not as of the snapshot. Nothing in use calls this endpoint: all 40 jobs in `ts/jobs.json` report `slicer = SnapmakerOrca` in their Moonraker metadata. (Snorca-MultiAce is a fork of Snapmaker Orca and may report the same name, so the stronger evidence is the six most recent jobs, whose captured headers are plain Orca.) The recent jobs are 26-44 MB, which is small on a wired LAN.

Two things would make it relevant: Snorca-MultiAce becoming the slicer, or prints being sent through the Cloudflare tunnel, where large request bodies are slower and may hit a body-size limit. Neither is the case today (the second is inference from the job history, not confirmed).

### Recommendation

**Skip for now. This rests only on the snapshot fact that Snapmaker Orca is the slicer.** If that changes, first check whether decay71 has added compressed upload to preflight by then: read the `/api/preflight` handler on the newest tag (`rg -n '"/api/preflight"' multiace/web/backend/main.py`). In v2.00 it is `await file.read()` on a multipart upload; the `gzip` that file does import is for stored queue exports, not for this upload. If not, ask for it on `/api/preflight`, ideally as standard `Content-Encoding: gzip` streaming to disk (R2).

An own version without patching `main.py` is possible: a small sidecar that inflates and forwards to `127.0.0.1:7126/api/preflight`, plus an nginx `location = /multiace/api/preflight/gzip-v1`. The slicer hard-codes that path, so the plugin's normal `/plugin/<name>/` route is not enough. As of v2.00 the nginx file is overwritten by decay71's installer, so this adds one more thing to re-apply after each upgrade. Effort 1-2 days. It is not printer-safety-critical, but it sits in the print-start path.

## 5. `screen`: touchscreen "ACE" label

### What it does

It shows the literal text "ACE" under each toolhead icon that an ACE feeds (`SN/docs/snorca-guide.md:101`). It does not show slot names, materials or colours.

Mechanism:

- `/etc/hooks/lmd.d/40-ace-label.sh` adds `libace-label.so` to `LD_PRELOAD` when the stock GUI starts (`PAY/40-ace-label.sh:21`).
- The library is an aarch64 ELF, not stripped, sha256 `932b3efb...0de7`. No source for it is in the repository (searched for its log strings across C, C++, Go, Python and shell files; none found).
- Its strings show what it does: it checks that `/usr/bin/gui` has sha256 `bd2d80e9...bda4`, runs a "code check" at the program's load address, subscribes to the Moonraker socket for `ace` fields `ace_heads`, `head_ace` and `aces`, and logs "label shown under head %d (%s) at x=%d y=%d". That is drawing into the GUI's own widget tree at build-specific addresses.

### Would it load, and does that matter?

As of the snapshot it would not load: the library and the installer both refuse any GUI other than the pinned build 24 binary (`PAY/unified.py:15,52-53`), and the rig is on `2.0.0-paxx12-23`. That the build 23 GUI has a different hash is inference; confirm with `sha256sum /usr/bin/gui` on the printer.

This is a fact about today's firmware and it is **not** the reason for the recommendation. On build 24 the library would load, and the recommendation would be the same (R1).

### Can ACE slot labels reach the stock screen without a closed binary?

**Yes for filament identity. No for new text or widgets.**

- **Yes, as of decay71 v2.00: filament type, colour, vendor and subtype per head.** decay71 already pushes each head's ACE slot identity into the stock `print_task_config` with the stock `SET_PRINT_FILAMENT_CONFIG` command, and reads the touchscreen's edits back (`D200/klipper/extras/ace_display.py:1-11`, `_push_rfid_info` at line 629, push lines at 681-782). The stock screen renders that with no injection. This is already running on the rig as part of decay71 v2.00.
- **No, as of PAXX build 23/24: an "ACE 2 / slot 3" style label, or any new text.** No documented hook lets Klipper, Moonraker or PAXX add a widget to the stock GUI. The Snorca-MultiAce library's need for a hash-pinned binary and an address check is the evidence: if a supported hook existed, it would not need them.
- **Open alternative for a full ACE view on the printer:** replace the stock GUI with HelixScreen. PAXX supports this as a config choice (`[components] gui: helixscreen`, referenced at `PAY/40-ace-label.sh:8,14`), and decay71's README points to a HelixScreen fork with multiACE support (`git show v2.00:README.md` lines 314-320). This project already has its own HelixScreen integration work (SP1-SP3 specs under `docs/superpowers/`).

### Recommendation

**Do not install. This is the one recommendation here that rests on a rule (R1) and not on the snapshot.** The library has no source, runs inside the touchscreen process, and draws into the GUI at addresses checked against one specific binary. No firmware or decay71 upgrade changes that.

It flips only if Snorca-MultiAce publishes the source and the shipped binary can be rebuilt from it. Then it is an ordinary judgement: a cosmetic label against a preload that must be rebuilt for every GUI build. If PAXX adds a supported way to put text on the stock screen, the preload is unnecessary and the question goes away.

If on-printer ACE visibility is wanted, the open route as of the snapshot is the existing HelixScreen track.

## Decisions for the user

1. **File the disconnected-ACE preflight issue with decay71?** It is the one finding that could affect this rig, and it is still open upstream as of `ce7017c`. A draft would go under `docs/superpowers/specs/` first, like the existing Snorca-MultiAce draft.
2. **Is Snorca-MultiAce going to replace stock Snapmaker Orca here?** This is the input most of the "skip for now" answers hang on. If yes, per-tool PA and gzip become relevant, and both go to decay71 first (R2). If no, they stay skipped.
3. **Run the two read-only checks** (`print_task_config` query in section 1, and `sha256sum /usr/bin/gui`) the next time the printer is reachable, to turn the two inferences into facts.

## Re-check triggers

| Trigger | What to re-verify | How |
|---|---|---|
| Flow calibration is turned on for a print | Per-tool PA (section 1): is any used head unchecked? | The `print_task_config` query in section 1, during or right after the print |
| decay71 is upgraded past v2.00, or before filing either upstream issue | Has upstream closed the per-head PA gate or the disconnected-ACE gap? Did `pa_sync`, `ace_display.py` or the nginx overwrite change? | The two `rg`/`git show` commands in sections 1 and 2 against the new tag |
| PAXX build 24 or later is installed | The installer's PAXX pin may now match (not a reason to install); whether the new build accepts `FLOW_CALIBRATE_EXTRUDERS=`; whether a supported screen hook exists | `sha256sum /usr/bin/gui /home/lava/klipper/klippy/extras/print_task_config.py`; `grep -n FLOW_CALIBRATE_EXTRUDERS` on that file; PAXX release notes |
| Snorca-MultiAce becomes the slicer, or prints start going through the Cloudflare tunnel | gzip upload (section 4), per-tool PA dialog (section 1) | Read a recent file's first lines for the Snorca-MultiAce marker on line 3. The metadata `slicer` field alone may not tell the two apart (section 4) |
| An ACE is removed, or a head is hand-fed with all ACEs unplugged | Direct-feed route and `speed` (sections 2 and 3) | The `/multiace/api/state` query in section 2 |
| Snorca-MultiAce ships a new Companion or publishes `libace-label.so` source | Hash pins (`KNOWN`, `TASK_CONFIG_SHA`, `SCREEN_GUI`); whether R1 still applies to `screen` | Read `PAY/unified.py` and `PAY/pressure-advance.py`; rebuild and compare sha256 |
| Nozzles change from 0.4 high-flow | Nothing in this document. It matters to the profileguard table only | n/a |

## Unverified items

- Build 23's `/usr/bin/gui` and `print_task_config.py` hashes differ from the build 24 pins (inference from the version number).
- Build 23 accepts `FLOW_CALIBRATE_EXTRUDERS=` (only the status field was seen in logs).
- The stale-ACE preflight scenario has not been reproduced.
- Why the Companion downloads were withdrawn.
- Only the six most recent of 40 jobs in `ts/jobs.json` had their file headers checked; all six were plain Snapmaker Orca. The metadata `slicer` field says `SnapmakerOrca` for all 40, but whether Snorca-MultiAce reports a different name there was not checked.
- The `connected` / `unit_present` field names in the `/multiace/api/state` query were taken from the patch hunk, not from a live response.
- The log evidence predates or straddles the v2.00 upgrade on 2026-12-18.
