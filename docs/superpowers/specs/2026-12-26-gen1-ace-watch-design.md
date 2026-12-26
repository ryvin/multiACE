# Spool-end watch for ACE units without motion data (gen-1 ACE Pro)

**Date:** 2026-12-26
**Status:** draft (spec only; nothing implemented, nothing deployed). The printer was contacted with
read-only HTTP GETs only (Moonraker object/log/file reads, `/multiace/api/state`,
`/multiace/api/integrations`). No gcode, no POST, no SSH.
**Scope:** any Snapmaker U1 on decay71 multiACE whose ACE units report a gate (presence) sensor but
no filament-motion data. Unit count, head count, lane mapping, tube length and index base are read
at run time or are config. Nothing keys on a firmware string.
**Evidence comes from one rig at one moment:** two gen-1 ACE Pro (`kind: v1`), decay71 v2.00,
captured 2026-12-25. Every decision below is written as *rule / dated fact / re-check trigger*.
**[M]** = measured in the captured data, **[I]** = inferred, **[N]** = from a project memory note,
not re-read from a log.

Sources (session scratch; copy what section 5 names into `tests/fixtures/` before building):

| Tag | Path under `/tmp/claude-1000/-mnt-e-Code-multiACE/4a4e394b-ceb0-48d3-9eb6-c620a6c9ee8f/scratchpad/gen1/` |
|---|---|
| `FA` | `multiace_fa.log*` (refusal lines 2026-07-30 → 12-21; raw status frames 07-24 only) |
| `ST` | `multiace_state.log*` (2026-12-13 → 12-21, one row per toolchange / load / reconnect) |
| `K` | `k`, `k.1`…`k.7`, `k.11` (klippylogs, 2026-12-19 00:58 → 12-21 23:41, with a gap 05:11–17:18 on 12-19) |
| `W` | `multiace_wiggle.log*` (airlog rows 2026-12-17 → 12-21), `multiace_web.log` (no timestamps) |
| `H` | `history.json` (Moonraker job history, 400 jobs, 2026-06-29 → 12-21), `live_objs.json`, `live_state.json`, `cfg.json` |
| `D` | `ace200.py` (decay71 v2.00 `ace.py`); `../ext/multiacepro/multiace/web/backend/main.py` (2.01.1-based web backend, read only) |
| scripts | `replay.py`, `st.py`, `gates.py`, `gc.py`, `air.py`, `fx.py` → `fixtures.json` |

Clocks **[M]**: all multiACE logs and klippylogs are UTC on these dates. The same refusal is stamped
`04:52:57.246` in both `FA` and `K`; each log's Moonraker mtime equals its last line.
`FA` prints display numbers (`ACE 2 slot 2` = ace 1 / slot 1); everything below is 0-based internal.

---

## 1. Decisions

