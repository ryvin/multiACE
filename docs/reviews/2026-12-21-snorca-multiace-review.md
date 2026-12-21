# Snorca-MultiAce review against multiACE (2026-12-21)

**Repo reviewed:** github.com/Mnemonic3D/Snorca-MultiAce at `6151d262e8` (`main`, 2026-12-17). It is an
AGPL-3.0 fork of OrcaSlicer/Snapmaker Orca. The review was read-only; nothing was installed on Davinci-U1.

**Naming.** "Snorca" is the common nickname for **stock Snapmaker Orca**, the slicer this rig uses. These docs always write **Snorca-MultiAce** for the Mnemonic3D fork and **Snapmaker Orca** for the stock slicer, and never use bare "Snorca".

**Snapshot this review was taken against.** Every "as of" below means this set:

| Thing | State on 2026-12-21 |
|---|---|
| Snorca-MultiAce | `main` at `6151d262e8`; release v17 = tag `v2.4.1-snorca.17` (`420c9cf244`); v18 slicer and Companion downloads withdrawn |
| Rig firmware | PAXX `2.0.0-paxx12-23` |
| decay71 multiACE | v2.00 on the rig; v2.01 and v2.01.1 already tagged upstream |
| Nozzles | 0.4 high-flow on all four heads since 12-08 |
| Slicer in use | Snapmaker Orca |

File:line citations are pinned to Snorca-MultiAce `6151d262e8` and decay71 v2.00. They will drift; re-find by symbol.

