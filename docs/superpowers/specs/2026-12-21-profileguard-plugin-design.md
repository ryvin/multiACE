# Print-start profile guard: catch a filament profile sliced too cold / too fast for the nozzle

**Date:** 2026-12-21
**Status:** draft (spec only, nothing implemented, nothing deployed, printer not contacted)
**Scope:** any Snapmaker U1 running decay71 multiACE with its plugin host. Nothing in the design is
specific to one printer: nozzle type, head count, the filament → head map and array shapes are read
at run time, and thresholds are data.
**Evidence and defaults come from one rig and one moment:** Davinci-U1 on 2026-12-21, PAXX
`2.0.0-paxx12-23`, decay71 multiACE v2.00 (the incident print of 12-17 ran on 1.27b), four 0.4
high-flow nozzles fitted 12-08, files from Snapmaker Orca 2.3.1-2.4.2. Section 3 describes that
snapshot. Section 5.9 lists what the plugin assumes about it and how it notices when an assumption
stops holding. `D/` file:line citations are pinned to decay71 v2.00.

Source shorthand used in citations (all read-only, captured before this session):

| Tag | Path |
|---|---|
| `D/` | `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/rel200/multiace/` (decay71 v2.00 release tarball, `VERSION` = `2.00`) |
| `K` | `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/dec/klippylogs_klippy.log` (printer klippy.log, captured 2026-12-18) |
| `J` | `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/ts/jobs.json` (Moonraker job history, 40 jobs, 2026-12-06 to 12-17) |
| `G` | `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/ts/tail_Shoehei_Ohta.txt` (last 120 kB of the failing gcode) |
| `R` | `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/guard_scripts/replay.py` (rule replay written for this spec) |

The scratchpad is session storage. Before implementing, copy `J` and the three `tail_*.txt` files into the
plugin's `tests/fixtures/`; they are the only recorded evidence.

---

## 1. Problem

A gcode file reached the printer with one filament's profile set to `nozzle_temperature = 200` and
`filament_max_volumetric_speed = 30`. That filament was mapped to Head 4 (`extruder3`). The head
paused 7 times for "heavy resistance". Nothing between the slicer and the first extruded millimetre
looks at the per-filament temperature or flow cap:

- decay71's preflight does not read either value (section 3.2).
- Snapmaker Orca accepted the profile because 200 °C sits inside the profile's own declared range,
  `nozzle_temperature_range_low/high = 195 / 200` for that filament (`G`:3758-3759).
- The print was not routed through decay71's preflight at all (section 3.3), so a preflight-only
  check would not have fired.

## 2. Evidence

### 2.1 The failing file

Footer of the failing gcode (`G`, Snapmaker Orca 2.4.2):

| Field (`G` line) | f0 | f1 | f2 | f3 |
|---|---|---|---|---|
| `filament_settings_id` (3582) | Jayo PLA Basic | **CCTREE PLA Matte** | Jayo PLA Basic | eSun PLA Basic |
| `filament_type` (3594) | PLA | PLA | PLA | PLA |
| `nozzle_temperature` (3756) | 220 | **200** | 220 | 215 |
| `filament_max_volumetric_speed` (3571) | 40 | **30** | 40 | 40 |
| `nozzle_volume_type` (3762) | high_flow | high_flow | high_flow | high_flow |

The bad filament is **index 1**, not index 3. It printed on Head 4 because the stock firmware maps
filament index to physical extruder at print start: `print_task_config.extruder_map_table` was
`[2, 3, 0, 1, 0, …]` (`K`:5876; the same value on all 36 dumps in the three captured klippy logs).
Filament 1 → `extruder3`. Any guard that reads the arrays positionally as "head N" reports the wrong
head.

### 2.2 Bench A/B (from the project memory note, not re-measured)

`~/.claude/projects/-mnt-e-Code-multiACE/memory/head4-heavy-resistance-was-slicer-temp.md`: Head 4,
HF 0.4, idle bench, coil delta at 200 → 220 → 200 °C: 3094 / 1135 / 2997 at 3 mm/s and
5197 / 3662 / 5273 at 8 mm/s filament feed. Those feeds are 7.2 and 19.2 mm³/s for 1.75 mm filament
(feed × 2.405 mm²). So at 200 °C the head already works 2.7× harder at 7 mm³/s, far below the 30
the slicer was allowed to ask for.

### 2.3 What the other recorded jobs say

`J` holds the Moonraker metadata of 32 distinct files (40 jobs). Read against the incident:

- 220 °C with a 12 or 15 cap: `Snapmaker_PLA_2h3m` and `xuehua_PLA_3h40m`, completed.
- 220 °C with a **40** cap: three "LA Dodgers … Display" files, completed; and filaments 0 and 2 of
  the failing file itself. The memory note attributes the pauses to Head 4 only.
