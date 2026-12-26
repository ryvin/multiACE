# Gen-1 ACE Pro RFID: implementation plan (2026-12-26)

**Goal:** read every filament tag these two first-generation ACE Pro units can physically reach, link
each tag to a spool in FilamentHub, and turn that into slot labels that are never silently wrong.

**Scope decision (user):** "all the RFID tags we can". Full decode where the reader returns data,
UID-to-spool linking for everything else that answers with a UID, our own stickers for untagged spools.

**Not authorised by this plan:** flashing ACE firmware. That is a separate approval at the time, one
unit first (runbook in section 8). Everything in phases 0 to 2 needs no flash.

**How to read this.** Statements about other projects are written as *durable reason*, then *dated
fact*, then *re-check trigger*. Evidence marks:

- **[source]** read in the named file at the named version
- **[live]** read from the rig over HTTP GET on 2026-12-25
- **[claim]** the other project's own statement, not reproduced here
- **[inference]** reasoned from source, never exercised

Versions pinned for every citation: decay71 `v2.00` (tags in this repo), MultiAcePro `e3069ba`,
Godless50/ACE-PRO-v1.-NFC-UID `ec8f37b`, Jupsi/OpenCubic release `v1.0.3` (2026-11-15),
paxx12 Extended Firmware `750ff7fd` (2026-12-24). Citations drift; re-find by symbol.

Out of scope here, owned by `docs/superpowers/specs/2026-12-26-gen1-ace-watch-design.md` (not yet
written when this plan was made): spool-ended watch, stale-label flags for untagged spools, the
filament library. Interfaces to it are listed in section 9.

---

## 1. What the hardware can and cannot do

### 1.1 Three readers, not one

The rig has three places a tag can be read. Only the third needs a flash.

| Route | Where | Needs | Evidence that it exists on this rig |
|---|---|---|---|
| **S** stock ACE | ACE Pro on `V1.3.863` | nothing | [live] both units report `firmware: V1.3.863`, `gen1_tunnel: false` |
| **F** U1 feeder readers | the printer's own four spool-holder readers, `filament_detect` object | nothing (PAXX extended firmware already adds NTAG and UID pass-through) | [live] `filament_detect.info[n]` carries `CARD_UID`, `CARD_TYPE` and `CARD_EVENT_TIME`; the last key exists only with PAXX patch `13-patch-rfid/09` [source] |
| **A** ACE firmware auto-read | ACE Pro on community image, read while the spool turns during insert | flash | [claim] OpenCubic supported-spools table; Godless50 report |
| **T** ACE tunnel read | same image, host drives the RC522 via `ACE_TAG_READ` | flash | [source] `ace_gen1_tunnel.py`; two live captures quoted in decay71 `GEN1_TAG_TUNNEL.md` [claim] |

A phone is a fourth reader and the only one that reaches ISO 15693.

### 1.2 Capability table

Cell values: **full** = material and colour at least, **UID** = per-chip identity only, **code** = a
non-unique product or format code, **none**.

