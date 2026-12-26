# Removable NFC tag holder for spools

![Holder: a springy ring for the hub hole and a flat arm with a round tag pocket](preview.png)

A springy ring sits in the spool's hub hole and a flat arm holds a 25 mm NFC sticker against the
side of the spool. When the spool is finished, pinch the two ears, pull the holder out and put it on
the next spool. No glue on the spool. Nothing goes over the rim, because the ACE turns spools on
rollers there.

**Status: designed and mesh-checked, not printed or tried in an ACE yet.** Two things are unknown,
and no source we found states them:

- **How far from the centre the ACE's reader looks.** The tag sits at 62 mm, a guess. If you have a
  spool whose tag the ACE already reads, measure hub centre to tag centre and use that. A phone does
  not care where the tag is.
- **How much room there is beside a spool.** The holder adds 1.6 mm per side. Turn the first one by
  hand in the slot, a full turn with the neighbour slot loaded, before letting the ACE feed.

## Print

1. Measure the hub hole of your spool and pick the file whose range contains it:
   `hub50-53`, `hub53-56`, `hub56-59` or `hub72-75`.
2. PETG (PLA relaxes and the ring goes loose). 0.2 mm layers, 4 walls, no supports, as oriented:
   flat face on the bed. 11 to 14 g.
3. Print one and try the fit before printing more.

Other sizes: open `spool_tag_holder.scad` in OpenSCAD and set `bore_min`, `bore_max` (up to 4 mm
apart) and `tag_radius`. `python build.py 70` re-exports every size with the tag at 70 mm.

## Use

1. Press an NTAG215 sticker, 25 mm round, into the pocket. The sticker faces the spool.
2. Press the ring into the hub hole until the arm lies flat.
3. In the FilamentHub tab: **Find by tag**, scan it, choose the spool.
4. Spool finished: move the holder to the next spool, scan it again and press **This tag is on a
   different spool now**.

**One holder per spool is enough for phone scanning.** For reading by the ACE you will want one on
each side: its readers sit in the dividers between slots 1 and 2 and between slots 3 and 4, so half
the slots see the left side and half the right.

**What the ACE itself will read.** Stock gen-1 firmware reads Anycubic's own tag format only. It ignores
blank stickers and the OpenSpool tags FilamentHub writes. Do not rewrite an OpenSpool tag in Anycubic's
format to get around that: both formats use the same memory on the tag, so the U1's readers and
FilamentHub would lose the data. Community ACE firmware reads OpenSpool. FilamentHub stores one tag ID
per spool, so with two holders link only one of them.

When a holder moves to another spool, write the new spool's data to the tag in FilamentHub as well.
Otherwise a reader that uses the data, not the ID, still sees the old filament.

## Sources

- One sticker per side, reader position, phone writing: [Hoffman Engineering](https://www.hoffman.engineering/blog/how-to-write-anycubic-ace-pro-rfid-tags-with-your-phone/)
- NTAG213 and NTAG215 tested: [DnG-Crafts/ACE-RFID](https://github.com/DnG-Crafts/ACE-RFID)

The design is original (GPL-3.0). Existing clips for [Sunlu](https://www.printables.com/model/1336620-reusable-nfc-tag-clip-for-sunlu-filament-spools-an)
and [Elegoo](https://www.printables.com/model/1376279-elegoo-nfc-tag-clip-for-acepro) spools may fit those brands better.