- 210 °C with a 12 cap: three `Davinci_Head_Slot_Test_R*` files, completed 2026-12-15, after the
  12-08 high-flow swap.

So the cap alone does not predict the failure (40 at 220 °C is fine, and it is also what
Snapmaker's own HF PLA profiles ship: `Snapmaker PLA Matte @U1.json` and
`Snapmaker PLA SnapSpeed @U1.json` carry `nozzle_temperature [215|220, 220]` with
`filament_max_volumetric_speed [22|20, 40]` in the Snorca-MultiAce checkout, commit `6151d262e8`). A low
temperature alone does not predict it either (210/12 completed). The failure is the
**combination**: a cap far above what that temperature can melt.

Not re-derived here: coil-delta levels of heads 1–3 during the Ohtani prints. "Only Head 4 paused"
rests on the memory note.

## 3. What exists as of 2026-12-21 (decay71 v2.00, PAXX `2.0.0-paxx12-23`)

Everything in this section is a reading of those two versions. Re-read it against the new tree on
any decay71 or PAXX upgrade (5.9 says which parts the plugin depends on).

### 3.1 Nozzle type is a first-class Klipper field

- Each extruder reports `nozzle_diameter` and `nozzle_volume_type` in `get_status`
  (`D/klipper/kinematics/extruder_ace.py`:706-707); valid types are `standard` and `high_flow`
  (:32). Stock macros read the same field as `printer['extruder%d'].nozzle_volume_type`
  (`K`:1235-1241).
- decay71's web backend already fetches it: `_machine_nozzle_types()` queries
  `extruder`, `extruder1..3` over Moonraker and returns `{head: 'standard'|'high_flow'}`; a missing
  value means unknown, never standard (`D/web/backend/main.py`:1053-1073).
- It is placed in the preflight context as `head_ctx["head_nozzle_types"]` (`main.py`:1536-1538)
  and documented (`D/docs/LOADOUT_API.md`:70). **Nothing consumes it**: a search of the v2.00 tree
  finds the key only at those two places. Unchanged in `v2.01.1` and `decay71/main` (`ce7017c`):
  same two lines.

### 3.2 Preflight parses the footer, but not these fields

`parse_meta` (`D/web/backend/preflight_core.py`:136-259) keeps the first 300 and last 2000 lines and
extracts: `filament_settings_id` (:163-164), colours and `filament_type` (:189-190), ACE count
(:191), `nozzle_diameter` (:218, gated to FOrca files by `nozzle_context` :262-294),
`filament used [g]` (:203, :237), thumbnails. A search of the whole v2.00 tree for `volumetric` and
`nozzle_temperature` finds no parser (one unrelated comment each in
`tools/post_process_virtual_toolheads.py`:2149 and `web/frontend/gcode_preview_worker.js`:194). The
same search on local refs `v2.01.1` and `decay71/main` (`ce7017c`) gives the same result.

Checks preflight does make: already-processed file (`preflight_core.py`:2227-2244), material
availability and remap material mismatch (:607-633, :2270), mixed nozzle diameters for FOrca files
(:262-294). Its only refusal mechanism is `raise PreflightRejected` → HTTP 409 (:114-124). There is
no "warning the user can acknowledge" channel in the report dict (`build_report` :2207-2353).

### 3.3 Preflight is optional, and the failing print bypassed it

- Preflight runs only for files sent to `/api/preflight` or the inbox (`main.py`:1560, :2260). Files
  started from Snapmaker Orca, Fluidd or the touchscreen never pass through it.
- The failing file carries neither `; multiACE processed:` nor `; multiACE auto-load:` in its
  captured head (30 kB) and tail (120 kB); those are the markers `detect_processed` looks for
  (`D/tools/post_process_virtual_toolheads.py`:2129-2138). The head-mapping in force was the stock
  `extruder_map_table` (section 2.1). **Inference:** it was sent from Snapmaker Orca with the stock
  mapping dialog. To confirm, ask the user (open question 1).

### 3.4 Plugin surface

- Discovery: decay71 probes ports 8089–8098 for `GET /integration-manifest` and proxies
  `/plugin/<name>/…` (`main.py`:231, :7405-7426, :7465-7488).
- Plugin API: only `/api/plugin-api/state`, `/aces`, `/gcode` (`main.py`:7493-7503). **A plugin
  cannot add anything to the preflight dialog.**
- Notifications: the web UI turns Klipper console lines into notifications. A line containing
  `[multiACE]` whose body starts with `[warn]` becomes amber; `!!` plus `[multiACE]` becomes red
  (`main.py`:6716-6752). `[respond]` is configured on the printer (`K`:11), so a plugin can raise a
  decay71 notification by sending `RESPOND` through Moonraker, with no change to decay71.

