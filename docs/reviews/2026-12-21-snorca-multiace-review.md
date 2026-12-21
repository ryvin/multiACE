# Snorca-MultiAce review against multiACE (2026-12-21)

**Repo reviewed:** github.com/Mnemonic3D/Snorca-MultiAce at `6151d262e8`. It is an AGPL-3.0 fork of
OrcaSlicer/Snapmaker Orca. The review was read-only; nothing was installed on Davinci-U1.

**Related documents:**
- [Companion deep dive](2026-12-21-snorca-companion-deep-dive.md): feature-by-feature, whether to build each one.
- [profileguard plugin design](../superpowers/specs/2026-12-21-profileguard-plugin-design.md): our own
  temperature and volumetric guardrail.
- [Draft upstream issue](../superpowers/specs/2026-12-21-snorca-hf-guardrail-upstream-issue.md): not filed yet.

## Verdict

- **The slicer is safe to try.** It is a pure HTTP client of decay71's `/multiace/api/state` and
  `/multiace/api/preflight*` endpoints, plus Moonraker `printer/objects/query` and `print/cancel`
  (`src/slic3r/Utils/MultiACE.cpp`). It installs nothing on the printer.
  - It understands multi mode as "slot N feeds head N" (`src/slic3r/Utils/SnorcaFilamentSync.hpp:237-252`).
  - It treats `source == "override"` slot labels as identified (:299), so FilamentHub-written labels show up.
  - It only connects to private IPv4 addresses (:176), so the Cloudflare hostname won't work.
  - Its own slot-override feature is hard-coded to `ACE:0:3` + PETG (:196-198), so it's unusable here.
- **Don't run the Companion** (`ace-label-installer/`).
  - It patches decay71 and PAXX files as root over SSH.
  - It preloads `libace-label.so` into the stock touchscreen GUI (`src/payload/40-ace-label.sh:21`). That
    library has no source in the repo.
  - It requires the PAXX build 24 `print_task_config.py` hash; the rig is on 12-23.
  - Its downloads and the v18 slicer are marked withdrawn (`docs/snorca-guide.md:9`,
    `ace-label-installer/README.md:3`). The current release is v17.
- **There are no temperature or volumetric checks.** The only related check is a PLA/PETG mix warning
  (`b3b60520bd`), so Snorca would not have caught the Head 4 200 °C / 30 mm³/s profile.
- **Licence:** AGPL-3.0 vs our GPL-3.0. Re-implement from behaviour; don't copy code.

## Decisions taken

- The Companion stays off the printer.
- We build our own guardrail as a sidecar plugin (`profileguard`, design linked above) instead of
  relying on the slicer.
- The upstream feature request to Snorca is drafted. It will be filed after the user approves the wording.