| # | Idea | Verdict | Durable rule | Dated fact (2026-12-25, decay71 v2.00, gen-1 V1.3.863) | Re-check when |
|---|---|---|---|---|---|
| 1a | Notify when a printing lane's spool has ended, with the remaining-tail estimate and whether quad replenish will find a backup | **Build** | Tell the operator about a certain future pause while there is still time to act | On 12-21 the gate emptied 19 min 12 s before the runout pause; firmware then logged `NO candidate` and the print sat paused 15 h **[M]** | decay71 raises this itself (a console line naming the backup verdict at gate-empty) |
| 1b | "Head kept extruding well past one tube length after `empty`" as an anchored-tail / starved-head detector | **Dropped as a detector; kept as a log-and-notify counter only** | Do not ship a detector that is blind to the failure it is named for | Both labelled starvation incidents (job 10-10 23:32 → 10-11 09:31 **[N]**; 10-13 03:24 → 07:51 **[N]**) left **zero** `empty` refusals in `FA` **[M]**: an anchored tail still sits in the gate. Fully measured over-runs: 0 | A labelled over-run is recorded by the counter (section 3.6), or a per-head motion sensor is fitted |
| 2 | Flag a label as unconfirmed from slot `empty → ready` transitions | **Do not build a transition tracker; surface the fields that already exist** | Read the structured field before inferring one | decay71's web already deletes a slot label on a debounced gate==0 (`override DROP gate==0`, 167 lines in `W`; `EJECT_DEBOUNCE_S = 0.5` in `D` web **[M]**) and marks what replaces it `source: "derived"` (2 of 6 loaded slots live **[M]**). Raw transitions are noise: 17 known-value gate changes vs 508 through `-1` (reconnect) in 9 days **[M]** | `remember_filament` is turned on (labels then survive a spool change by design) |
| 3 | SpoolmanDB library in the FilamentHub picker | **No** | Add a catalogue only where picks are not already served | 131 of 275 recorded picks are brand `Generic`; Gryddle, CCTREE, Amolen have 0 rows in the 8,653-row file **[M]**; Spoolman serves the same catalogue at `GET /external/filament/search` (Spoolman API docs) and FilamentHub already proxies Spoolman profiles | Brand mix shifts to catalogue brands and typing profiles becomes the complaint |
| 4a | Tag reading via community gen-1 firmware | **Out of scope here; being planned separately** | The user decided on 2026-12-26 to pursue RFID on these units, which supersedes the 12-25 review's "not now" | Plan: `docs/superpowers/plans/2026-12-26-gen1-rfid-plan.md`. Flashing still needs the user's approval at the time | See that plan |
| 4b | Touchscreen pages | **No** | Do not install a third-party display binary outside its tested firmware list | Allowlist names paxx12-24/-25; rig is -23 | PAXX upgrade |
| 4c | Tangle / anchored tail with filament still at the gate | **Not detectable; say so in the tab** | No sensor, no detector | 4,320 raw frames (idle/loading) show `feed_assist_count`, `cont_assist_time` = 0; decay71's own comments say they carry no runtime truth on this firmware (`D`:1091, :6781). Not captured while printing | Open question 3, or a motion sensor |
| 5 | Placement | **One sidecar `multiace_plugins/guard/`, port 8091, hosting this watch now and the profileguard rules as a second module** | One process per kind of action (advisory notify, optional pause), not per rule | profileguard is designed, unbuilt, and pencilled on 8091; both need the same Moonraker client, notifier, observe/pause gate, tab and installer. Only `filamenthub` answers a manifest on 8089–8098 today **[M]** | The two modules need different release cadence or privileges |

Not an overlay: the watch only reads, and overlays are wiped on every decay71 upgrade. Not in
`filamenthub`: that plugin depends on an external service that must not gate a print-time watch.

---

## 2. Evidence

### 2.1 What a refusal is, and is not **[M]**

`start_feed_assist` answered `code=0 msg=empty` is the unit saying its gate reads empty at that
toolchange. It is not distinct from artefacts on its own:

- 1.0 s gate blips (`1→0→1`) still occur on v2.00: 9 in `K` (4 while printing). None coincided with a
  refusal there, but three single refusals on 12-17 (18:14:53, 21:42:03, 22:58:07) sit between `ST`
  rows 14–69 s apart that both read gate = 1.
- On 12-19 the gate read empty for **121.2 s** during a print (04:00:30.989 → 04:02:32.142, back as
  `shifting`), with one refusal. Cause unlabelled.
- On 12-21 the gate went empty at 04:52:27.970 and stayed empty 15 h 38 min: a real spool end.

So the trigger is **the gate field held empty for a confirm window**, never a refusal count. `FA`
alone cannot say how long the gate was empty; `replay.py` uses "two refusals ≥ 180 s apart" as a proxy.

### 2.2 Tail length **[M]**, one sample

12-21, ace 1 / slot 1 → head 1: between gate-empty and the head sensor reading false the head
extruded **2,552 mm net** (klippy `sd_pos` at both instants mapped through the job's gcode, `gc.py`;
`sd_pos` leads motion by the lookahead buffer, so read it as ±60 mm). `configfile.settings.ace.load_length`
is 2100. Ratio 1.22. One sample, one lane.

Reconstructing distance from airlog rows is **not usable**: summed `vel_mean × 12 s` over-reads job
`filament_used` by 1.41× to 3.94× across 10 jobs (`air.py`) **[M]**.

### 2.3 Backtest

`FA` holds 75 refusal episodes (same lane, gaps < 30 min), 2026-07-30 → 12-21. Proxy replay at
confirm = 180 s: **30 sustained, 40 single, 5 short** (confirm = 60 s: 35 / 40 / 0). 64 of 75 start
inside a job in `H`. Only the 8 episodes from 12-17 on have gate truth (`ST`), and only 3 of those
have klippy coverage.