### 3.5 Structured source for the per-filament values

Structured check: Moonraker `metadata` of the jobs in `J` → fields `nozzle_temp`,
`filament_max_volumetric_speed`, `filament_type`, `filament_weight`, `filament_volume_type`,
`nozzle_diameter_list` **exist** (the first four on all 40 jobs). For the failing job (`0001E1`):
`nozzle_temp = [220, 200, 220, 215]`, `filament_max_volumetric_speed = [40, 30, 40, 40]`. The guard
reads Moonraker metadata first and parses the gcode footer only as a fallback.

These names are this firmware's, not upstream Moonraker's. Upstream documents `filament_temps` and
`filament_weights` and has no volumetric field; none of the 40 jobs carries either upstream name.
So the metadata schema is a property of the PAXX Moonraker build and can change with it (5.9, A4).

Two traps seen in `J`:

- Job `0001DD` has 4 filaments but 8 entries: `nozzle_temp = [205,210,200,200,220,220,210,210]`,
  `filament_max_volumetric_speed = [12,30,12,30,12,40,12,40]`, with
  `process_flow_support = ['standard','high_flow']`. **Assumption:** the values are interleaved
  per filament as (standard, high_flow). It fits the caps (12 vs 30/40) but is not confirmed
  against Snapmaker Orca's writer.
- `filament_volume_type` in that job has 5 entries for 4 filaments, and `xuehua` declares
  `standard` although the machine is high-flow. The file's own nozzle-type claim is not trusted;
  the machine's `nozzle_volume_type` is.

## 4. Decision

The rules behind the decision, which do not depend on versions:

- **P1. Guard where every print passes.** Prints reach this printer from several senders. A check
  in one sender (a slicer, or an optional preflight) misses the rest.
- **P2. Prefer an HTTP-only plugin over patching a vendor file.** A patch is re-ported on every
  upgrade; a plugin is not.
- **P3. Key on what the printer reports at run time** (nozzle type, head map), never on what the
  file claims or on what this rig had on the day of writing.
- **P4. A guard that cannot read its inputs says so and does not stop the print.**
- **P5. Thresholds are data with a stated basis,** not constants in code.

What they select today, given section 3:

1. **Build it as a sidecar plugin, `multiace_plugins/profileguard/`** (design question 1, option c).
2. **Rules are a temperature-banded flow-cap table** keyed by (material, nozzle type, diameter),
   in an editable JSON file with defaults (question 2).
3. **Ship in observe mode first** (notify + log, no pause). Arm pause-on-BLOCK only after one live
   test of pausing during the U1 start sequence (question 3).
4. **File an upstream issue with decay71** proposing the same check inside preflight, using the
   already-plumbed `head_nozzle_types`. Draft it only; file after the plugin has caught or cleanly
   passed a few real prints (house rule from `2026-10-12-airlog-relative-chew-upstream-issue.md`).
5. **No overlay patch.**

### Why this placement (as of decay71 v2.00)

| Option | Covers the path the failure took | Can block before extrusion | Survives decay71 upgrades | Verdict |
|---|---|---|---|---|
| (a) decay71 preflight, upstream | No (3.3) | Yes, 409 or a new warning field | Yes, once merged | Follow-up, not the fix |
| (b) overlay patch on `preflight_core.py` | No (3.3) | Yes | No. The file is 3043 lines, is also served to the browser's Pyodide worker (`preflight_core.py`:1-23), and the README already records one overlay dropped on v2.00 because upstream moved (`ops/decay71_overlay/README.md`) | Rejected |
| (c) sidecar plugin | **Yes**: watches Klipper, independent of who started the print | Pause within seconds of start; no true pre-start veto | Yes: decay71 upgrades do not touch plugins | **Chosen** |
| (d) Klipper macro | Yes | Yes | Yes | Rejected for v1, see below |

(d) in detail: stock `PRINT_START` runs every `[gcode_macro _PRINT_START_*]` section (`K`:143-159),
so a hook exists. But a macro cannot read file metadata or do HTTP, so the sidecar would have to
push each file's numbers into a gcode variable before the print starts. For "upload and print" from
Orca that is a race the macro loses silently. It also means adding a config include on a printer
whose config merge has already dropped options once. Kept as a possible phase 3 if a hard veto is
wanted.

Printer-safety weighting: the plugin's only write to the printer is a `RESPOND` line (observe mode)
and, when armed, one `PAUSE`. It never restarts a service, edits config, or moves filament.

What would change the placement. P1 keeps a printer-side guard in every case; these change what is
built around it:

| If this changes | Then |
|---|---|
| decay71's plugin API lets a plugin add findings to the preflight dialog (as of v2.00 it exposes only `state`, `aces`, `gcode`) | Add a pre-start warning through it. Keep the watcher for prints that skip preflight |
| decay71 runs preflight on every print start, whoever sent the file | Option (a) covers the path the failure took. The plugin becomes the second layer, or is retired once upstream ships the check |
| decay71 merges the upstream proposal (5.8) | Keep the plugin only if prints still bypass preflight |
| Stock firmware gains a pre-start hook that can read file metadata | Option (d) loses its race, and a true veto becomes possible |

## 5. Design

### 5.1 Components

```
multiace_plugins/profileguard/        port 8091 (ASSUMPTION: free; check before install, open question 4)
  src/profileguard_plugin/
    app.py               FastAPI: /integration-manifest, /status, /evaluate, /override, /rules
    watcher.py           polls Moonraker print_stats; fires once per new print
    sources.py           Moonraker metadata reader + footer fallback parser
    mapping.py           filament index -> physical head
    rules.py             pure: (filament facts, head facts, table) -> findings
    rules_default.json   the table in 5.4
    moonraker_client.py  same shape as autodry's
  tests/  install/S68profileguard-plugin  install/install_plugin.sh
```

`rules.py` and `mapping.py` are pure functions with no I/O, so they are unit-tested from fixtures
and can be lifted into an upstream PR unchanged.

### 5.2 Trigger

Poll `GET /printer/objects/query?print_stats&virtual_sdcard` every 2 s. Fire one evaluation when
`print_stats.state` becomes `printing` with a `(filename, file mtime)` pair not yet evaluated in
this print. `print_stats:start` also fires on resume (`D/klipper/extras/ace.py`:7042, :7176), so the
evaluated key must persist across pause/resume and be cleared only on `complete`, `cancelled`,
`error` or `standby`.

`POST /evaluate {filename}` runs the same evaluation on demand for any stored file, with the
current head state. That is the pre-print check from the plugin's tab.

### 5.3 Inputs and how each is resolved

| Input | Source | If missing |
|---|---|---|
| per-filament temp, cap, type, weight | `GET /server/files/metadata?filename=` → `nozzle_temp`, `filament_max_volumetric_speed`, `filament_type`, `filament_weight` | footer fallback: `; nozzle_temperature =`, `; filament_max_volumetric_speed =`, `; filament_type =`, `; filament used [g] =` from the last 2000 lines (same window decay71 uses, `preflight_core.py`:156) |
| filament count `n` | number of `;`-separated entries in `filament_type` | INDETERMINATE |
| array shape | length `n` → direct. Length `k·n` where `process_flow_support` lists `k` variants → entries are taken as grouped per filament in that variant order (assumption in 3.5, seen only for `k = 2`), and the entry whose variant equals the head's reported nozzle type is used. Variant not listed, or any other length → INDETERMINATE | |
| used filaments | `filament_weight[i] > 0` | treat all as used |
| heads | `GET /printer/objects/list`, every object named `extruder` or `extruder<N>`. The count is whatever the printer has | none found → INDETERMINATE |
| filament → head | `print_task_config.extruder_map_table[i]` from `GET /printer/objects/query?print_task_config`, read **after** the state is `printing`. Only the first `n` entries are used; an entry that is not a discovered head → INDETERMINATE | INDETERMINATE |
| head nozzle | each discovered extruder → `nozzle_diameter`, `nozzle_volume_type`, used as an opaque key into the rule table | field absent, or no table row for the value → NOT_EVALUATED for that head |

Mapping caveats to settle before trusting the head label:

- decay71 says stock resets the table before every print and decay71 rewrites entries for tools
  4+ at each start in multi/head mode (`ace.py`:22426-22436). The plugin therefore re-reads the
  table 5 s after the first read and re-evaluates if it changed.
- For a file processed by decay71's preflight, T numbers are rewritten. Whether the per-filament
  footer arrays still line up with the rewritten tools is **unverified** (no processed sample on
  disk). Until checked, a file carrying `; multiACE processed:` is evaluated per filament but
  reported **without** a head label, and never pauses.