| Tag | Chip | S stock ACE | F feeder reader (default detection) | A auto-read on CV1.3.871 | T tunnel, decay71 v2.00 as shipped | T with our phase-4 patch | Evidence rank |
|---|---|---|---|---|---|---|---|
| Anycubic | NTAG215 | full, no UID | UID only | full, no UID | UID | full + UID | 1: real dump, stock path, [live] rfid semantics |
| OpenSpool | NTAG215/216 NDEF JSON | none | full + UID | material, colour; `sku` is the constant `OPENSPOOL`; brand dropped | full + UID | full + UID | 1: real dump; gen-1 hardware reports for A and T [claim]; one open failure report (OpenCubic #10) |
| TigerTag | NTAG213 raw | none | UID (full with OpenRFID) | full [claim: verified on ACE 1 Pro with one Jayo tag] | UID | full + UID | 1: real dump; one gen-1 hardware report |
| Bambu Lab | MIFARE Classic 1K | none | UID (`CARD_TYPE: M1`); full with OpenRFID + user-supplied key | full, non-unique variant code, **no UID** [claim: confirmed on ACE 1 Pro] | **none** (SELECT answers, no page, no UID) | none | 1 for A: real dump + gen-1 report. 0 for T |
| Elegoo | NTAG213 raw | none | UID (OpenRFID: off by default, "unreliable") | parser present, untested [claim] | UID | full + UID | 2: real dump, no gen-1 hardware report |
| OpenTag3D | NTAG215/216 NDEF binary | none | UID (full with OpenRFID) | no parser: UID expected in `sku` (see 1.3) | UID | full + UID | 2: real dump (243 bytes, beyond decay71's 144-byte window) |
| SpoolEase | NTAG NDEF URI | none | UID (OpenRFID: off by default) | no parser: UID expected | UID | full + UID | 2: real dump |
| QIDI | MIFARE Classic, default key | none | UID (full with OpenRFID) | parser is a stub [claim]: UID expected | none | none | 3: one block dump; nothing on gen-1 |
| Creality | MIFARE Classic, encrypted | none | UID; full with OpenRFID + two user-supplied keys | parser is a stub: UID expected | none | none | 3: no dump |
| Snapmaker | MIFARE Classic, signed | none | **full, native** | not recognised [claim: Godless50 issue #1] | none | none | 1 for F |
| Blank NTAG sticker | NTAG213/215 | none (`rfid: 1`, same as no tag) | UID (`CARD_TYPE: NTAG`) | UID expected in `sku` | UID | UID | 1 for T (two live captures [claim]); unproven for A |
| nfc2klipper, Spoolman link/URL | NTAG NDEF | none | UID | no parser: UID expected | UID | spool number + UID | 3: regex only, no dump |
| OpenPrintTag (real Prusa tags), any ISO 15693 | ICODE SLIX | none | none | none | none | none | physically impossible, see below |

**Physically impossible: ISO 15693.** The ACE reader is an MFRC522-class chip and the U1 readers are
FM175xx; both speak ISO 14443-A only. No firmware changes that. Nearest thing that works: read the
tag with a phone and link the spool by the UID the phone shows (phase 1 manual entry).
- *Dated fact:* PAXX `docs/design/rfid.md` says the same for the U1 [claim]; OpenCubic lists an
  "OpenPrintTag" parser for NTAG213/215, untested.
- *Re-check:* never for the radio; re-check only if we add an external PN5180-class reader.

### 1.3 Tier (a): stock V1.3.863, exactly

- The slot record gives `rfid` (int), `sku`, `type`, `color`, `brand`.
- `rfid` values seen: `0` empty slot, `1` spool present with no recognised tag, `2` tag recognised
  [live for 0 and 1; `2` and `3` (read in progress) from decay71 source, `ace.py` `_pair_dedupe_firmware_ids`].
- Anycubic tag: `rfid: 2`, product `sku` such as `AHPETK-102`, `type`, `color`, `brand: AC` [claim,
  Godless50 `REPORT-EN.md` section 10]. The sku is a product code, not a roll identity.
- Any foreign tag: `rfid: 1`, empty fields, indistinguishable from an untagged spool [claim, same
  section; consistent with [live]: our untagged spools read `rfid: 1`].
- **No useful signal for foreign tags without a flash on the ACE itself.** The useful no-flash
  signal is route F.

### 1.4 Tier (b): what the tunnel image adds

The image is OpenCubic CFW v1.1.1 (multi-vendor parsers inside the ACE) plus two Godless50 stubs.

1. **Firmware auto-read (route A).** Runs on insert, while the loader turns the spool. Result arrives in
   the ordinary slot status with `rfid: 2`. No host action, no 7-second stalls. Formats per the table.
2. **UID stub.** On the "no parser recognised this tag" branch only, the stub writes `rfid = 2` and
   14 hex characters of the raw UID buffer into the slot record [source: `REPORT-EN.md` appendix A,
   stub listing]. A tag a parser *did* recognise keeps its non-unique code and gets no UID.
   - **Unproven for us:** no captured gen-1 status showing a UID in `sku` was found in any source.
     The only capture is `sku: OPENSPOOL` and a photo with `G00-G00`. Phase 3 test T3.2 settles it.
     The plan does not depend on it: route T is the proven UID path.
   - For a 4-byte MIFARE UID the stub still copies 7 bytes; what bytes 5 to 7 hold is unknown
     [inference]. The resolver therefore also matches on the first 8 hex digits.
3. **Tunnel (route T).** Nine raw operations on the reader chip, carried by `filament_recognition`:
   register read/write, FIFO read/write, PCD command, SELECT, acquire, release
   [source: `artefacts_stub_rc522.s` op table].
   - decay71 v2.00 uses them for one thing: SELECT, NTAG `READ(0x30)` of page 0 (UID with both BCC
     bytes checked), then pages 4 to 39 decoded as OpenSpool only [source: `_read_slot`,
     `read_openspool`, `OPENSPOOL_LAST_PAGE = 39`].
   - The raw user bytes are read but **not kept and not exposed**: `get_status` carries
     uid/format/material/color/brand only [source: `_gen1_tunnel_status`]. This is why a non-OpenSpool
     format cannot be decoded over HTTP today, and why phase 4 needs one small overlay patch.
   - `ACE_TAG_READ PAGE=n` dumps any 16 bytes to the console, but a page-0 search turns the spool
     back afterwards, so later page reads find no card. It also overwrites the stored read with an
     empty UID [source: `_cmd_ace_tag_read_gen1` calls `_gen1_tunnel_store` for every page]. Not a
     usable substitute for the patch.

### 1.5 MIFARE Classic through the tunnel: settled from source

**Authentication can be issued. A full read cannot be done with the current image and host.**

| Question | Answer | Where the limit is |
|---|---|---|
| Does op 3 accept `MFAuthent` (0x0E)? | Yes. `op_pcd` passes `a2` straight to `CommandReg`; `a1` allows 63 FIFO bytes; the wait mask `0x31` includes `IdleIRq`, which ends an authentication [source: `xcv_core`, `IRQ_MASK`] | none |
| Can the host learn a 4-byte UID to authenticate with? | **No.** Op 6 runs the firmware's own anticollision and returns only a status byte. There is no op that returns the UID buffer. The host cannot run anticollision itself because `xcv_core` forces `TxCRCEn` on every transceive and anticollision frames carry no CRC [source] | **firmware** (stub) |
| Does decay71's read routine survive after an authentication? | No. `read_page` writes `TxModeReg` through op 1, and an op-1 write to 0x12 triggers `full_bringup`, which soft-resets the chip and drops the Crypto1 session [source: stub header, `full_bringup`] | host (fixable in an overlay) |
| Keys | Bambu derives per-sector keys from the UID (HKDF); QIDI uses the public default key [source: MultiAcePro `tag_formats/qidi.json`]; Creality needs two keys nobody publishes | data |
| Time | every transceive stalls the unit about 7 s [claim, decay71 FA log 2026-10-03]. Bambu needs one authentication per sector plus the block reads: roughly 20 transceives, over two minutes, with the field held throughout | physics of this stub |
| Has anyone done it on gen-1? | No report found in either tracker | evidence |

**Bambu specifically.** On the ACE: decoded by the firmware itself on insert (route A), with a variant
code that is shared by every roll of that product, and no UID by any ACE route. Per-roll identity
for a Bambu spool comes from the feeder reader or a phone at enrolment (UID), and the ACE slot is
then matched by variant code plus colour against enrolled spools. One candidate: proposed. Several:
the user picks. This is a link by product, stated as such in the UI, never shown as "verified".

**Later-phase candidate, not built on hope (phase 6):** QIDI, because the key is public and the UID
may arrive through the UID stub. It needs a tag on the bench and a new host routine.

- *Re-check triggers:* Godless50 publishes an image with an op that returns the UID buffer, or a
  no-CRC transceive flag; OpenCubic ships the per-slot `uid` field for ACE 1 (their issue #11, open,
  "firmware size is close to its limit" as of 2026-12-15).

### 1.6 Writing tags

- decay71 v2.00 refuses tag writes on gen-1: `ACE_TAG_WRITE` requires `v2_command_set` and the
  ACE2-Open firmware; the unit reports `can_write_tags: false` [source: `_tag_read_guards`; [live]].
- The tunnel could carry an NTAG `WRITE(0xA2)`: six FIFO bytes and one transceive per page, with the
  forced receive-CRC flagging an error on the 4-bit ACK while the write itself lands [inference].
  An OpenSpool record is 40 to 50 pages: five to six minutes of 7-second stalls per sticker, on
  unproven code in a printer-safety-critical module.
- **Decision built into this plan:** stickers are written with a phone (two seconds, proven apps).
  The plugin produces the payload. A tunnel write stays an optional bench experiment in phase 5.

---

## 2. Physical limits of the ACE reader

| Limit | Value | Evidence |
|---|---|---|
| Slots covered | all four, through **two antennas with two bays each**: slots 0 and 1 share one, slots 2 and 3 share the other. Reader channel for a slot is `0,1,2,3 -> 0,2,1,3` | [source] `slot_channel()`; Godless50 tunnel report section 4 ("owner-confirmed"). The older "pairs 1&3 / 2&4" text in `REPORT-EN.md` is marked superseded by its own author |
| Two spools on one antenna | only one tag is readable at a time. The firmware hands the last successful read to the partner slot too ("borrowed UID") | [claim] report section 2; decay71 has `_pair_dedupe_firmware_ids` and a HLTA step for a known partner card [source] |
| Must the spool turn? | Yes. The tag answers only while it faces the coil; about half a turn moves it out | [claim] tunnel report section 5 |
| Who turns it | Firmware auto-read: the insert preload does. `ACE_TAG_READ`: 20 mm feed steps up to 650 mm, then the same distance back, only when no print runs and the slot feeds no head. Otherwise in place | [source] `_gen1_search_read`, `_gen1_lane_movable` |
| Read time | tag already in the field: one transceive, about 8 to 10 s for the UID; about 70 s with the OpenSpool area (ten transceives). A search adds its feed steps. Each extra 16 bytes costs about 7 s | [claim] decay71 doc; arithmetic |
| Blocked meanwhile | that ACE unit's firmware stalls about 7 s per transceive: lamps blink, gate readings flicker, motor commands are refused. Klipper itself is not blocked (greenlet). The other ACE is unaffected [inference] | [claim] `GEN1_TAG_TUNNEL.md` |
| During an insert | **dangerous.** A session overlapping an insert made the preload drop the spool and took the unit off USB (hardware, 2026-10-03). decay71 aborts a session when any slot reports `preload` or `shifting` | [claim] same doc; [source] `_gen1_session_abort` |
| During a print | decay71 allows an in-place read. **We do not.** Durable reason: a 7-second firmware stall and flickering gates on a unit in the filament path is exactly the disturbance our end-of-spool and runout handling must not see. Our Read button is refused unless `print_stats.state` is idle | [source] for decay71's rule; our rule is policy |
| Slot loaded in a head | no rotation, so a read works only if the tag happens to face the coil. The useful moment is the insert, before the slot is loaded | [source] |
| Persistence | tunnel reads survive a Klipper restart (`ace__gen1_tag_reads`), are dropped when the slot reads empty, and **a spool swapped while the printer was off keeps the old UID until read again** | [source]; drives policy rule R7 |

---

## 3. What decay71 v2.00 already does (do not rebuild)

| Already there | Where | Our use |
|---|---|---|
| Firmware tag identity shown on the slot card, precedence **Override > RFID > job** | `web/backend/main.py` `_parse_state` | We never write an override just to show what the tag said. The card already shows it (`source: rfid`) |
| `rfid_data` (material, brand, sku, subtype, colour) and `uid`, `tag_format` per slot in `/api/state`, even when an override hides them | same; [live] keys present | Our only input for routes A and T. No patch needed |
| Override dies with the spool: confirmed gate 0 drops it (`remember_filament` is false on the rig [live]) | same | Stale-label risk is bounded by decay71, we add nothing |
| Local spool table, bind by tag code, "learn the code of the spool bound here" | `ace_spool.py` `_spool_bind_by_tag` | **Not used.** The rig is `spool_mode: local` with four placeholder rows [live]. FilamentHub is our inventory. We do not touch `multiace_spools.json` |
| Spoolman adoption by `extra.card_uids` (plural, SpoolLink's field) | `main.py` `adopt_by_tags` | Not used: FilamentHub's field is `extra.card_uid` (singular). See 9.2 |
| `ACE_TAG_READ`, partner attribution, search rotation, abort on insert | `ace.py` | Called as is from phase 3. Never reimplemented |
| Gen-1 flasher with md5 allowlist and dry run | `web/backend/ace1_flash.py` | The runbook uses it as is |
| Feeder-reader capture | `ace_spool.py` `_spool_head_reader_capture` | Returns early when the head uses an ACE, so `head_tag_uid` stays empty in multi mode [source; [live] `{}`]. We read `filament_detect` directly |

MultiAcePro adds one thing we take: `ace_tag_formats.py`, a standard-library decoder driven by JSON
format files, with no Klipper import (GPL-3.0, same as this repo). We vendor it into the plugin
(phase 2). Its "label follows the card" and new-tag notice live inside its web backend and are not
portable; our policy engine covers the same ground.

---

## 4. Architecture

```
 phone (NFC app / Web NFC page) --UID or NDEF--+
 U1 feeder readers --Moonraker GET filament_detect--+      FilamentHub / Spoolman
 ACE slots --decay71 GET /api/plugin-api/state------+      extra.card_uid  (UID -> spool, truth)
            (rfid, rfid_data.sku, uid, tag_format)  |      extra.filamenthub.location
            Moonraker GET ace.aces[].tag_tunnel     v            ^
                                          +----------------------+------+
                                          |  filamenthub plugin (8089)  |
                                          |  observe -> resolve -> decide|
                                          |  tags.json (sightings only) |
                                          +--------------+--------------+
                                                         | POST /api/slot-override (existing path)
                                                         v
                                             decay71 slot label -> head identity -> quad replenish
```

**Where the code goes, and why.**

- **Everything except one patch lives in `multiace_plugins/filamenthub/`.** Durable reason: decay71
  upgrades overwrite its files and never touch the plugin; the plugin already owns the picker, the
  desired store and the FilamentHub client. HTTP only, no multiACE import.
- **UID-to-spool truth is FilamentHub's `extra.card_uid`.** The plugin keeps no second mapping, so
  the other printer's watcher and this plugin can never disagree about which spool a tag is.
- **One overlay patch, phase 4 only:** `ops/decay71_overlay/gen1_userdata_patch.py`. Justification:
  the raw user bytes exist only inside the tunnel read session and decay71 drops them (1.4). No HTTP
  route can recover them. The patch keeps them and adds one string to `get_status`. It follows the
  existing overlay contract (idempotent, `--check`, refuses on changed upstream text, fixtures).
- **No patch for routes A, F or the UID path of T.**

**Label safety (why policy is strict).** A slot label is copied into the head identity when the slot
feeds a head, and quad replenish matches backups on it. Changing the override of a head-loaded slot
rewrites `head_source[head]`, and deleting the override does not undo it (project memory,
2026-10-12). So a tag-derived label is a *proposal* until a rule below says it may be written.

### 4.1 Policy rules (single source: `tag_policy.py`)

| # | Situation | Action |
|---|---|---|
| R1 | No UID and no decoded identity | `none` |
| R2 | Same UID observed in two occupied slots (same antenna pair or across units) | `ambiguous` for both. Never write. Reason shown: shared antenna or stale read |
| R3 | Slot feeds a head | never auto-apply. `propose` only, with the warning that applying rewrites the head identity |
| R4 | A label exists that the plugin did not write for this spool (set in decay71's own picker, or desired entry without this `tag_uid`) and it differs in material, colour or brand | `conflict`. Never write. Both shown side by side; the user chooses |
| R5 | A label exists and equals the resolved spool | `verified`. Record `tag_uid` on the desired entry. No override write |
| R6 | No label, UID resolves to exactly one spool, not head-loaded, read is fresh (R7) | `propose`; `apply` only when `FILAMENTHUB_TAG_AUTO_APPLY=1` |
| R7 | Freshness: a UID counts as fresh only if (a) it comes from the slot's current firmware status (`rfid: 2`), or (b) the plugin itself triggered the tunnel read in this process, after the slot was last seen empty | anything else is shown as "last known", `propose` at most |
| R8 | Resolved spool is recorded at another slot | old slot now empty, or showing a different UID: treat as **moved** (proposal says "moved from"; apply releases the old location). Old slot still occupied with nothing contradicting: `ambiguous` |
| R9 | UID is in no spool (`unknown_tag`) | "New tag" card: link to an existing spool, create a spool from a profile (prefilled from decoded data), or dismiss. **Never label from a UID alone** |
| R10 | Product code only (Anycubic sku, Bambu variant, `OPENSPOOL`) | match enrolled spools by code + colour. One: `propose`, marked "by product". More: the user picks. Never `verified` |
| R11 | UID claimed by two spools in FilamentHub | `ambiguous_spools`, link refused until one claim is cleared (tag recycling is FilamentHub's flow) |
| R12 | Partial cascade UID (8 hex starting `88`) | not an identity. `none`, shown as "incomplete read" |

---

## 5. Phases

Every phase ends usable and tested. Phases 0 to 2 need no flash. Gate G1 sits before phase 3.

| Phase | Delivers | Flash? |
|---|---|---|
| 0 | Evidence and fixtures; three short checks at the printer | no |
| 1 | Tag registry, resolver, policy engine, "scan, find spool, tap slot" with phone-read UIDs | no |
| 2 | Format decoder (vendored) fed by phone NDEF; feeder-reader scan station | no |
| **G1** | **flash decision, unit 1** | |
| 3 | Flash runbook on one unit; firmware identities and UIDs consumed; Read button; drift alarm | **yes, unit 1** |
| **G2** | **unit 2 decision after one clean print week** | |
| 4 | Overlay patch for raw user bytes; every NTAG format decoded from the ACE | yes |
| 5 | Stickers: payload, phone writer page, sticker guidance | no (phone) |
| 6 | Research only: MIFARE through the tunnel, upstream asks | n/a |

Conventions for all tasks: TDD (failing test first, shown failing), `pytest` from
`multiace_plugins/filamenthub`, respx for HTTP, AAA structure, immutable data (frozen dataclasses,
new dicts), GPL-3.0 header on new Python files, work on a branch, no test against a head-loaded slot.

---

## 6. Phase 0: evidence and fixtures (no flash)

### Task 0.1 Fixtures from the live rig (read-only GET)

- Files: `tests/fixtures/state_stock_untagged.json` (trimmed `/api/plugin-api/state`: two units,
  `rfid` 0 and 1, one override slot), `tests/fixtures/filament_detect_idle.json`.
- Strip `serial_path`, `unit_key`, `path` before saving. No addresses in fixtures.
- Synthetic fixtures built from the documented shapes, each with a header comment naming its source:
  `state_cfw_openspool.json` (`rfid: 2`, `rfid_data.sku: "OPENSPOOL"`),
  `state_cfw_uid_sku.json` (`rfid_data.sku: "04225251C82A81"`),
  `state_cfw_bambu.json` (variant code, no uid),
  `state_tunnel_uid.json` (`uid: "04225251C82A81"`, `tag_format: "ntag"`),
  `state_pair_borrowed.json` (same UID on slots 0 and 1).
- Done when: `pytest tests/test_fixtures.py` proves every fixture parses and contains no
  `192.168.`, no `/dev/serial`.
- Known-bad input: a fixture with a `serial_path` key must fail that test.

### Task 0.2 Read `/etc/init.d/S60klipper` (user or implementer, read-only, needs approval for SSH)

- Why: section 8.3. The re-flash claim cannot be verified from any source we hold.
- Save the text to `ops/decay71_overlay/testdata/S60klipper.stock.txt`. Record in section 8.3 of
  this plan whether it contains any ACE or serial firmware step.
- Done when: the file is committed and 8.3 is updated with a `Verified:` line or an explicit
  "no ACE step found".

### Task 0.3 Feeder-reader experiment (user at the printer, idle, ten minutes)

Unknowns to settle before phase 2 builds on route F:

1. With the rig in multi mode, does holding a tagged spool at a feeder reader produce a read, or
   must `FILAMENT_DT_UPDATE CHANNEL=n` be sent?
2. Does a read change `print_task_config` or `ace.head_source` for that head? decay71's hook passes
   non-clear reads on to the stock callback [source: `_multiace_rfid_cb`], so a parsed tag may
   overwrite a head's filament info.
3. What does `CARD_UID` look like for a blank NTAG, an OpenSpool tag and a Bambu tag.

- Procedure: GET `printer/objects/query?filament_detect&print_task_config&ace` before and after each
  tag; diff. Use a channel whose head is **not** loaded.
- Stop condition: if any head identity changes, route F is limited to "printer idle and all heads
  empty", or dropped in favour of the phone. Record the result in this file.
- Done when: results table added under this task.

### Task 0.4 FilamentHub inventory check (read-only GET)

- Count spools with a real `extra.card_uid`, with a `VIRT-` one, and with none. State the list cap
  and the total separately.
- Done when: the three counts are recorded here with the command that produced them.
- **Result 2026-12-25** (`GET /api/v1/spool`, 176 spools, none archived): 32 with a real 7-byte UID,
  6 with a `VIRT-` placeholder, 1 with an empty value, 137 with no field. One UID is claimed by two
  spools, so rule R11 has a live case. UIDs are stored lower case with colons.

---

## 7. Phase 1: registry, resolver, policy (no flash)

**Built 2026-12-25.** Differences from the text below, all deliberate:

- State comes from `/api/state`. decay71 v2.00 answers 500 on every `/api/plugin-api/state` call
  (the alias omits an argument `get_state()` gained). *Re-check:* a decay71 release that fixes it.
- No `tag_auto_apply` setting and no `apply` action. Nothing in this phase runs unattended, so the
  switch would have done nothing. Add both with the background reader in phase 3 if wanted.
- No sightings log and no `/tags/sighting`; nothing read them. `tags.json` holds dismissed tags and
  learned product codes. `moonraker_url` waits for the feeder station (phase 2).
- `/tags/link` also refuses (409) to replace a spool's existing different tag without `force`.
- Freshness (R7) is `rfid == 2`.
- `/tags/apply` takes `seen_tag`, `seen_label` and `seen_head` (all required) in place of
  `expect_uid` and the confirm flags, and refuses when the slot differs from any of them. A
  confirmation given on a stale page therefore cannot replace something the user did not see.
- `verified` (R5) does not write `tag_uid` back; a later difference is then a conflict, the safe side.

Useful result: read a tag with a phone NFC app, paste or scan the UID in the FilamentHub tab, the
plugin shows the spool, one tap assigns it to a slot through the existing assign path.

### Task 1.1 `tag_uid.py`: normalise and classify

File: `src/filamenthub_plugin/tag_uid.py`, tests `tests/test_tag_uid.py`.

```python
UID_HEX_LENGTHS = (8, 14, 20)

def normalize_uid(value: object) -> str | None: ...
def is_partial_cascade(uid: str) -> bool: ...          # 8 hex, starts "88"
def uid_prefix4(uid: str) -> str: ...                  # first 8 hex digits

@dataclass(frozen=True)
class TagCode:
    kind: Literal["uid", "spool_ref", "product", "format_name", "none"]
    value: str

def classify_sku(sku: str | None) -> TagCode: ...
```

Rules: accept `str` with `:`, spaces, any case, or `list[int]` (the feeder's `CARD_UID`); return
upper-case bare hex; `None` for wrong length, non-hex, all zeros, or a `VIRT-` value.
`classify_sku`: 14 hex -> `uid`; `OS-` + 14 hex -> `uid`; `OS-<1..16 of A-Za-z0-9._->` or
`SM<digits>` -> `spool_ref`; `OPENSPOOL` -> `format_name`; empty -> `none`; else `product`.

Tests:
- `[4, 2, 55, 31, 30, 97, 128]` -> `"0402371F1E6180"`
- `"04:22:52:51:c8:2a:81"` -> `"04225251C82A81"`
- known-bad: `"VIRT-1A2B3C4D"`, `"00000000000000"`, `"04225"`, `"ZZ225251C82A81"`, `0`, `None`,
  `[4, 2]` -> `None`
- `classify_sku("AHPETK-102").kind == "product"`, `("OPENSPOOL")` -> `format_name`,
  `("OS-24")` -> `spool_ref` value `"24"`, `("OS-04A1B2C3D4E5F6")` -> `uid`
- `is_partial_cascade("88042252")` true, `("3BBB4EF4")` false

### Task 1.2 Spoolman client: read and write `card_uid`

File: `src/filamenthub_plugin/spoolman.py`, tests in `tests/test_spoolman.py`.

```python
# list_spools(): each row gains
#   "card_uid": str | None      (normalised; None for virtual or absent)
#   "virtual_tag": bool
async def find_spools_by_uid(self, uid: str) -> list[dict]: ...
async def set_card_uid(self, spool_id: int, uid: str, *,
                       clear_from: Sequence[int] = ()) -> None: ...
```

- `extra.card_uid` is a JSON-encoded scalar string (`json.dumps(uid)`), as `filaments.py` already
  writes for virtual tags. The PATCH carries every existing `extra` key unchanged, like
  `_set_location`.
- `find_spools_by_uid` matches the full UID, then falls back to `uid_prefix4` only when the stored
  value is 8 hex (R for 4-byte cards, section 1.4).
- Tests: single-encoded and double-encoded stored values both decode; archived spools excluded;
  PATCH body keeps `filamenthub`, `tags`, `pressure_advance_matrix`; `clear_from` PATCHes the other
  spool first and aborts the link if that PATCH fails.
- Known-bad: a spool whose `extra.card_uid` is `"\"VIRT-AB12CD34\""` must never match any physical
  UID; a 502 from FilamentHub must raise, not return an empty list.

### Task 1.3 `tag_store.py`: sightings and dismissals

File: `src/filamenthub_plugin/tag_store.py`, tests `tests/test_tag_store.py`.
Path from config `FILAMENTHUB_TAGS_PATH`, default `/userdata/filamenthub-plugin/state/tags.json`.

```python
def load_tags(path: str) -> dict: ...      # {"schema": 1, "sightings": [], "dismissed": {}, "codes": {}}
def save_tags(path: str, data: dict) -> None: ...          # atomic, like desired_store
def with_sighting(data: dict, sighting: dict, *, cap: int = 200) -> dict: ...   # returns a new dict
def with_dismissal(data: dict, ace: int, slot: int, uid: str) -> dict: ...
def with_code_hint(data: dict, code: str, spool_id: int) -> dict: ...           # product code -> spools
```

Sighting shape: `{"uid", "code", "route": "phone"|"feeder"|"ace_fw"|"ace_tunnel", "ace", "slot",
"channel", "format", "ts"}`. Holds no UID-to-spool mapping (that is FilamentHub's).
- Tests: cap enforced oldest-first; input dict not mutated; unreadable or wrong-schema file loads as
  empty and logs.
- Known-bad: a file containing `[]`, and a file with `"schema": 2`, both load as the empty structure.
- Config: add `tags_state_path`, `moonraker_url` (`MOONRAKER_URL`, default `http://127.0.0.1:7125`)
  and `tag_auto_apply` (`FILAMENTHUB_TAG_AUTO_APPLY`, default off) to `Config`, `load_config`,
  `install/S66filamenthub-plugin` and `tests/conftest.py`. The existing drift test in
  `tests/test_config.py` must fail until S66 matches.

### Task 1.4 `tag_observe.py`: one shape for every reader

File: `src/filamenthub_plugin/tag_observe.py`, tests `tests/test_tag_observe.py`.

```python
@dataclass(frozen=True)
class SlotObservation:
    ace: int
    slot: int
    occupied: bool
    rfid: int
    source: str | None                 # decay71: "override" | "rfid" | "derived" | "empty" | None
    uid: str | None
    uid_origin: Literal["slot_uid", "sku_stub", "none"]
    code: TagCode
    tag_format: str
    decoded: dict | None               # {"material","color","brand","subtype"} from rfid_data
    head: int | None                   # toolhead currently fed from this slot
    unit_firmware: str
    unit_tunnel: bool                  # caps.gen1_tunnel

def observe_slots(state: dict) -> list[SlotObservation]: ...
def observe_feeder(filament_detect: dict) -> list[dict]: ...   # phase 2 uses this
```

Input is decay71 `/api/plugin-api/state`: `aces[].slots[]` keys `idx`, `state`, `rfid`, `uid`,
`tag_format`, `rfid_data`, `source`; `toolheads[]` keys `idx`, `ace`, `slot`; `aces[].firmware`,
`aces[].caps.gen1_tunnel` [live shape].
UID precedence: `slot.uid` (decay71's own, BCC-checked), else `classify_sku(rfid_data.sku)` of kind
`uid`.
- Tests: each fixture of task 0.1 maps to the expected observation; an override slot still yields
  the tag from `rfid_data`; `head` is set from `toolheads`.
- Known-bad: `aces: null`, a slot without `idx`, `rfid_data: "x"`, `uid: "88042252"` (must give
  `uid None` and keep the raw value out of matching).

### Task 1.5 `tag_resolve.py`

```python
@dataclass(frozen=True)
class Resolution:
    status: Literal["linked", "unknown_tag", "ambiguous_spools", "spool_ref",
                    "product_only", "no_tag"]
    spool_id: int | None
    candidates: tuple[int, ...]
    reason: str

def resolve(obs: SlotObservation, spools: list[dict], code_hints: dict) -> Resolution: ...
```

- `uid` in exactly one spool -> `linked`; in none -> `unknown_tag`; in several -> `ambiguous_spools`.
- `spool_ref` -> the FilamentHub spool with that id if it exists, status `spool_ref`.
- `product` or `format_name` -> candidates from `code_hints` filtered by decoded colour; status
  `product_only` whatever the count.
- Known-bad: a `spool_ref` naming an archived or missing spool resolves to `unknown_tag`, never to a
  neighbouring id.

### Task 1.6 `tag_policy.py`: rules R1 to R12

```python
@dataclass(frozen=True)
class Proposal:
    ace: int
    slot: int
    action: Literal["none", "verified", "propose", "apply", "conflict",
                    "ambiguous", "unknown_tag"]
    spool_id: int | None
    uid: str | None
    payload: dict | None               # slot-override body from mapping.spool_to_override
    moved_from: tuple[int, int] | None
    by_product: bool
    reasons: tuple[str, ...]

def decide_all(observations: Sequence[SlotObservation],
               resolutions: Mapping[tuple[int, int], Resolution],
               overrides: Mapping[str, dict],
               desired: Mapping[str, dict],
               spools: Sequence[dict], *,
               fresh: Callable[[SlotObservation], bool],
               auto_apply: bool,
               materials_db: dict,
               dismissed: Mapping[str, str]) -> list[Proposal]: ...
```

Pure function, no I/O. One test per rule, named for the behaviour, plus these known-bad cases that
must **not** produce `apply`:

| Test | Input | Expected |
|---|---|---|
| `refuses_to_overwrite_manual_label` | slot has override PLA/eSun/red set in decay71's picker; tag resolves to PETG black spool; `auto_apply=True` | `conflict`, payload present, nothing applied |
| `same_uid_in_pair_is_ambiguous` | fixture `state_pair_borrowed` | both `ambiguous` |
| `head_loaded_slot_never_auto_applies` | linked, no override, slot feeds T0, `auto_apply=True` | `propose` |
| `stale_tunnel_read_is_proposal_only` | `fresh` returns False | `propose`, reason "last known" |
| `unknown_tag_never_labels` | `unknown_tag` with decoded PLA white | `unknown_tag`, `payload None` |
| `product_match_is_never_verified` | Bambu code, one enrolled candidate, label equal | `propose` with `by_product=True`, not `verified` |
| `moved_spool_with_old_slot_occupied` | spool recorded at 0/1, now read at 1/2, 0/1 still occupied, no UID there | `ambiguous` |
| `moved_spool_with_old_slot_empty` | same, 0/1 empty | `propose` with `moved_from=(0, 1)` |
| `partial_cascade_is_not_identity` | `uid` raw `88042252` | `none` |
| `dismissed_is_quiet` | key `0_1` dismissed for this UID | `none`; a different UID on the slot proposes again |

### Task 1.7 Endpoints

File: `src/filamenthub_plugin/app.py` (keep handlers thin; move tag routes to
`src/filamenthub_plugin/tag_routes.py` with `def register(app, cfg) -> None` to keep `app.py`
under 400 lines). Tests `tests/test_tag_routes.py`.

| Route | Request | Response | Errors |
|---|---|---|---|
| `GET /tags/slots` | none | `{"slots": [{"ace", "slot", "observation": {...}, "resolution": {...}, "proposal": {...}}], "observed_ok": bool, "auto_apply": bool}` | decay71 down: `observed_ok: false`, empty proposals, 200 |
| `GET /tags/lookup?uid=` | uid in any accepted form | `{"uid", "status", "spool": {...} \| null, "candidates": [...]}` | 400 invalid UID; 502 FilamentHub down |
| `POST /tags/link` | `{"uid": str, "spool_id": int, "force": false}` | `{"ok": true, "uid", "spool_id", "cleared_from": []}` | 400 invalid UID; 404 spool; **409** UID already on another spool unless `force` (then that spool's `card_uid` is cleared first); 502 |
| `POST /tags/apply` | `{"ace": int, "slot": int, "spool_id": int, "expect_uid": str \| null, "confirm_head": false}` | same body as `/assign` plus `"moved_from"` | **409** if the slot's current observation no longer shows `expect_uid`; **409** if the slot feeds a head and `confirm_head` is false; **409** if a differing label exists and the request has no `"replace_label": true` |
| `POST /tags/dismiss` | `{"ace", "slot", "uid"}` | `{"ok": true}` | 400 |
| `POST /tags/sighting` | `{"uid", "route": "phone", "ndef": [...] \| null}` | `{"ok": true, "lookup": {...}}` | 400 |

`/tags/apply` re-reads state and re-runs `decide_all` server-side; it never trusts the browser's
copy. It reuses `_assign_spool` and `_record_desired`, adding `tag_uid` and `origin: "tag"` to the
desired entry. Existing entries written by `/assign` get `origin: "manual"` from now on; an entry
without `origin` is treated as manual.

Known-bad route tests: apply with a stale `expect_uid` -> 409 and **no** call to
`/api/slot-override` (assert with respx `called is False`); link of a UID owned by another spool
without `force` -> 409 and no PATCH.

### Task 1.8 UI

Files: `static/index.html`, `static/app.js`, `static/style.css`, `tests/test_static.py`.

- Slot cards gain a tag line: UID (shortened), state chip from the proposal action, and one button
  that matches it (`Apply`, `Link…`, `Review`, `Dismiss`).
- A "Find by tag" field: paste or type a UID, or press Scan (Web NFC, Chrome on Android, must be the
  top-level page: the tab offers "open in new window", because Web NFC is unavailable inside an
  iframe [inference from the Web NFC specification; verify on the phone]).
- A conflict dialog shows the current label and the tag's spool side by side. No default button.
- Run the project's `design-review` skill and a Playwright pass at 1280x900 and 390x844 before
  calling it done. Screenshots into `docs/screenshots/`.

### Phase 1 definition of done

- All new tests green; total coverage of the new modules at least 80 percent.
- Every guard above was run once against its known-bad input and seen to fail before the
  implementation existed.
- Deployed with the existing runbook while no print is active; `GET /tags/slots` on the rig returns
  valid JSON with every proposal `none` (stock units report no tags).
- Manual check: link a UID read by a phone to a test spool, look it up, apply it to an **empty-head**
  slot, clear it again. Slot label and FilamentHub location both verified by GET.
- README section "Tags" written; CLAUDE.md test count updated from the real `pytest` output.

---

## 7b. Phase 2: decoder and feeder station (no flash)

### Task 2.1 Vendor the format decoder

- Copy from MultiAcePro `e3069ba`: `multiace/klipper/extras/ace_tag_formats.py` to
  `src/filamenthub_plugin/vendor/tagformats/ace_tag_formats.py`, `multiace/tag_formats/*.json` and
  `data/` to `src/filamenthub_plugin/vendor/tagformats/formats/`.
- Add `vendor/tagformats/PROVENANCE.md`: repo, commit, GPL-3.0, file hashes, "unmodified". TigerTag
  tables are CC0 per their NOTICE [claim]; quote that line.
- Durable reason for vendoring instead of depending on it: the project is days old, one author, no
  releases policy; a pinned copy cannot change under us. *Re-check:* when it reports gen-1 hardware
  tests or has three months of answered issues.
- Test fixtures: `tests/fixtures/tag_dumps.json` (from suchmememanyskill/OpenRFID `302f63e`,
  GPL-3.0, via MultiAcePro `tests/reader/`), `bambu_tag_dump.json`, `anycubic_ntag_dump.json`
  (Simon-CR, MIT). Attribution in `tests/fixtures/README.md`.

### Task 2.2 `tag_decode.py`

```python
def decode_user_memory(user: bytes, uid: str | None) -> dict | None: ...
def decode_ndef_records(records: Sequence[dict], uid: str | None) -> dict | None: ...
def pages_needed(first16: bytes, cc: bytes) -> int: ...    # used by the phase-4 patch tests
```

Output keys (subset of the vendored `OUTPUT_NAMES`): `format`, `material`, `subtype`, `brand`,
`color`, `min_temp`, `max_temp`, `spool_id`.
`decode_ndef_records` rebuilds an NDEF TLV from Web NFC records and calls the same decoder.

Tests, in evidence order:

| Format | Fixture | Must decode | Known-bad |
|---|---|---|---|
| OpenSpool | real dump | material PLA, colour magenta | JSON truncated at 144 bytes -> `None`, never partial |
| Anycubic | real dump | material, colour, sku | first two bytes not `7B 00` -> not Anycubic |
| TigerTag | real dump | material PETG, brand via table | product id not in table -> brand empty, not a guess |
| Elegoo | real dump | material PLA, colour red | marker `36EEEEEEEE` absent -> `None` |
| OpenTag3D | real dump | material PLA | version word outside all ranges -> `None` |
| SpoolEase | real dump | format `spoolease` | URI host differs -> falls through to `None` |
| QIDI | block dump | via `decode_mifare` only; **documented as unreachable on gen-1** | n/a |
| Bambu | block dump | not decoded by us; test asserts the plugin never claims a Bambu UID from ACE data | n/a |

`pages_needed`: NDEF TLV with length L -> `ceil((2 + L + 1) / 4)` pages, capped at the size the
capability container declares (`cc[2] * 8` bytes); no NDEF TLV -> 44 pages (176 bytes, the longest
raw-format dump we hold, Anycubic at 174). Known-bad: `cc` not starting `E1` -> 0.

### Task 2.3 Feeder-reader scan station (only if task 0.3 passed)

- `GET /tags/scan`: reads Moonraker `printer/objects/query?filament_detect`, returns per channel
  `{"channel", "uid", "card_type", "event_age_s", "parsed": {...} | null, "lookup": {...}}`.
- "New since" is judged by `CARD_EVENT_TIME` increasing, not by content.
- No gcode is sent. If task 0.3 showed a read needs `FILAMENT_DT_UPDATE`, that button is added
  behind the same idle-print guard as section 8's reads, and only for a channel whose head is empty.
- Known-bad: `CARD_UID: 0` (the idle value [live]) -> `uid None`, not `"00"`.

### Phase 2 definition of done

Decoder tests green against every real dump; phone Web NFC scan of an OpenSpool sticker shows
material and colour in the "New tag" card; feeder station either working with a recorded
before/after diff showing no head identity change, or explicitly dropped in this file.

---

## 8. Gate G1 and the flash runbook

### 8.1 What the flash buys, weighed

| Benefit | Needs flash? |
|---|---|
| Link a tagged spool to its roll and label the slot | no (phone or feeder at enrolment, then pick the slot) |
| The **ACE itself** notices which spool went into which slot | **yes** |
| Material and colour straight from Bambu, TigerTag, OpenSpool, Anycubic tags on insert | yes |
| Detect a swapped spool behind an unchanged label | yes |

The flash is worth it only once spools carry tags. Today most do not [review 2026-12-25].
Phase 5's sticker decision and this gate belong together.

### 8.2 The image

| Item | Value | Verified how |
|---|---|---|
| File | `ACE_V1.3.863_tunnel_ops.bin` in Godless50/ACE-PRO-v1.-NFC-UID at commit `ec8f37b` | downloaded 2026-12-25, hashed locally |
| Size | 114632 bytes | [source] matches decay71 `KNOWN_FIRMWARE["1.3.871-tunnel"]` |
| md5 | `219df3df77f7c7e1e15a79d580a2379e` | hashed locally; equals decay71's gate value |
| sha256 | `4cef4bcb4b1902bd3ad7078e76e9cb697eb7efc2b66f724ac746ed2bbb966394` | hashed locally |
| Reports as | `CV1.3.871` | [claim] |
| Rollback file | `ACE_V1.3.863_stock.bin` (same repo) = OpenCubic `originalFirmware/ACE_V1.3.863_20250518.bin`, 105652 bytes, md5 `dcd04589dcadd5b4feab66d33e772531`, sha256 `3f3676ba357749b3d0367922cb7f6b0dedc9b3d104c1c29e719ac3e563f5eb63` | hashed locally; equals decay71's `1.3.863-stock` entry |
| Built from | OpenCubic CFW v1.1.1 `ACE_V1.3.863_20260716.bin` (sha256 `95e0b6dd…9b4048`, equal to the OpenCubic v1.0.2 release asset digest) + 4-byte hook + stubs. The stub source is in the repo and "rebuilds byte-for-byte" | digest compared via GitHub API; rebuild claim not reproduced |

**Licence. We must not redistribute either file.**
- The repo's GPL-3.0 covers the stub sources, flasher and docs only. Its `NOTICE.md` says the images
  are third-party: Anycubic's vendor firmware and OpenCubic's CFW, which publishes no licence and
  keeps its source private [source: both READMEs].
- decay71's `ace1_flash.py` header calls the repo GPL-3.0 while `GEN1_FLASH.md` says "no licence
  claims". The NOTICE is the accurate one.
- Rule for this repo: hashes only. The `.bin` files live outside git; add `ops/gen1_fw/*.bin` to
  `.gitignore` and a `ops/gen1_fw/README.md` with the two download URLs and hashes.

**Not the newest OpenCubic.** OpenCubic v1.0.3 (CFW v1.1.2, 2026-11-15) reports `OS-<spool_id>` or
`OS-<UID>` for OpenSpool tags, which would give per-roll identity on insert with no tunnel read. It
has no tunnel, no UID for unrecognised tags, and is not in decay71's allowlist, so the firmware card
refuses it. *Re-check:* Godless50 rebases on v1.1.2, or decay71 adds the entry. `classify_sku`
already understands both `OS-` forms.

**Do V1.3.863 units qualify?** The author's own unit was on `V1.3.863` and the base is built on
stock 1.3.863 [claim]; decay71's bench note is `V1.3.856 -> CV1.3.871` and back, one unit
[source: `tested` fields]. Nobody reports bootloader versions other than `V1.0.1`; ours are unknown
until the dry run prints them.

### 8.3 The `S60klipper restart` claim

**Update 2026-12-25 [live]: the script was read on the rig (PAXX `2.0.0-paxx12-23`).** It has no ACE
step. Its pre-start check is `/home/lava/bin/systemUpgrade.sh check-restore`, which has no
reference to `ttyACM` or an ACE; its one hook, `10-spoollink.sh`, only manages a config symlink. So
no source we have read supports the claim. Not exercised on a flashed unit: runbook step 9 stays.
*Re-check:* after a PAXX update.

**Claim:** `/etc/init.d/S60klipper start|restart` runs the printer's update check and re-flashes
stock ACE firmware over a modified image, wiping `/tmp` (Godless50 `REPORT-EN.md` section 6,
repeated in decay71 `GEN1_FLASH.md`, `ace1_flash.py` and three i18n files).

**Could not be verified in source.** What source does show:

- decay71 contains no code that flashes an ACE at Klipper start. Every occurrence of the string is
  the warning text [source: `git grep S60klipper v2.00`].
- decay71's own updater restarts Klipper with exactly that command
  [source: `tools/multiace_update.sh` restart loop]. If the claim held generally, every decay71
  update would silently undo the flash.
- The stock script is not in any tree we hold. PAXX only patches a hook loop into it
  [source: `01-system-utils/patches/01-add-service-hooks.patch`]. Stock U1 firmware ships no
  Anycubic ACE support, so a stock step that knows an ACE image is unlikely [inference].
- The report's own observation includes "`/tmp` was wiped", which a Klipper restart alone does not
  explain [inference]. An image that never committed would look the same: the bootloader silently
  refuses an oversized or bad-CRC image and the unit stays on the old firmware [claim, tunnel report
  section 2].

**Workable answer.**

1. Task 0.2 reads the script. That is the source check.
2. Runbook step 9 tests it directly on the first flashed unit, idle: run our normal reload, then read
   `aces[n].firmware`. If it reverts, nothing is lost (stock is where we started) and we know.
3. If it does revert: our reload for Python changes becomes "stop klippy and start it the way the
   script does, without the script's pre-start step", taken from the text captured in task 0.2.
   `FIRMWARE_RESTART` is not a substitute: it keeps the imported Python modules (project memory,
   verified 2026-05-27).
4. Either way, phase 3 adds a **firmware drift alarm** (task 3.3), so a silent revert is seen within
   one poll instead of at the next failed tag read.

### 8.4 Brick risk and recovery

| Risk | Assessment | Evidence |
|---|---|---|
| Bootloader overwritten | No. The image is staged at `0x08024000` and committed by the bootloader | [claim] OpenCubic how-to-flash, decay71 `GEN1_FLASH.md`; staging address [source] `ace1_flash.py` |
| Wrong or corrupt image | Refused before any byte is sent: size, CRC-16 and md5 must match the allowlist entry | [source] `check_known` |
| Interrupted write | Unit stays in or falls back to update mode; re-flash the stock entry | [claim] |
| Unit does not come back | Last resort is SWD with a GD-Link on the GD32F303. Needs opening the unit | [claim] OpenCubic |
| Reported gen-1 bricks | None found. Godless50: one issue, a recognition question. OpenCubic: thirteen issue titles read, five threads read; the one flash failure is an ACE 2 on a different printer | [source] trackers, 2026-12-25. Titles were read, not every thread |
| Behaviour change in the feed path | Unknown. The CFW is a closed binary; its notes list only NFC changes and RX gain | [claim]. This is why unit 1 runs a print week before unit 2 |
| Slot bindings reset by the flash | Yes, inside the ACE. We keep none there | [claim] report section 8 |

Sample size is the weak point: one bench unit in decay71's notes, one in Godless50's. Treat this as
"mechanism sound, field evidence thin".

### 8.5 Runbook (unit 1 only; every step needs the user's go-ahead on the day)

Preconditions, all checked by GET before starting:

- `print_stats.state` is `standby`, `complete` or `cancelled`. No job queued.
- No dry cycle running on the unit (`dryer_status.status == "stop"`).
- **No head is loaded from the unit being flashed.** Unload them first. Choose the unit that makes
  this cheapest.
- Both `.bin` files on the workstation with sha256 verified against 8.2.
- A backup of `ace_vars.cfg` and `slot_overrides.json` taken.
- Mains stable; nobody inserts or pulls a spool for the next fifteen minutes.

| # | Step | Expected | Stop if |
|---|---|---|---|
| 1 | Config tab, firmware card, select the unit (it lists as gen-1) | allowlist shows `CV1.3.871` and `1.3.863 - stock` | the card offers ACE 2 fields: wrong unit selected |
| 2 | Upload the **stock** image, run **dry run** | `connected: true`, `current: V1.3.863`, `md5 dcd04589…`, `iap` block printed. Record `iap` and bootloader version here | no connection: stop, `ACE_FW_RESUME`, investigate USB first |
| 3 | Upload the tunnel image, run **dry run** | size 114632, CRC `0x1AC9`, md5 `219df3df…` | any mismatch: wrong file, stop |
| 4 | Flash the tunnel image | progress to 100 percent in about 20 s, "committing", then `new: CV1.3.871`, `verified: true`, `app_alive: true` | "iap_upgrade rejected": stop, unit is unchanged |
| 5 | If `verified` is false or `app_alive` is false | wait 60 s, GET `aces[n].firmware` | still absent: go to rollback R1 |
| 6 | GET `aces[n]`: `firmware: CV1.3.871`, `connected: true`, `caps.gen1_tunnel` true after the first read attempt | slots report as before | `status` stuck `busy`: power-cycle the ACE once (decay71's documented cure for a lost release) |
| 7 | Insert a tagged spool in an empty slot, partner slot empty | within the preload, slot shows `rfid: 2` | unit drops off USB: rollback R1 |
| 8 | Press Read once on that slot (phase 3 button, or `ACE_TAG_READ` typed by the user) | UID printed and equal to the phone's reading of the same tag | wrong UID or none after two tries with the tag facing the coil: record, continue to 9, decide at G2 |
| 9 | **S60klipper test:** run `/etc/init.d/S60klipper restart`, wait for ready, GET `aces[n].firmware` | still `CV1.3.871` | reverted to `V1.3.863`: record it, apply 8.3 item 3, re-flash only after that is in place |
| 10 | Load one head from the unit, print a small two-colour job with a cross-ACE toolchange | completes; no new `Raising exception` lines | feed or USB errors that the stock unit did not show: rollback R1 |

Rollback:

- **R1** Same card, entry `1.3.863 - stock`, same file as step 2, flash. Expect `new: V1.3.863`.
  decay71's bench note covers this direction [source].
- **R2** If the card cannot reach the unit: power-cycle the ACE, `ACE_FW_RELEASE` again, retry R1.
  The unit self-resets every few seconds while idle; the flasher's `prime()` waits for it [source].
- **R3** If nothing answers after R2: stop. Do not open the unit without the user. SWD is the
  remaining route.

**Gate G2 (unit 2):** one week of normal printing on unit 1 with no ACE-side regression, step 9
resolved either way, and tasks 3.1 to 3.3 live.

---

## 8b. Phase 3: consume what the flashed unit reports

### Task 3.1 Fixtures from the real flashed unit

Replace the synthetic `state_cfw_*.json` fixtures with captures from unit 1: untagged spool, blank
NTAG, OpenSpool tag, an Anycubic or Bambu tag if one is to hand, and the two-spools-on-one-antenna
case. Each capture answers one open question:

| Test id | Question | Recorded answer |
|---|---|---|
| T3.1 | Does an untagged spool still read `rfid: 1`? | |
| T3.2 | Does a blank NTAG arrive with a UID in `rfid_data.sku` or `uid` without a tunnel read? | |
| T3.3 | What does a 4-byte card put in that field? | |
| T3.4 | Does the partner slot borrow the UID? | |

If T3.2 is "no", UIDs come from the Read button only and R7(a) never fires for UID-only tags. The
policy engine needs no change; the UI text does.

### Task 3.2 Read button: `POST /tags/read`

- Request `{"ace": int, "slot": int}`. Response `{"ok": bool, "uid": str | null, "format": str,
  "msg": str, "seq": int}`.
- Guards, all server-side, each with a test that feeds the refusing state and asserts **no** gcode
  POST: print state not idle; unit `caps.gen1_tunnel` false; any slot of the unit `preload` or
  `shifting`; `swap_in_progress`; another read running (`tag_op.busy`); slot empty.
- Action: `ACE_TAG_READ ACE=<a> SLOT=<s>` through decay71 `POST /api/plugin-api/gcode`, then poll
  `ace.tag_op` until `seq` advances (timeout 200 s: decay71 queues up to 180 s behind another read).
- Never sends `PAGE=`: a non-zero page overwrites the stored UID (1.4).
- The plugin marks the resulting UID as fresh for R7(b) with the time it started the read.
- UI: the button says how long it takes and that the unit's lamps will blink.

### Task 3.3 Firmware drift alarm

- `tag_store` gains `"expected_fw": {"<unit_key-hash>": "CV1.3.871"}`, set when a unit is first seen
  on a community build.
- `GET /tags/slots` adds `"fw_drift": [{"ace", "expected", "actual"}]`; the tab shows a red banner.
- `ops/decay71_overlay/decay71_check.sh` prints the same comparison.
- Known-bad: expected `CV1.3.871`, actual `V1.3.863` -> banner; actual empty while the unit is
  disconnected -> no banner (absence proves nothing).

### Phase 3 definition of done

Table in 3.1 filled from real captures; Read button verified on hardware against a phone reading of
the same tag; every refusal guard seen refusing; drift alarm demonstrated by editing `expected_fw`
by hand; one cross-ACE print completed afterwards.

---

## 8c. Phase 4: every NTAG format from the ACE (one overlay patch)

### Task 4.1 `ops/decay71_overlay/gen1_userdata_patch.py`

Targets on the printer: `klippy/extras/ace_gen1_tunnel.py` and `klippy/extras/ace.py`.
Contract as the existing patches: `gen1_userdata_patch.py <file> [--check]`, states
`unpatched | patched | unknown`, marker comment `# multiace-overlay: gen1-userdata`, refuses on
`unknown`, tests in `test_gen1_userdata_patch.py` with v2.00 files in `testdata/`.

Edits (three anchors):

1. `ace_gen1_tunnel.read_openspool`: keep the bytes (`self.userdata = bytes(data)`), and read until
   `pages_needed(first16, cc)` instead of the fixed page 39, hard cap 64 pages. The first hunk is
   what MultiAcePro already carries [source: its diff against v2.01.1]; the window change is ours.
2. `ace_gen1_tunnel._read_slot`: add `'userdata': bytes` to the result when all pages were read.
3. `ace.py` `_gen1_tunnel_store` and `_gen1_tunnel_status`: carry `userdata` as an upper-case hex
   string, at most 512 characters, into `tag_tunnel.reads[slot]`. Not persisted to save_variables.

Safety properties, each a test:
- Status keys stay strings (the PAXX orjson rule, project memory).
- A read that ends early leaves `userdata` empty, never partial (known-bad: 3 of 5 chunks).
- A stock unit still sends no tunnel traffic (decay71's own self-check `tests/gen1_tag_tunnel_selfcheck.py`
  must pass against the patched files).
- `--check` against v2.01.1 and MultiAcePro files reports a definite state, not a crash.

Cost to state in the UI: each extra 16 bytes is about 7 s. A 243-byte OpenTag3D tag is about 16
transceives, close to two minutes.

Deploy: needs a Klipper process restart (section 8.3 decides how), idle printer only.

### Task 4.2 Plugin reads `tag_tunnel`

- New `MoonrakerClient.get_ace()` (GET `printer/objects/query?ace`), used only when a unit has
  `gen1_tunnel`. `observe_slots` gains `userdata_hex`; `decode_user_memory` fills `decoded`.
- Known-bad: odd-length hex, non-hex, and a `userdata` whose `uid` differs from the slot's current
  UID are all ignored.

Definition of done: a real TigerTag or OpenSpool sticker read on the ACE shows decoded material and
colour in the "New tag" card; patch `--check` reports `patched`; overlay README updated with the
md5 of both files before and after.

---

## 8d. Phase 5: our own stickers

| Option | On insert, flashed ACE | Per-roll identity | Effort per spool |
|---|---|---|---|
| **Blank NTAG213 sticker, linked by UID** | UID automatically if T3.2 is "yes", else one Read press | yes | stick, scan once with phone or Read, pick spool |
| OpenSpool written by phone | material and colour automatically; per-roll link needs a Read press on this image (`sku` is the constant `OPENSPOOL`) | yes, after the read | write with app, stick |
| OpenSpool with `spool_id` | as above; becomes automatic only on an image based on OpenCubic v1.1.2 | yes | same |

Recommendation: decide after T3.2. If blank stickers self-identify, they are the least work and
cannot go stale, because FilamentHub holds the data. Writing OpenSpool adds offline readability
(feeder reader, other printers, a lost database).

- Task 5.1 `GET /tags/payload?spool_id=` -> OpenSpool JSON `{"protocol": "openspool", "version":
  "1.0", "type", "color_hex", "brand", "min_temp", "max_temp", "spool_id"}` built from the
  FilamentHub spool. Test: `color_hex` has no `#`; temperatures are strings, as the spec and
  OpenCubic's parser expect [claim, OpenCubic v1.0.2 notes]; `spool_id` is the FilamentHub id.
- Task 5.2 `static/write.html`: a top-level page with one button that writes that payload as an
  NDEF `application/json` record via Web NFC, then reads the tag back and posts the UID to
  `/tags/link`. Known-bad: a tag that already holds a different `spool_id` asks before overwriting.
- Task 5.3 Sticker guidance in the plugin README: NTAG215 for OpenSpool (OpenCubic reads up to the
  NTAG215 range), flange position, and **one tagged spool per antenna pair while reading**
  (slots 1 and 2, or 3 and 4, in the UI's numbering).
- Optional bench experiment, not a task: NTAG write through the tunnel on a spare sticker, idle
  printer, to measure whether 1.6's inference holds.

---

## 8e. Phase 6: research only

- **MIFARE through the tunnel.** Prerequisites: T3.3 shows a usable 4-byte UID; a QIDI or Creality
  tag on the bench; a new host routine that authenticates without the op-1 `TxModeReg` write
  (section 1.5). Stop at the first sign that the Crypto1 session does not survive the stalls.
- **Upstream asks, each needs the user to decide to post:** OpenCubic #11 (per-slot `uid` field on
  ACE 1); Godless50 (an op returning the UID buffer, or a rebase on CFW v1.1.2); decay71 (add a
  v1.1.2-based entry to the gen-1 allowlist).

---

## 9. Interfaces

### 9.1 To the gen-1 watch design (`2026-12-26-gen1-ace-watch-design.md`)

| We provide | Shape | They use it for |
|---|---|---|
| Per-slot tag state | `GET /tags/slots` -> `proposal.action`, `observation.uid`, `resolution.spool_id` | suppress "untagged stale label" flags when action is `verified`; raise them when `conflict` |
| Desired entry fields | `origin: "manual" \| "tag"`, `tag_uid` in `desired.json` | tell a hand-set label from a tag-backed one |
| Decoder | `tag_decode.decode_user_memory` | none planned; the filament library is theirs |

| We need from them | Why |
|---|---|
| Their spool-ended event, if it clears a label | R8 treats "old slot empty" as evidence of a move; an ended spool is not a moved one |
| No second writer of `/api/slot-override` without going through `tag_policy` | two writers would break R4 |

We do not build: spool-ended detection, stale flags for untagged spools, the filament library.

### 9.2 To FilamentHub (other repo: changes go through a GitHub issue there)

- We read and write `extra.card_uid` on spools, the field FilamentHub's watcher already binds by
  [source: FilamentHub `CLAUDE.md`, `docs/WATCHER.md` at `4971bf6`]. Same encoding as the plugin's
  existing virtual-tag writes.
- decay71 and SpoolLink use a different field, `extra.card_uids` (plural). We do not write it.
  *Re-check:* if FilamentHub adopts the plural field, change `spoolman.py` only.
- Tag recycling (a UID moving to a new spool record) stays FilamentHub's flow. Our `force` link
  clears the old claim and nothing else.

---

## 10. Decisions that need the user

1. **Flash at all, and which unit first.** Section 8.1 and 8.5. Recommended: decide after phase 2,
   together with decision 3.
2. **Auto-apply or propose-only.** Default in this plan: propose-only (`FILAMENTHUB_TAG_AUTO_APPLY=0`).
3. **Sticker strategy.** Blank UID-only versus written OpenSpool (phase 5 table).
4. **SSH read of `S60klipper`** (task 0.2) and ten minutes at the printer for task 0.3.
5. **Upstream posts** (phase 6): which, if any.

## 11. Not verified

- Nothing was run on the printer except HTTP GETs. No tag was read, no gcode sent, no image flashed.
- No downloaded code was executed; images were hashed only.
- UID-in-`sku` for unrecognised tags on gen-1 (T3.2), the 4-byte form (T3.3), and the 7-second stall
  figure are other projects' statements.
- The `S60klipper` re-flash claim (8.3).
- Route F in ACE multi mode (task 0.3).
- Web NFC inside the plugin's page, and its behaviour behind the access proxy.
- OpenCubic and Godless50 issue threads: all titles, five threads read in full.
- The rebuild-byte-for-byte claim for the tunnel image.
