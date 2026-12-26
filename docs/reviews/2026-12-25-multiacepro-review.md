# MultiAcePro review against our multiACE rig (2026-12-25)

**Repo reviewed:** github.com/ArueDesign/MultiAcePro at `e3069ba` (`main`, tag `v2.12.0`, 2026-12-25), GPL-3.0.
Read-only review. Nothing was installed, no script from the clone was run, and the printer was not contacted.

**How to read this.** Each verdict is a durable rule, then the dated fact that triggers it today, then what
reopens it. Evidence is marked **[source]** (read in the code), **[inference]** (reasoned from code, not
exercised) or **[claim]** (the project's own statement, not checked).

## Snapshot

| Thing | State on 2026-12-25 |
|---|---|
| MultiAcePro | `e3069ba` = `main` head = `v2.12.0`. Repo created 2026-12-24, 20 commits, one author, 4 stars, 0 issues (3 open dependabot PRs). Not a GitHub fork; `multiace/` is a modified decay71 tree |
| Its base | decay71 2.01.1 (merge commit `9dd5956`); first commit is unmodified decay71 2.00 |
| Its hardware testing | one U1 on `2.0.0-paxx12-24` with **one ACE 2 Pro** [claim, README:29]. Everything else simulated |
| decay71 upstream | `v2.00` is "Latest"; `v2.01` and `v2.01.1` are pre-releases; 268 stars |
| Rig | U1, PAXX `2.0.0-paxx12-23`, decay71 v2.00 + overlay, two **gen-1 ACE Pro** (`kind: v1`, V1.3.863, `flash_engine: iap_v1`, `has_decoder: false`, `gen1_tunnel: false`), multi mode, 0.4 HF nozzles, mostly untagged third-party spools |

Method: `git archive v2.01.1` exported next to the clone and `diff -r`. Citations are `path:line` in the
MultiAcePro clone unless prefixed `decay71 v2.01.1:`. They will drift; re-find by symbol.

## Recommendation

**Path (e) now, plus one piece of (c). Do not switch (a), do not upgrade to 2.01.1 yet (d), port nothing (b).**

- **Rule:** change printer firmware only when the change reaches a code path this hardware executes, and
  when the project has run it on this hardware class.
- **As of `e3069ba`:** every headline MultiAcePro feature is gated on ACE 2 capabilities or on a tag UID.
  A gen-1 unit on stock V1.3.863 with untagged spools reaches none of them. Gen-1 and multi-unit use are
  untested by the author [claim]. decay71 2.01/2.01.1 contain only U1-firmware-2.2.0 sync and ace2k fixes.
- **Reopens when:** an ACE 2 Pro is bought; MultiAcePro reports a gen-1 or two-unit hardware test; PAXX
  moves to a 2.2.0 base; decay71 marks a release above 2.00 as Latest.

Ordered steps:

1. **Leave the printer as it is.** No install, no upgrade.
2. **Upstream the `ace.cfg` orphan fix to decay71** (user decision: file the issue/PR). Neither project
   fixes it, and it bites on every upgrade. Draft: add `ace_device_count`, `baud`, `v2_order` to
   `KEEP_USER_KEYS['ace']` in `tools/merge_ace_cfg.py` (the mechanism already exists for
   `swap_purge_*`), or list them commented in the shipped `ace.cfg`.
3. **Keep the existing upgrade checklist** ("grep the install log for `orphan`"). It stays necessary.
4. **Optional, low priority:** if a better offline filament list is wanted in the FilamentHub picker, take
   SpoolmanDB (MIT) directly from its upstream, not via MultiAcePro.
5. **Bookmark two things for later:** `ace_tangle.py` (if an ACE 2 Pro or a per-head motion sensor
   arrives) and `screen/` (reference for our own HelixScreen work).

## What changed, feature by feature

### decay71 2.00 → 2.01.1 (`git diff --stat v2.00 v2.01.1`: 11 files, +287/−25)

| Change | Where | Tested how | Gen-1 on PAXX 2.0.0? |
|---|---|---|---|
| U1 stock 2.2.0 sync: `MOVE_TO_MANUAL_CLEAN_NOZZLE_POSITION_<extruder>`, flow-K reset after nozzle change, no switch line on park | decay71 v2.01.1: `kinematics/extruder_ace.py:1190`, `:1881` | Pre-release; no test in tree for it | Inert. `_reset_flow_k` no-ops when `flow_calibrator.reset_calibrate_k` is absent [source] |
| ace2k: feed-assist start sent once, late answer looked up | `ace_protocol_ace2k.py` (+66) | `tests/units/test_ace2k_start_answer.py` (113 lines) | Not reached (ace2k driver only) |
| ACE2-Open restore hint in firmware card | `app.js`, `index.html`, i18n | none | UI text for ACE 2 only |

`ace.py` differs only in version constants. Quad replenish, Air-Print (`AIRLOG_CHEW_DELTA = 25000.`,
decay71 v2.01.1: `ace_resistance.py:35`), the merger and plugin discovery are byte-identical to v2.00.

### Added by MultiAcePro on top of 2.01.1

| Feature | Origin (file:line) | Tested (per source) | Works on our gen-1 units as they are? | Pain point | Action |
|---|---|---|---|---|---|
| Stuck-spool / no-draw pause | `klipper/extras/ace_tangle.py` (338 lines); hook `ace.py:12186` | `tests/tangle/test_watch.py` against simulated firmware; "not yet tested with a real stuck spool" [claim, CHANGELOG 2.11.0] | **No.** `_tangle_status` returns at `ace_tangle.py:224` unless `has_assist_timer`; that cap is `False` for v1 (`ace_protocol_v1.py:55`), `True` only for v2 (`ace_protocol_v2.py:218`). It reads `cont_assist_time` / `feed_assist_count` from ACE 2 status [source] | Tangle / anchored tail: not addressed | Bookmark. `TangleWatch` is Klipper-free and would port to any feeder that reports "filament arrived" |
| Label follows the card after a quick swap | `web/backend/main.py:7604-7647` (`_label_outlived_card`), new file `slot_label_cards.json` | "Simulated" [claim] | **No effect.** Needs an 8- or 14-hex card UID; "no card" is explicitly not judged (`main.py:7608-7621`). Untagged spools never produce one [source] | Stale labels: not addressed | None |
| Loaded lane is never turned to search for a tag | `ace.py:6092` (`_insert_on_loaded_lane`) | "Simulated" [claim] | Not reached: sits in the ACE 2 insert-read path; `_ask_slot_status` needs `has_slot_status_truth`, `False` on v1 [inference, callers not fully traced] | — | None |
| Tag formats as JSON (TigerTag, Elegoo, OpenTag3D, SpoolEase, QIDI, …), user formats, raw capture | `klipper/extras/ace_tag_formats.py` (1254 lines), `tag_formats/`, `web/backend/tag_formats_store.py` | `tests/reader/*` with published dumps; Bambu on one real ACE 2 Pro [claim] | **Only after flashing gen-1 community firmware.** Hooked into the tunnel reader (`ace_gen1_tunnel.py` diff, `tag_formats.decode`). On stock V1.3.863 a gen-1 reads Anycubic tags only | Labels, indirectly | None |
| Bambu Lab read on insert | `ace_rc522.py` (+803), `ace.py:10771` | Three real spools, one ACE 2 Pro [claim] | **No.** Needs ACE 2 Pro + ACE2-Open. README:43 says the first ACE Pro does not read Bambu tags | — | None |
| "New tag" notice + spool setup with 8,653-row library | `web/frontend/tags.js:320`, `web/backend/filament_library.py`, `filament_library.txt.gz` | "Automated tests, simulated page" [claim] | Notice: no (needs `slot.uid`). Library search inside the spool form: yes, it is plain web UI [inference from `tags.js`, not run] | Labels: marginal. Substring counts in the 2026-12-24 data: eSun 242, Sunlu 307, Jayo 38, Gryddle 0, CCTREE 0 | Optional: SpoolmanDB into FilamentHub, from upstream |
| One-step ACE firmware update | `web/backend/acefw_auto.py`, `tools/ace_firmware.py` | `tests/acefw/*` simulated; one real unit "with an earlier script" [claim] | Refuses gen-1 by design: `unit_unsupported` returns on `flash_engine == "iap_v1"` and on anything not `ota_v2` (`acefw_auto.py:287-305`); test at `tests/acefw/test_batch.py:361-369` | — | None |
| One-line installer with backup/rollback | `install.sh` (1359 lines) | `tests/install/cases.py` in containers | Runs on any U1; see Risk | Does **not** fix orphans | None |
| `ace.cfg` kept when the merge **fails** | `install_multiace.sh:348-366` | install cases | Works, but is a different bug from ours. `tools/merge_ace_cfg.py` is byte-identical to decay71 (`cmp`) | **Orphans: not fixed, and made quieter** (see below) | Upstream fix to decay71 |
| `%` in saved text no longer stops Klipper | `ace_settings.py:55-76`, `ace.py:8080` | reader/store tests | Yes, generic | Not one of ours | Worth an upstream issue to decay71 if we ever hit it |
| CSRF guard on non-GET `/api/` | `main.py:6254-6283` | backend tests | Yes | — | Compatibility note below |
| Touchscreen Home/Filament pages (modified HelixScreen + `stockshim.so`) | `screen/`, `multiace/screen/screen.sh` | "earlier build" on one printer at paxx12-24; this build simulated [claim, README:55] | **Installer leaves the screen alone on our firmware** [inference]: `screen.sh:37-38` allowlists two stock-GUI sha256 values, labelled paxx12-24 and paxx12-25. We run paxx12-23; whether its GUI binary hashes the same is unknown | — | Read as reference only |
| New page design, `/multiacepro/` address | `web/frontend/{arue-ui.js,stage.js,arue.css}`, `web/deploy/multiace-web.nginx.conf:9-39` | "Simulated" [claim] | Yes | — | None |

### The gen-1 "tag tunnel" (decay71's, not MultiAcePro's)

It is already in our v2.00 install; `gen1_tunnel: false` only means the units run stock firmware.
`docs/GEN1_TAG_TUNNEL.md`, `docs/GEN1_FLASH.md` and `web/backend/ace1_flash.py` are byte-identical in v2.00,
v2.01.1 and MultiAcePro.

- **Needs:** community firmware `CV1.3.871` (`ACE_V1.3.863_tunnel_ops.bin` from Godless50/ACE-PRO-v1.-NFC-UID),
  supplied by the user and flashed from the web firmware card. The host gate is firmware prefix `CV1.3.87`
  **and** a probe reply (`ace_gen1_tunnel.py:69`).
- **Gives:** card UID always, OpenSpool data from NTAG. It does NTAG `READ(0x30)` only, so no Bambu
  (MIFARE). Reads are **on demand only** (`ACE_TAG_READ` / the Read button); each transceive blocks the ACE
  firmware about 7 s and a full read holds about ten [claim, GEN1_TAG_TUNNEL.md].
- **Brick risk and recovery [claim]:** images are md5-gated (`ace1_flash.py:82-110`); the bootloader is not
  overwritten, so a failed boot falls back to update mode; rollback is flashing the stock entry. Both
  entries carry a single bench note (`856 → CV1.3.871` on 2026-09-29, back to stock on 2026-10-03).
  GEN1_FLASH.md still says "tested: empty" — the doc and the code disagree.
- **Trap that hits our routine [claim, GEN1_FLASH.md]:** `/etc/init.d/S60klipper start|restart` runs the
  printer's own update check and re-flashes stock ACE firmware over a modified image. That is our normal
  Klipper reload command, and MultiAcePro's `restart_klipper` uses it too (`install.sh:827-829`).
- **Verdict:** not now. Rule: flash peripheral firmware only for a benefit the current workflow uses.
  Fact: our spools carry no tags, and reads are manual and slow, so labels would not correct themselves.
  Reopens if we decide to put NTAG stickers on spools.

## Does it address our pain points?

| Pain point | decay71 2.01.1 | MultiAcePro 2.12.0 |
|---|---|---|
| Runout backup only from the same slot number | Unchanged. Stated as wiring, not a bug: "multi = the same slot index on the OTHER units (parallel wiring)" (decay71 v2.01.1: `ace.py:15926-15933`) | Unchanged |
| Stale / wrong slot labels | Unchanged | UID-keyed fix only; no effect without tags |
| Stuck spool, anchored tail, tangle at the ACE | Unchanged | ACE 2 only |
| Air-Print uncalibrated for HF nozzles | Unchanged constant | Unchanged (`ace_resistance.py` not in the diff) |
| Installer drops `ace_device_count` / `baud` / `v2_order` | **Still dropped.** Keys are read (decay71 v2.01.1: `ace.py:788`, `:812`, `:1437`) but are absent from the shipped `ace.cfg` and from `KEEP_USER_KEYS` (`merge_ace_cfg.py:41-47`), so they land in `orphans` (`:197-201`) | Same merger. Worse in practice: `install.sh:779` captures the installer output and `:813` prints only lines matching `WARN`, so the `orphan (not in new default)` lines never reach the console [source] |
| Overlay re-application after upgrades | Unchanged | Unchanged; the installer still replaces `app.js` and the nginx file |
| Phone fetch drops in the web queue | Unchanged | Not addressed (our patch anchors are still present, so the upstream code is the same) |
| Dashboard cross-ACE swap length | Unchanged | Not addressed |

## Overlay, plugin and state compatibility

Checked by running our own `--check` against each tree's file:

| Patch | v2.00 | v2.01.1 | MultiAcePro |
|---|---|---|---|
| `web_queue_batch_patch.py` | unpatched | unpatched | unpatched |
| `swap_park_patch.py` | unpatched | unpatched | unpatched |
| `airlog_chew_patch.py` | unknown | unknown | unknown |

`unpatched` means the anchors match and the patch would apply. For MultiAcePro that says nothing about
whether its new dashboard (`arue-ui.js`, `stage.js`) still drives those code paths; not verified.

- **`/multiace/` path.** `location = /multiace` and `= /multiace/` now 302 to `/multiacepro/`
  (`multiace-web.nginx.conf:30-39`); the prefix block stays, so `/multiace/api/...` keeps working
  [source]. `decay71_check.sh` (uses `/multiace/api/update/check`) would still work. Its report would be
  wrong in spirit: the updater default becomes `ArueDesign/MultiAcePro` (`ace.py:124`, `:1559`;
  `tools/multiace_update.sh:28`).
- **Our nginx lines** (`absolute_redirect off; port_in_redirect off;`) are overwritten as today, and the new
  `/multiacepro` (no slash) would need the same treatment behind the tunnel [inference].
- **API.** Route diff against v2.01.1 shows additions only (`/api/acefw/auto*`, `/api/filament-library`,
  `/api/tag-formats*`, `/api/tags/capture`, `/api/spoolman/{tag,create}`). `/api/state`, `/api/slot-override`,
  `/api/macro`, `/api/macro-batch` remain.
- **Plugin discovery.** `PLUGIN_PORT_RANGE` default `8089-8098` and `_discover_plugins` are unchanged
  (`main.py:235`, `:8443`). The new CSRF guard compares the `Origin` hostname with `Host` /
  `X-Forwarded-Host`; server-side plugin calls send no `Origin` and pass. Browser calls from a plugin iframe
  through the public tunnel hostname were not tested.
- **State files.** New: `extended/multiace/slot_label_cards.json`, `extended/multiace/tag_formats/`,
  `persistent/multiace_tag_captures.json`, a `tray_cards` key and per-spool `rolls` in
  `multiace_spools.json`, `[ace] tangle_detection`. Saved-variable text has `%` replaced by U+FF05. Going
  back to decay71 would leave these behind; decay71's loader takes spool rows as plain dicts and the merger
  would drop `tangle_detection` as an orphan [inference].

## Risk: installer and update path

All of this runs as root (`check_root`, `install.sh:403`).

- **Delivery.** `curl … raw.githubusercontent.com/…/main/install.sh | sh`: the script is whatever `main` is at
  that moment, unpinned and unsigned. It then asks the GitHub API for the latest release, downloads the
  tarball and a `.sha256` **from the same release** (`install.sh:683-705`), checks for absolute and `..`
  paths, and compares `VERSION` with the tag. That detects corruption, not a compromised account. Our own
  decay71 procedure has the same trust root but pins a tag and reads it first.
- **What it executes.** The release's `install_multiace.sh --install-web` (replaces Klipper `extras/` and
  `kinematics/` files, creates `/oem/.debug` if missing, `pip3 install --user` from PyPI as `lava`, writes
  the nginx file and `S98multiace-web`), then `/etc/init.d/S60klipper restart`, optionally `screen.sh` and
  the firmware tool, then a reboot.