| Episode (UTC) | Lane | Gate truth | 1a "spool ended" at 180 s | 1b over-run | Label |
|---|---|---|---|---|---|
| 12-21 04:52 → 05:10, 11 refusals | a1/s1 → h1 | empty from 04:52:27.970 | fires 04:55:28, **16 min before the pause**; predicted verdict `NO: ace0/s1 color FFD700!=BB2028` equals the firmware line at 05:11:39 | 2,552 mm < 3,938 mm threshold: silent | **True positive** (1a). True negative (1b) |
| 12-21 20:26, 1 refusal | same | still empty, print paused; gate `0→1` 20:30:24 | no repeat; clears at 20:30:24 | n/a | Correct by gate |
| 12-19 04:01, 1 refusal | a1/s3 → h3 | empty 121.2 s | silent (fires and self-clears at confirm = 60 s) | n/a | **Unlabelled** |
| 12-17 07:59 → 08:37, 20 refusals | a1/s2 → h2 | unknown after a 07:40 reconnect, 0 from first known row 07:58:42 until 14:27 | fires ≤ 08:01:42 | estimate 1.5–4.4 m (airlog scaled by job ratio; emptying moment unknown): **indeterminate** | Gate truly empty; user cancelled 08:39; cause unlabelled |
| 12-17 14:02 → 14:04, 3 refusals | same | 0 since the morning | fires at job start + confirm ("printing from a tail") | not measurable | Unlabelled |
| 12-17 18:14, 21:42, 22:58, singles | a1/s3, a1/s2 | 1 in rows either side | silent | n/a | Blip-class, correct |
| 10-11 17:19 → 18:04, 24 refusals | a1/s1 → h1 | not captured | proxy: fires | not measurable | True positive **[N]** (tail freed by hand, runout 59 min later, quad matched and resumed) |
| 27 other sustained, 39 other single/short | various | not captured | proxy: fires on the 27 | not measurable | **Unlabelled** |
| 9 one-second blips in `K` | a1/s1, a1/s3 | 1.0 s | silent | n/a | Correct |

Totals. **1a:** 2 labelled true positives (one measured, one from a note), 0 known false positives,
2 gate-true with unknown outcome, 1 unlabelled 121 s event that 180 s suppresses; expected rate from
the proxy ≈ 30 notices in 21 weeks. **1b:** 0 true positives, 0 false positives, 1 true negative,
1 indeterminate, and blind to both labelled starvation incidents. That is not evidence for a detector.

### 2.4 Labels **[M]**