**How to read the verdicts.** Each one is a durable rule, then the fact that currently triggers it. The
rule outlives upgrades. The fact does not: check it again when a row in [Re-check triggers](#re-check-triggers) fires.

**Related documents:**
- [Companion deep dive](2026-12-21-snorca-companion-deep-dive.md): feature-by-feature, whether to build each one.
- [profileguard plugin design](../superpowers/specs/2026-12-21-profileguard-plugin-design.md): our own
  temperature and volumetric guardrail.
- [Draft upstream issue](../superpowers/specs/2026-12-21-snorca-hf-guardrail-upstream-issue.md): not filed yet.

## Verdicts

### 1. The slicer: fine to trial

- **Rule:** a slicer that only makes HTTP calls to the printer's existing endpoints, and installs
  nothing on it, cannot leave the printer in a different state than any other HTTP client could.
  That is a property of a specific build, so it is re-checked per release, not assumed.
- **As of `6151d262e8`:** the rule is met. The printer client (`src/slic3r/Utils/MultiACE.cpp`) calls
  only decay71's `/multiace/api/state` and `/multiace/api/preflight*`, plus Moonraker
  `printer/objects/list`, `printer/objects/query` and `print/cancel`. The v17 tag calls the same set
  minus `preflight/gzip-v1`. This was a search of that one file for URL paths, not an audit of the
  whole tree, and the published v17 binary was not compared with its tag.
- **Behaviour that limits its use here, at that commit:**
  - Multi mode is read as "slot N feeds head N" (`src/slic3r/Utils/SnorcaFilamentSync.hpp:237-252`).
  - `source == "override"` slot labels count as identified (:299), so FilamentHub-written labels show up.
  - Only private IPv4 hosts are accepted (:176), so the Cloudflare hostname is refused.
  - Its own slot-override feature accepts only `ACE:0:3` with PETG (:196-198), so it does nothing for
    this rig's slots. This is a limitation of the current code, and item 2 of the draft upstream issue
    asks for it to be lifted.

### 2. The Companion (`ace-label-installer/`): two different answers

The Companion is four optional features behind one root-SSH installer. They do not share one verdict.

**2a. `screen` feature: do not install. Backed by a principle.**

- **Rule:** no binary without source is loaded into a process on the printer. Nobody can review what
  it does, and nobody can rebuild it when the host program changes.
- **As of `6151d262e8`:** `libace-label.so` is added to `LD_PRELOAD` for the stock touchscreen GUI
  (`src/payload/40-ace-label.sh:21`) and the repo has no source for it.
- **This does not depend on the firmware build.** The library is pinned to the PAXX build 24 GUI hash,
  so on the rig's build 23 it would refuse to load. Installing build 24 removes that obstacle and
  leaves the rule untouched.
- **Flips only if** the source is published and the shipped binary can be rebuilt from it. Then it
  becomes an ordinary cost/benefit call on a cosmetic label.

**2b. `compat`, `speed`, `gzip` features: not now. Backed by a preference and by snapshot facts.**

These are readable Python patches to decay71 and PAXX files, so rule 2a does not apply to them.

- **Rule (a preference, not a prohibition):** get behaviour changes in decay71's or PAXX's own files
  from upstream, or do them over HTTP in a sidecar plugin, before carrying a patch. A patch to a
  vendor file has to be re-applied or re-ported on every upgrade, and a patcher that is pinned to
  exact file hashes blocks the upgrade until its author catches up.
- **As of 2026-12-21:**
  - The installer accepts only decay71 1.97 or 2.00 and the PAXX build 24 `print_task_config.py`,
    by hash (`src/payload/pressure-advance.py:21,115`, `src/payload/unified.py:14`). On the rig it
    would refuse today because of build 23. After a move to build 24 it would run, until decay71 is
    upgraded past 2.00, when it would refuse again.
  - None of the three features addresses a problem the rig is known to have. The deep dive gives
    the evidence and the flip condition for each.
  - The Companion and v18 downloads are marked withdrawn (`docs/snorca-guide.md:9`,
    `ace-label-installer/README.md:3`), reason not stated. v17 is the current release.
- **Flips if** a feature becomes needed (see the deep dive's per-feature conditions) and upstream
  declines it. Then the choice is between a local patch and going without, and it should be made
  per feature.

### 3. Snorca-MultiAce has no temperature or volumetric check

- **Rule:** a profile guard belongs where every print passes, which is the printer. A check in one
  slicer covers only prints sent from that slicer. So the decision to build `profileguard` does not
  depend on what Snorca-MultiAce checks.
- **As of `6151d262e8`:** the only related check is a PLA/PETG mix warning (`b3b60520bd`). The Head 4
  profile (200 °C with a 30 mm³/s cap) would have passed.
- **If Snorca-MultiAce adds such a check,** it becomes a useful second layer for prints sent from Snorca-MultiAce, and
  section 1 of the draft upstream issue is dropped. The plugin stays.

### 4. Licence

- **Rule:** AGPL-3.0 code cannot be copied into this GPL-3.0 repo. Anything taken from Snorca-MultiAce is
  re-implemented from its observed behaviour, not from its source or patch text.
- **As of `6151d262e8`:** Snorca-MultiAce is AGPL-3.0. Re-check only if either project relicenses.

## Decisions taken

All three were taken on 2026-12-21 against the snapshot above.

- The Companion is not installed. For `screen` that stands until source is published (2a). For the
  other three features it stands until one of the flip conditions in the deep dive is met (2b).
- We build our own guardrail as a sidecar plugin (`profileguard`, design linked above). This follows
  from rule 3 and does not expire.
- The upstream feature request to Snorca-MultiAce is drafted. It will be filed after the user approves the
  wording, and re-checked against Snorca-MultiAce `main` first.

## Re-check triggers

| Trigger | What to re-verify | How |
|---|---|---|
| Snorca-MultiAce ships a release after v17, or un-withdraws v18 | Printer client still HTTP-only (verdict 1); temperature/volumetric check added? (3); slot override still one slot? | `git fetch --tags`; search `src/slic3r/Utils/MultiACE.cpp` for URL paths and for `volumetric`; read `SnorcaFilamentSync.hpp` `normalize()` |
| Snorca-MultiAce publishes source for `libace-label.so` | Whether 2a can be reopened | Search the repo for the library's log strings; rebuild and compare sha256 with the shipped file |
| PAXX build 24 or later is installed | 2b only: the installer's PAXX pin may now match. 2a is unchanged | On the printer: `sha256sum /home/lava/klipper/klippy/extras/print_task_config.py /usr/bin/gui`; compare with `TASK_CONFIG_SHA` and `SCREEN_GUI` in the payload |
| decay71 is upgraded past v2.00 | 2b: the installer will refuse unless Snorca-MultiAce added the new version. Also whether upstream now covers a Companion feature | `KNOWN` and `RELEASES` in the payload; the deep dive's per-feature checks |
| Snapmaker Orca is replaced by Snorca-MultiAce as the slicer | 2b: per-tool PA and gzip upload become relevant | Deep dive sections 1 and 4 |
| Either project changes licence | Verdict 4 | `LICENSE.txt` in both repos |
