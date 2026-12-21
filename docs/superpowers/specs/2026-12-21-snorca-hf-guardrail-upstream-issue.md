# Draft upstream issue for Mnemonic3D/Snorca-MultiAce (NOT YET FILED)

This is a draft only. Post it only after the user approves the wording. To file:
`gh issue create -R Mnemonic3D/Snorca-MultiAce --title "<title>" -F <body section saved to a file>`.
The request itself does not depend on versions. Three things in the draft do, and were true on
2026-12-21 at Snorca-MultiAce `6151d262e8`. Re-check each against the latest Snorca-MultiAce `main` before filing:

- **Section 1 is still needed:** no temperature or volumetric check has been added
  (search `src/slic3r/Utils/MultiACE.cpp` and the `Snorca*` files for `volumetric`). If one has, drop section 1.
- **Section 2 is still true:** `normalize()` in `SnorcaFilamentSync.hpp` still requires `ACE:0:3` and
  `PETG`. If not, drop section 2. Update the line numbers and the `b3b60520bd` reference either way.
- **The Setup line** describes the rig on the day of filing. Update the versions. The print that
  failed ran on 2026-12-17, when the rig was still on decay71 1.27b (v2.00 was installed 12-18);
  say so if the wording is kept as "what happened".

The 215 °C example threshold comes from 0.4 high-flow nozzles and PLA only. Keep it worded as an example.

---

**Title:** Feature request: warn when a filament's temperature or volumetric speed doesn't suit the nozzle (high-flow), and let slot overrides apply to any slot

**Setup (2026-12-21):** Snapmaker U1, 4 heads, all 0.4 mm high-flow nozzles. 2× ACE Pro in decay71
multiACE v2.00 "multi" mode (head N ← slot N of either ACE). PAXX `2.0.0-paxx12-23`. The print
described below ran on decay71 1.27b, four days earlier.

### 1. Temperature and volumetric speed check per nozzle

**What happened:** a print kept pausing with multiACE "heavy resistance" (Air-Print / chew)
errors on one head. The cause turned out to be the slicer profile for that head's filament
(`CCTREE PLA Matte`). It sliced at `nozzle_temperature = 200` with
`filament_max_volumetric_speed = 30`. Files that printed cleanly on the same head, lane and
spool used 220 °C with a 12–15 mm³/s cap.

The extruder load was measured with the toolhead's eddy coil (the same signal the multiACE
detector uses), extruding at the purge position with the order 200 → 220 → 200 °C:

| Run | 3 mm/s | 8 mm/s |
|---|---|---|
| 200 °C | 3094 | 5197 |
| 220 °C | 1135 | 3662 |
| 200 °C again | 2997 | 5273 |

So at 200 °C the head works about 2.7× harder at 3 mm/s and about 1.4× harder at 8 mm/s, and the
result repeats within 3%.

**Request:** Snorca-MultiAce already knows each tool's nozzle and filament when it plans a print, and it
already warns about PLA/PETG mixes (`b3b60520bd`). Could it also warn before sending when, for a
tool:

- the filament's nozzle temperature is below a minimum for that material and that tool's nozzle
  type (e.g. PLA on 0.4 high-flow < 215 °C), or
- `filament_max_volumetric_speed` is above a per-material/per-nozzle ceiling.

A small editable table of thresholds would be enough. A warning that the user can dismiss
would be enough too; it doesn't need to block the print.

### 2. Slot overrides are hard-coded to one slot

`src/slic3r/Utils/SnorcaFilamentSync.hpp:196-198` rejects any override that isn't `ACE:0:3`
with material `PETG` ("brown slot override must be PETG"). This looks like a leftover from a
specific setup. Could overrides be allowed for any slot and material, so other setups can use
the feature?

Thanks for the project. The slot-aware profile sync is a nice idea.