- Live: slots a1/s1 and a1/s2 are `ready` with `source: "derived"` (Generic / 000000, taken from the
  job's `print_task_config`); the other four loaded slots are `source: "override"`.
- Firmware keeps the *head's* previous identity when a new spool is loaded undeclared: three
  `capture: head 1 inherits identity … (same ace1/s1, new spool undeclared)` lines on 12-21 (`K`).
  That is upstream's stated design, and it is where a stale identity now lives.
- Quad replenish in multi mode tries only the same-numbered slot of each other unit, needs gate = 1,
  a declared identity, equal type, and equal colour when both sides declare one (`D`:18651-18727).

---

## 3. Design

### 3.1 Components

```
multiace_plugins/guard/                 port 8091 (GUARD_PORT), init slot per open question 5
  src/guard_plugin/
    app.py            FastAPI: manifest, status, events, config, ack; starts the poll task
    config.py         env parsing, fail fast on malformed values
    moonraker.py      async GET objects/query; POST gcode/script (RESPOND); POST print/pause
    multiace.py       GET /api/state (labels, source, display_index_base)
    snapshot.py       raw JSON -> typed Snapshot; every missing field becomes None + one log line
    meter.py          per-head extruded mm from print_stats.filament_used + toolhead.extruder
    spoolwatch.py     pure lane state machine (no I/O)
    quad.py           pure backup-verdict function
    notifier.py       dedupe + RESPOND text
    persistence.py    atomic JSON (lane states, tail samples, event ring)
    static/           one tab: lanes table, verdicts, events, mode
  tests/  install/    as in multiace_plugins/autodry
```

`profile` (the 2026-12-21 profileguard spec, rules unchanged) lands later as `profile.py` plus its
routes in the same app. Each module has its own mode switch; one being `off` or failing must not
stop the other.

### 3.2 Inputs (all present on v2.00 **[M]** unless marked)

| Need | Field | If missing |
|---|---|---|
| Units, gate | `ace.aces[i].gate_status[s]` (1 / 0 / −1 unknown), `ace.aces[i].caps.presence_sensor` | unit skipped, log once |
| Lane → head | `ace.head_source["h"].{ace_index,slot,type,color}` | head not watched |
| Mode, quad on | `ace.mode`, `ace.quad_replenish`, `ace.swap_in_progress` | verdict = `unknown` |
| Job | `print_stats.{state,filament_used,filename}` | watch idle |
| Active head | `toolhead.extruder` → `<that object>.extruder_index` | meter invalid |
| Head sensor | `filament_motion_sensor <name>.filament_detected`; sensor → extruder from `configfile.settings[<name>].extruder` | head not watched |
| Tube length | `configfile.settings.ace.load_length_<h>` then `load_length`, unless `SPOOLWATCH_TAIL_MM` set | tail estimate omitted, counter 1b off |
| Labels | web `aces[i].slots[s].{material,color,brand,source}`, `display_index_base` | verdict = `unknown`, numbers shown 0-based with a note |

Per-head attribution of `filament_used` is **[I]**: validated offline only as a total
(`H` 81,101 mm vs gcode net 80,888 mm). Live check T-L2.

### 3.3 Polling

One Moonraker query every `SPOOLWATCH_POLL_S` (2) while `state ∈ {printing, paused}`, every 15 s
otherwise; web state every 30 s and immediately on entering `ENDED`. `meter.py`: Δ`filament_used`
since the last poll is credited to the head active at this poll; a negative Δ resets the job
baseline; a poll gap > 10 s marks every open episode's meter **invalid** (then no over-run verdict,
ever, for that episode).

### 3.4 Lane state machine (pure; one instance per unit/slot that feeds a head)

```
PRESENT --gate 0, job active, head sensor true--> PENDING
PENDING --gate 1--> PRESENT                 PENDING --gate -1--> PENDING (timer frozen)
PENDING --gate 0 for confirm_s of known readings--> ENDED      [notice N1]
ENDED   --head sensor false--> RUNOUT       (store tail sample if meter valid)
ENDED   --gate 1--> PRESENT                 (set refilled flag, see 3.5)
ENDED   --meter >= tail_ref * overdue_factor, printing, sensor true--> OVERDUE  [notice N2]
ENDED/OVERDUE --job complete|cancelled|error--> PRESENT or stays empty-idle, silent
RUNOUT  --gate 1 or head reloaded--> PRESENT
```

- The meter starts at the first *known* gate 0, not at confirmation.
- A job that starts on a lane already empty with the head sensor true enters `PENDING` at job start.
- `tail_ref` = max stored tail sample for the lane once it has ≥ 3, else `load_length × SPOOLWATCH_TAIL_FACTOR` (1.25).
- No transition is taken while `swap_in_progress` is true or the unit reads disconnected.

### 3.5 Backup verdict and label flags

`quad.py` mirrors `D`:18651-18727 as a pure function and returns the firmware's own wording:
`MATCH aceA/sS`, or `NO: aceA/sS gate-empty | no-identity | type x!=y | color X!=Y`, or `unknown`
(quad off, head mode not modelled, labels unreadable). It is computed for every loaded head and shown
in the tab at all times; it is *sent* only inside N1. Stock head-twin replenish, which runs before
quad, is not modelled and the text says "quad:".

Label flags, tab only, never written anywhere:

- `unconfirmed`: slot holds filament and its `source` is not `override` (or a tag source). A
  candidate slot in that state is reported as `no-identity (unconfirmed label)`; whether firmware
  would accept a `derived` label is **not verified**.
- `refilled`: set on `ENDED → PRESENT`. Clears when the slot's label is set again, or by the Ack
  button. With decay71's default (label dropped at gate-empty) it clears itself on the next pick;
  with `remember_filament` on it stays until acknowledged, which is the stale-label case.
- The plugin never calls `/api/slot-override`. Quad keeps matching on whatever firmware holds.

Cannot be flagged: a spool changed while the printer or web backend was not running (gate reads 1
before and after).

