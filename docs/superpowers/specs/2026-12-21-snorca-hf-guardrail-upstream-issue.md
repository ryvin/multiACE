# Draft upstream issue for Mnemonic3D/Snorca-MultiAce (NOT YET FILED)

This is a draft only. Post it only after the user approves the wording. To file:
`gh issue create -R Mnemonic3D/Snorca-MultiAce --title "<title>" -F <body section saved to a file>`.
Before filing, re-check the two code references against the latest Snorca `main`. They were read on
2026-12-21 at `6151d262e8`.

---

**Title:** Feature request: warn when a filament's temperature or volumetric speed doesn't suit the nozzle (high-flow), and let slot overrides apply to any slot

**Setup:** Snapmaker U1, 4 heads, all 0.4 mm high-flow nozzles. 2× ACE Pro in decay71 multiACE v2.00
"multi" mode (head N ← slot N of either ACE). PAXX 12-23.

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

**Request:** Snorca already knows each tool's nozzle and filament when it plans a print, and it
already warns about PLA/PETG mixes (`b3b60520bd`). Could it also warn before sending when, for a
tool:

- the nozzle is high-flow and the filament's nozzle temperature is below a per-material minimum
  (e.g. PLA < 215 °C), or
- `filament_max_volumetric_speed` is above a per-material/per-nozzle ceiling.

A small editable table of thresholds would be enough. A warning that the user can dismiss
would be enough too; it doesn't need to block the print.

### 2. Slot overrides are hard-coded to one slot

`src/slic3r/Utils/SnorcaFilamentSync.hpp:196-198` rejects any override that isn't `ACE:0:3`
with material `PETG` ("brown slot override must be PETG"). This looks like a leftover from a
specific setup. Could overrides be allowed for any slot and material, so other setups can use
the feature?

Thanks for the project. The slot-aware profile sync is a nice idea.