- **Does the default answer flash ACE firmware?** With a terminal it asks `y = everything, c = choose,
  n = stop`; Enter stops with "Nothing was changed" (`install.sh:918-954`). `y` includes ACE2-Open for every
  **eligible** unit. `--all` flashes without asking. Without a terminal and without flags, nothing is
  flashed. The README install line is honest about this as of `eac1b9d`.
- **Could gen-1 units be flashed by it?** Not by this path [source]: the firmware line is not even offered
  when every unit is `unsupported`, and `unit_unsupported` rejects `iap_v1` first. A gen-1 can be flashed
  only from the web firmware card with a user-supplied, md5-matching image (decay71 code).
- **Guards.** Refuses while printing or busy, on firmware ≥ 2.3, on a paxx-managed multiACE
  (`check_managed`), and while a flash is running. Signals are trapped during the critical section.
- **Backup.** A tar of `printer.cfg`, `extended/`, the spool list, `ace*.py`, the stock-replacing modules,
  the whole web directory and the nginx/init files into `/userdata/multiace-backups/` (`install.sh:723-752`);
  it keeps the first and the newest five. A failed install restores it automatically. Because the web
  directory is included, it would capture our overlay-patched `app.js`.
- **Is `--original` sound for us?** It is a decay71 reinstall, not a restore. It fetches decay71's **latest
  final** (v2.00 today) and runs decay71's installer, which merges `ace.cfg` (orphans dropped again),
  replaces `app.js` (overlays gone) and the nginx file. The sound way back is the tar backup
  (`tar -xzf <backup> -C / && reboot`) or our README procedure. Neither touches ACE firmware.