### 3.6 Notices

Sent with `RESPOND` through Moonraker `gcode/script` (the plugin's only printer write in observe
mode; same mechanism and open wording question as profileguard 5.6). Once per lane episode and kind.

- **N1** `[multiACE] Spool ended on ACE 2 / Slot 2 (Head 2). About 2.1-2.6 m left in the tube. quad: NO - ACE 1 / Slot 2 colour FFD700 != BB2028. The print will pause at runout.`
  With `MATCH`: `…quad: backup ACE 1 / Slot 2 will take over.` Numbers use `display_index_base`.
- **N2** `[multiACE] Head 2 has extruded 3.9 m since its spool ended and still reads filament. Check for a stuck or anchored strand.` Tab offers "was this real? yes / no"; the answer is stored with the event.

### 3.7 When pausing is allowed

N1 never pauses: the stock runout does. N2 may call `POST /printer/print/pause` only when **all**
hold, checked from persisted data at start-up and logged:

1. `SPOOLWATCH_MODE=pause` set by the user;
2. ≥ 10 stored tail samples and ≥ 3 on the lane in question;
3. ≥ 2 N2 events answered "real", 0 answered "not real", at the current factors;
4. the unit's `caps.no_freewheel` is false (units that cannot freewheel already pause in firmware);
5. the decay71 version recorded when 1–3 were met is unchanged.

Otherwise `pause` runs as `observe` and says so in the tab. As of 2026-12-25 the counts are 1, 0, 0.

### 3.8 Config and endpoints

Env in `/userdata/guard-plugin/env`: `GUARD_PORT` (8091, must be inside the plugin range),
`MOONRAKER_URL`, `MULTIACE_URL`, `SPOOLWATCH_MODE` (`observe` default | `pause` | `off`),
`SPOOLWATCH_CONFIRM_S` (180), `SPOOLWATCH_POLL_S` (2), `SPOOLWATCH_TAIL_MM` (unset = read config),
`SPOOLWATCH_TAIL_FACTOR` (1.25), `SPOOLWATCH_OVERDUE_FACTOR` (1.5), `GUARD_STATE_PATH`.

`GET /integration-manifest`, `GET /health`, `GET /status` (lanes, heads, verdicts, flags, meter
validity, mode actually in force and why), `GET /events?limit=`, `POST /ack {ace,slot}`,
`POST /events/{id}/label {real: bool}`, `POST /config` (mode and the four numbers; validated).

### 3.9 Version-coupled assumptions

| # | Assumption | Seen on | How the plugin notices a change |
|---|---|---|---|
| A1 | Gate values are 1 / 0 / −1 and live per unit, including the non-active one | v2.00 `K` `[gate] … active=False` | any other value → unit treated as unknown, logged |
| A2 | Label deleted at gate-empty unless `remember_filament` | v2.00 `W`; constant read in a 2.01.1-based tree | `ace.remember_filament` shown in the tab |
| A3 | Quad candidate rule as in `D`:18651 | v2.00 | unit test G replays firmware lines; a mismatch against a new `[quad]` line is a test update, not a silent drift |
| A4 | `print_stats.filament_used` is net E for the whole job | v2.00, one job | T-L2 |
| A5 | `RESPOND` reaches the decay71 console | not verified here | profileguard open question 5 |

---

## 4. What this cannot do

- Detect a tangle, snag or anchored tail while filament is still in the gate. Both labelled
  incidents were of this kind.
- Detect anything on a head that is not printing, or bound the over-run when the meter is invalid.
- Know that a spool was changed while it was not running.
- Make quad replenish match. It only says in advance that it will not.

## 5. Test plan

Unit (pytest). Fixtures: copy `fixtures.json` (built by `fx.py`) into `tests/fixtures/`; it is self-contained.