INDETERMINATE never pauses. It is reported as a warning ("profile guard could not evaluate this
file: <reason>"), because a guard that goes quiet when it cannot read its input looks identical to
a pass.

### 5.4 Rule table

For each used filament: look up `(material, nozzle_volume_type, nozzle_diameter)` of the head it
maps to. `allowed_cap` = the cap of the first band whose `min_temp` ≤ the filament's
`nozzle_temp`. `ratio = declared_cap / allowed_cap`.

| Severity | Condition | Effect |
|---|---|---|
| BLOCK | `ratio ≥ 2.0` | red notification; pause if armed |
| WARN | `1.0 < ratio < 2.0` | amber notification |
| INFO | `ratio ≤ 1.0` and `nozzle_temp < floor` | plugin tab + log only |
| PASS | otherwise | log only |
| NOT_EVALUATED | no table row for the combination | plugin tab + log only |

The severity cut-offs (`2.0`, `1.0`) and every row below live in `rules_default.json`, not in code.
Each row carries `basis` and `calibrated` fields that the tab shows next to a finding, so a number
can always be traced to where it came from.

Default table, **calibrated on Davinci-U1's 0.4 high-flow nozzles (fitted 2026-12-08), PLA only,
from the jobs of 2026-12-06 to 12-17:**

| Material | Nozzle | `floor` | Bands `(min_temp → allowed_cap mm³/s)` | Basis |
|---|---|---|---|---|
| PLA | high_flow 0.4 | 205 | 215 → 40; 205 → 15; below → 12 | 220/40 and 215/40: completed jobs in `J` and Snapmaker's HF profiles (2.3). 210/12: completed jobs. 200/30: the incident. **The 215 and 205 band edges are assumptions**: nothing was measured between 200 and 220 °C |
| PLA | standard 0.4 | 195 | 210 → 22; 200 → 15; below → 12 | **Assumption**, taken from Snapmaker standard profiles (Matte 215/22, Basic 220/15). No incident data on a standard nozzle |
| everything else | | | none | NOT_EVALUATED. No evidence, so no invented numbers |

Material match is case-insensitive on the first token of `filament_type` (`PLA`, not `PLA-CF`).

The evidence is from high-flow nozzles only. It does not show that high-flow needs a hotter nozzle
than standard; it shows that 200 °C cannot carry a 30 mm³/s cap on this hardware. The table is
keyed by nozzle type because the safe cap differs by type, and because that is the field the
printer exposes.

The row is selected by what each head reports when the print starts (P3). So a nozzle change needs
no code or config change: a head swapped to standard uses the standard row, and a type or diameter
with no row (a 0.6, or a type added by later firmware) is NOT_EVALUATED until someone adds a row
with a basis. What a nozzle change does not do is validate the numbers: the standard row has never
been tested on hardware, and the high-flow row describes this set of nozzles and these PLAs.

Known limit: `filament_max_volumetric_speed` is a ceiling, not the flow the file actually asks
for. A file with a 30 cap that never exceeds 8 mm³/s will still BLOCK at 200 °C. Computing real
peak flow means parsing every move of a 40 MB file on the printer; decay71 already moved that work
to the browser for the same reason (`D/docs/SEND_TO_MULTIACE.md`:3-7). Out of scope for v1.

### 5.5 Replay of the default table

`python3 -I <R> <J>` over the 32 distinct files, treating every head as high_flow 0.4 and ignoring
the head mapping (the history has neither):

| Verdict | Files |
|---|---|
| BLOCK | 3: the three Ohtani jersey files of 12-17 (f1 at 200/30 in each; the 8-entry file also 210/30 and 210/40) |
| WARN | 1: `Printing the Markiplier Iron Lung Creature…`, 195/18, completed 12-08 |
| INFO | 10 (195–200 °C with a 12 cap, mostly the user's own stringing tests) |
| PASS | 18, including `Snapmaker_PLA_2h3m` (220/12) and `xuehua` (220/15) |

The BLOCK set is exactly the incident family. The replay cannot say whether the 12-08 WARN job ran
on standard or high-flow nozzles.

### 5.6 Behaviour

**Observe mode (default at first install, `PROFILEGUARD_MODE=observe`):**

1. Send through Moonraker `POST /printer/gcode/script`:
   `RESPOND TYPE=command MSG="!! [multiACE] Profile guard: Head 4 (PLA, high-flow 0.4) is sliced at 200 C with a 30 mm3/s cap; at 200 C this nozzle is rated for 12. Raise the nozzle temperature to 220 C or lower the cap, then re-slice."`
   The `!!` + `[multiACE]` shape makes decay71 show it as a red notification (3.4); WARN uses the
   `[warn] [multiACE]` shape. The exact `RESPOND` form that yields a line starting `// !!` on this
   firmware is **unverified** (open question 5). The notification is best effort: its colour
   depends on string matching inside decay71 (5.9, A6), and the plugin cannot see whether it was
   shown. The tab and the log in steps 2 and 3 are the record. Text is built only from numbers and a fixed
   material whitelist, never from the profile name or filename, so no slicer-supplied text reaches
   a gcode string.
2. Record the finding in the plugin tab (decay71 iframe tab via the manifest): file, per-filament
   table (filament index, head, material, temp, cap, allowed cap, severity), and the rule row used.
3. Append one JSON line to `/userdata/profileguard-plugin/profileguard.log` (own
   `RotatingFileHandler`, 1 MB × 3; uvicorn stderr is not captured on this printer). Fields:
   timestamp, filename, mtime, verdict per filament, mapping table, nozzle types, mode, action
   taken. No printer serial, no profile names.

Heads are shown with `PROFILEGUARD_HEAD_BASE` added (default 1, "Head 4", matching the decay71 UI
on this rig), with the internal index in the tab detail. The example text above is for the incident
file; head, material, nozzle and numbers are all filled in from the evaluation.

**Armed mode (`PROFILEGUARD_MODE=pause`), BLOCK only:**

1. Same notification, then `POST /printer/print/pause`.
2. The tab shows two buttons: **Print anyway** and **Cancel print**. Print anyway stores an
   override for `(filename, mtime, rules-file hash)` and calls `POST /printer/print/resume`.
   Cancel calls `POST /printer/print/cancel`. Both are user clicks; the plugin never resumes or
   cancels on its own.
3. An override is remembered for that exact file and rules version, so a reprint does not pause
   again. Re-slicing (new mtime) or editing the table invalidates it.
4. If the pause request fails, the plugin reports that in the tab and the log and does nothing
   else. It does not retry and does not cancel.

WARN and INDETERMINATE never pause, in either mode.

Arming is gated on one live test (test plan T-L2): `PAUSE` on this printer is wrapped by decay71
(`ace.py`:5269-5272) and the start sequence runs long macros (auto-feed, flow calibration). Whether
a pause requested during that sequence parks cleanly and resumes cleanly is **unverified**.

### 5.7 Configuration

Environment, in `/userdata/profileguard-plugin/env`: `PROFILEGUARD_PORT` (8091), `MOONRAKER_URL`
(`http://127.0.0.1:7125`), `PROFILEGUARD_MODE` (`observe`|`pause`|`off`),
`PROFILEGUARD_RULES` (path to a user table; absent → packaged defaults), `PROFILEGUARD_HEAD_BASE`
(1).
`POST /rules` validates and atomically replaces the user table: every band list sorted descending,
caps > 0, floor ≥ 150. An invalid table is rejected and the previous one stays active.

### 5.8 Upstream proposal (draft only)

Ask decay71 to add to `parse_meta` the two footer lines and to `build_report` a `profile_findings`
list, evaluated against `head_ctx["head_nozzle_types"]` and each plan's filament → head assignment,
shown in the preflight dialog as an acknowledgeable warning. Offer `rules.py` and the fixtures.
This covers users who do print through preflight; it does not replace the plugin on this printer.

### 5.9 Version-coupled assumptions

The plugin leans on internals of decay71, PAXX and this firmware's Moonraker that carry no
compatibility promise. Each was read at the version in the "Seen at" column. The general behaviour
when one breaks is P4: the affected filament or file becomes INDETERMINATE or NOT_EVALUATED with a
named reason, a warning is raised, the log records which field was missing, and the print goes on.
`GET /status` reports the last drift reason and the decay71 and Klipper versions it last saw, so
"the guard has been blind since the upgrade" is visible without reading the log. Versions are read
from decay71 `GET /api/version` (v2.00 `main.py`:1192) and Moonraker `GET /printer/info`
(`software_version`). A version that cannot be read is recorded as unknown and counts as changed.

| # | Assumption | Seen at | Detected at run time by | Re-verify on upgrade |
|---|---|---|---|---|
| A1 | Each extruder object reports `nozzle_volume_type` and `nozzle_diameter` | PAXX 12-23 via decay71 v2.00 `extruder_ace.py`:706-707 | Field absent → NOT_EVALUATED, reason `nozzle type not reported` | Open question 6. In normal (non-ACE) mode the stock `extruder.py` serves this object; confirm it reports the same fields |
| A2 | `nozzle_volume_type` values are the table's keys (`standard`, `high_flow` today) | `extruder_ace.py`:32 | Value with no row → NOT_EVALUATED, reason names the value | Add a row if firmware introduces a type |
| A3 | `print_task_config.extruder_map_table[i]` is the physical extruder for filament `i`, final shortly after `printing` | PAXX 12-23 klippy logs; decay71 v2.00 `ace.py`:22426-22436 | Object or key absent, entry out of range, or table still changing at the 5 s re-read → INDETERMINATE | Open question 7, on each PAXX and decay71 upgrade. A wrong map is the one drift that gives a confident wrong head label, so test T-L4 is repeated |
| A4 | Moonraker metadata has `nozzle_temp`, `filament_max_volumetric_speed`, `filament_type`, `filament_weight`, `process_flow_support` | This firmware's Moonraker, jobs of 12-06 to 12-17 | Field absent → footer fallback; fallback also empty → INDETERMINATE. If the upstream names `filament_temps` / `filament_weights` appear instead, log it; do not guess a mapping | `GET /server/files/metadata` for one stored file; compare key names with fixture `jobs.json` |
| A5 | Footer keys `; nozzle_temperature =`, `; filament_max_volumetric_speed =`, and the `k·n` grouping | Snapmaker Orca 2.4.2 | Length not `n` or `k·n` → INDETERMINATE. Slicer name and version are logged with every evaluation | Open question 9, and again on a new slicer version or a different slicer |
| A6 | decay71 colours a console line red for `!!` + `[multiACE]` and amber for `[warn]` + `[multiACE]` | decay71 v2.00 `main.py`:6716-6752 | **Not detectable.** Hence "best effort" in 5.6 | Send one test line with the printer idle (open question 5) after every decay71 upgrade |
| A7 | Plugin discovery: ports 8089-8098, `GET /integration-manifest`, name filter, `/plugin/<name>/` proxy | decay71 v2.00 `main.py`:231, :7405-7488 | Not detectable from inside, but the guard does not depend on it: evaluation, log and notification work with no tab | T-L1 after every decay71 upgrade |
| A8 | `print_stats.state` values and `PAUSE` / `resume` / `cancel` endpoints behave as in stock Moonraker; `PAUSE` is wrapped by decay71 | decay71 v2.00 `ace.py`:5269-5272 | Pause call fails → reported, nothing else done (5.6) | T-L2 before re-arming pause mode after any decay71 or PAXX upgrade. Pause mode drops back to observe when the recorded versions change |
| A9 | `; multiACE processed:` marks a file rewritten by preflight | decay71 v2.00 `post_process_virtual_toolheads.py`:2129-2138 | Marker absent on a processed file cannot be detected | Open question 8; read `detect_processed` in the new tree |
| A10 | Port and init slot are free | Not yet checked on any version | Bind failure at start is fatal and logged | Open question 4 at install |

Fixtures (`jobs.json`, the three tails) and the 5.5 replay counts are recordings of A4 and A5 at
those versions. When a re-verify step finds a changed shape, record new fixtures next to the old
ones; do not edit the old ones to match.

## 6. Open questions

Needs the user:

1. Was the 12-17 Ohtani print sent from Snapmaker Orca directly (stock mapping dialog), or through
   decay71's preflight? Section 3.3 infers the former.
2. Is pause-on-BLOCK wanted at all once T-L2 passes, or is a red notification enough?
3. Are the assumed band edges acceptable as a start (PLA/HF: 215 → 40, 205 → 15), or should a
   bench sweep at 205/210/215 °C set them first? The A/B script pattern already exists
   (`scratchpad/ts/abtest.py`).

Needs one read-only look at the live printer:

4. Is port 8091 free, and is init slot `S68` unused? (`ss -ltn`, `ls /etc/init.d`.)
5. Which `RESPOND` form produces a console line decay71 classifies as red / amber? Check one line
   with the printer idle.
6. Does `GET /printer/objects/query?extruder&extruder1&…` (one term per extruder object in
   `/printer/objects/list`) return `nozzle_volume_type` and `nozzle_diameter` on every head, and
   what are the values today? Expected on 2026-12-21: `high_flow`, 0.4, four heads.
7. At what moment after `print_stats.state == printing` is `extruder_map_table` final, and does it
   differ between an Orca-sent print, a Fluidd-started print and a decay71-processed print?
8. Does a decay71-processed file keep per-filament footer arrays aligned with its rewritten tools?
9. Is the `2n`-entry metadata shape (3.5) really (standard, high_flow) per filament? Compare job
   `0001DD`'s file footer with its `filament_extruder_variant` lines if the file is still stored.
10. Does this Moonraker build honour HTTP `Range` on `/server/files/gcodes/<file>` for the footer
    fallback? If not, the fallback reads the tail from `/home/lava/printer_data/gcodes`
    (`virtual_sdcard` path, `K`:2-3) instead.

Unverified in this spec, stated once: every threshold marked "assumption" in 5.4; the interleaving
in 3.5; the inference in 3.3; pause behaviour during the start sequence.

Questions 4 to 10 are answers about one firmware and decay71 version. Each is asked again when
5.9 says so; an answer recorded here should carry the versions it was obtained on.

## 7. Test plan

### 7.1 Unit (pytest, `multiace_plugins/profileguard/tests/`, fixtures cut from `J` and the tails)

Known-bad and known-good pair, required:

| ID | Input | Expect |
|---|---|---|
| T1 | Job `0001E1` metadata; map `[2,3,0,1]` and four heads, all high_flow 0.4 (the incident's values, as test inputs) | BLOCK, exactly one finding, filament 1, **head index 3** ("Head 4"), allowed cap 12, ratio 2.5 |
| T2 | `xuehua` metadata (220/15 ×2) | PASS, no finding |
| T3 | `Snapmaker_PLA_2h3m` metadata (220/12) | PASS |
| T4 | T1 with filament 1's temp changed 200 → 220 | PASS. Proves T1 fires on the temperature and not on something incidental |
| T5 | T1 with the rule table emptied | NOT_EVALUATED, no BLOCK. Run once and watch T1's assertion fail against it, so the test is known able to fail |

Mapping and shape:

| ID | Input | Expect |
|---|---|---|
| T6 | T1 with identity map `[0,1,2,3]` | BLOCK on head index 1 |
| T7 | T1 with head 3 = standard 0.4 | uses the standard row: allowed 15, ratio 2.0 → BLOCK |
| T8 | T1 with head 3's `nozzle_volume_type` absent | NOT_EVALUATED for filament 1; never treated as standard |
| T9 | T1 with `filament_weight[1] = 0` | filament 1 skipped, PASS |
| T10 | Job `0001DD` (8 entries, 4 filaments), all high_flow | high-flow entries selected; BLOCK on filaments 0, 1, 3 |
| T11 | 6 temps for 4 filaments | INDETERMINATE with reason; no pause |
| T12 | metadata without `nozzle_temp`, footer from `tail_Shoehei_Ohta.txt` | same result as T1 via the fallback parser |
| T13 | `filament_type = PETG` | NOT_EVALUATED |
| T14 | 195/18 on high_flow | WARN (ratio 1.5) |
| T15 | 200/12 on high_flow | INFO |

Not tied to this rig (inputs made up for the purpose; no fixture has them):

| ID | Input | Expect |
|---|---|---|
| T25 | `/printer/objects/list` with 2 extruders, and again with 6; a 6-filament file on the second | every filament resolved to a discovered head; nothing assumes 4 |
| T26 | T1 with head 3 reporting `nozzle_volume_type = "ultra_flow"`, or diameter 0.6 | NOT_EVALUATED naming the value; never falls back to another row |
| T27 | T1 with `print_task_config` absent, then with `extruder_map_table = [2, 9, 0, 1]` | INDETERMINATE with the reason; no pause |
| T28 | metadata keyed `filament_temps` / `filament_weights` only, no footer | INDETERMINATE, reason `metadata schema not recognised`; the drift reason appears in `/status` |
| T29 | 12 temps for 4 filaments with `process_flow_support` of 3 variants, head type the third | third entry of each group used |
| T30 | pause mode, then the recorded decay71 version changes | mode reported as observe until re-armed |

Behaviour (respx-mocked Moonraker):

| ID | Scenario | Expect |
|---|---|---|
| T16 | observe mode, BLOCK | one gcode-script call with the `!! [multiACE]` text; **no** pause call |
| T17 | pause mode, BLOCK | notification, then exactly one pause call |
| T18 | pause mode, WARN or INDETERMINATE | no pause call |
| T19 | state `printing → paused → printing`, same file | evaluated once |
| T20 | override stored, same file and mtime | no pause; new mtime → pause again |
| T21 | pause call returns 500 | logged, tab shows failure, no resume or cancel call |
| T22 | filename `x"; M112 ;.gcode` and a hostile profile name in metadata | neither string appears in any gcode script sent |
| T23 | `POST /rules` with unsorted bands or cap 0 | 422, previous table still active |
| T24 | `GET /integration-manifest` | name matches `^[A-Za-z0-9_.-]+$` (decay71's filter, `main.py`:7415) |

Regression fixture: `replay.py` becomes a test asserting the 5.5 counts (3 / 1 / 10 / 18) against
the stored `jobs.json`, so a table edit that changes the verdict on a real past job is visible.

### 7.2 Live (only with the printer idle; per the U1 safety rules check `print_stats.state` first)

| ID | Step | Pass condition |
|---|---|---|
| T-L1 | Install in observe mode; open the decay71 web UI | profileguard tab appears; `/plugin/profileguard/status` returns 200 |
| T-L2 | Start a tiny one-filament test print sliced at 200 °C / 30 cap, plugin temporarily in pause mode | red notification in decay71; print pauses before the first layer; Print anyway resumes and the part completes; then repeat and Cancel |
| T-L3 | Print `Snapmaker_PLA_2h3m` (220/12) | no notification; log line with PASS |
| T-L4 | Re-run T-L2's file from Orca with a non-identity head mapping | the finding names the physical head the filament actually went to |
| T-L5 | Start any print with the plugin stopped | print unaffected. The guard failing must never stop a print |

Leave the plugin in observe mode after T-L2 unless the user answers open question 2 with "pause".