- **Project maturity.** Two days old, one author, 20 commits, three releases' worth of features in 48 hours,
  one hardware configuration. decay71 has the user base and our overlay history. MultiAcePro also dropped
  decay71's `tests/` (including the gen-1 self-checks) from its tree and CI.

## Licences

| Item | Licence | Usable by us? |
|---|---|---|
| MultiAcePro code | GPL-3.0, changed files listed in NOTICE.md | Yes, same licence as this repo |
| `filament_library.txt.gz` | SpoolmanDB, MIT, licence text embedded in line 1 | Yes; take it from SpoolmanDB directly |
| `tag_formats/data/` | TigerTag lists, CC0-1.0 [claim] | Yes |
| `screen/` source | HelixScreen GPL-3.0-or-later plus its exceptions file | Yes as reference. The shipped `screen.tar.gz` is an author-built binary, "not the same byte for byte" on rebuild (`screen/README.md`) |
| Fonts and icons | Archivo and Noto OFL-1.1, Material Design Icons Apache-2.0, Vue MIT | Fine, but nothing we need |
| Page and screen pictures | Image-generator output made with product photos as reference (NOTICE.md) | Do not copy; provenance is unclear |
| ACE firmware | None shipped [claim, NOTICE.md]. ACE2-Open is a MIT patch applied to Anycubic's image on the printer. The gen-1 tunnel image is a third-party modified Anycubic binary; decay71's doc says its source ships no licence file, MultiAcePro's CREDITS calls that repo GPL-3.0 | Never redistribute either from our repo |
| Test tag dumps | OpenRFID GPL-3.0, Simon-CR MIT | Not in releases |