| ID | Fixture | Expect | Kind |
|---|---|---|---|
| T1 | A (12-21 real end, 33 meter points) | `ENDED` 180 s after 04:52:27.970; one N1 with `NO: ace0/s1 color FFD700!=BB2028`; no N2; `RUNOUT` at 05:11:39.9; tail sample 2,500–2,620 mm | known-good |
| T2 | B (121.2 s empty) | confirm 180: no notice. confirm 60: N1 then clear. **Both must be asserted**, so the debounce is proven able to fail | known-bad for a short window |
| T3 | C (five of the nine 1.0 s blips) | no state change at any poll phase (sweep poll offset 0–2 s) | known-bad input |
| T4 | D (−1 after reconnect, then 0) | timer never advances on −1; N1 no earlier than first known 0 + confirm; meter starts at first known 0 | known-bad input |
| T5 | E (synthetic: A with sensor held true to 4,200 mm) | one N2 at `tail_ref × 1.5`; zero pause calls in observe | synthetic, labelled so |
| T6 | E in `pause` mode with gate 3.7 unmet | zero pause calls; `/status` reports observe and the unmet items | guard must refuse |
| T7 | E with all of 3.7 met | exactly one pause call | |
| T8 | F (refill while paused) | no second N1; `refilled` set; clears on label change or `/ack` | |
| T9 | G (three recorded quad outcomes) | verdict strings equal the firmware's | |
| T10 | A with a 12 s poll gap mid-episode | meter invalid; no N2 however far the head extrudes | |
| T11 | Snapshot with each input of 3.2 removed in turn | documented fallback, one log line, no exception, no notice | |
| T12 | `swap_in_progress` true across a gate 0 | no transition | |
| T13 | Slot `source: derived` as quad candidate | `no-identity (unconfirmed label)` | |
| T14 | `display_index_base` 1 vs absent | N1 text numbering | |

Live (printer idle or a print the user is running anyway; observe mode; never touch a head-loaded slot's label):

| ID | Step | Pass |
|---|---|---|
| T-L1 | Install, open the tab | lanes, sensors, labels and verdicts match the decay71 dashboard; manifest listed by `/multiace/api/integrations` |
| T-L2 | Let one multi-head print finish | Σ per-head mm = `filament_used` within 2 %; per-head within 5 % of the slicer's `filament_used_mm` mapped through `extruder_map_table` |
| T-L3 | Next natural spool end | N1 arrives before the pause; verdict equals the `[quad]` line in klippy.log; tail sample stored |

## 6. Open questions and user decisions

1. **One `guard` plugin with profileguard, or two sidecars?** Recommended: one.
2. **Confirm window:** 180 s suppresses the unlabelled 121 s event of 12-19; 60 s reports it. Which
   is wanted? What physically happened at 04:00 UTC on 12-19 (ace 1 / slot 3) would label it.
3. **Do the assist counters move during a print on this firmware?** Not captured. Settling it needs
   `fa_debug` on for one print (a config change and a Klipper restart). Worth one run?
4. Is a `derived` label a declared identity for quad? Read the function behind
   `_slot_declared_identity` (not found by name in `D`) or watch one `[quad]` line against a derived slot.
5. Port 8091 and init slot free? Only manifest responders were checked.
6. Should N1 also be raised at print start for a used head whose verdict is `NO`? Left out: most
   prints run without a backup, so it would fire on nearly every job.
7. Does decay71's 0.5 s label drop fire on 1.0 s blips? 167 drops is more than the spool changes
   the note history suggests; `W` has no timestamps to check. If yes, that is an upstream issue.

## 7. Re-check triggers

| Trigger | Re-check |
|---|---|
| decay71 upgrade | A1–A3; rerun T9 against a fresh `[quad]` line; pause gate item 5 resets |
| 3 tail samples on a lane | replace the 1.25 prior with the learned value; review the 1.5 factor |
| First N2 answered "real" or "not real" | section 2.3 totals; decision 1b |
| `remember_filament` turned on | decision 2 (labels then outlive spools) |
| A unit with `caps.no_freewheel` or a motion-reporting unit joins | N2 is redundant there; the review's `TangleWatch` bookmark applies |
| A per-head motion sensor is fitted | decision 4c; this watch becomes the fallback |
| Spools get tags | decisions 2 and 4a |

## 8. Not verified

- Per-head metering on a live print (T-L2). The printer was idle (`complete`) during capture.
- Any over-run. The counter in 3.6 has never had a positive to fire on.
- 67 of 75 episodes have no gate truth; their classification is the refusal-spacing proxy.
- The 10-11 and 11-04 quad outcomes and both starvation labels come from memory notes.
- `EJECT_DEBOUNCE_S` was read in a 2.01.1-based tree, not in the installed v2.00 web backend.
- FilamentHub's current profile count and Spoolman version were not queried.