## Re-check triggers

| Trigger | Re-check |
|---|---|
| An ACE 2 Pro joins the rig | Tangle watch, Bambu/tag reading and the firmware updater all become reachable. Re-run this review against the then-current tag |
| MultiAcePro publishes a gen-1 or multi-unit hardware report, or passes ~3 months with issues answered | Maintenance weighting |
| decay71 marks ≥ 2.01 as Latest, or PAXX moves to a 2.2.0 base | Path (d); run `decay71_check.sh` first |
| decay71 touches `merge_ace_cfg.py` or lists the three keys in `ace.cfg` | Drop the orphan step from the upgrade checklist |
| We decide to tag spools with NTAG stickers | Gen-1 tunnel firmware, and with it MultiAcePro's tag formats |
| A per-head filament motion sensor is fitted | Port the `TangleWatch` verdict logic |
| PAXX upgrade to -24 or -25 | Touchscreen pages become installable |

## Not verified

- Nothing was executed: no installer run, no tests run, no flash, no page opened. "Tested how" is the
  project's wording.
- The v2.12.0 release tarball was not downloaded or compared with the tag; `screen.tar.gz` was not inspected.
- `screen/changes.patch` (289 KB) and most of `ace_rc522.py`, `ace_tag_formats.py`, `app.js`, `index.html`
  were not read.
- Whether a V1.3.863 status report carries any field usable like `cont_assist_time` was not checked on the
  rig; the "no" rests on the capability table.
- The paxx12-23 stock GUI hash, and the claim that `S60klipper restart` re-flashes stock ACE firmware.
- The insert-read call chain on v1 was not traced end to end.
- decay71's issue tracker was searched for `ace_device_count` (3 closed hits, none titled about the merge)
  but the issues were not read.
