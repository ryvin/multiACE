# License: GPL-3.0
"""What to suggest for a tag seen in a slot. Pure; writes nothing.

A slot label is copied into the head identity and quad replenish matches
backup spools on it, so a wrong label can feed the wrong filament. A tag
therefore only ever yields a suggestion that the user confirms. Rule numbers
refer to docs/superpowers/plans/2026-12-26-gen1-rfid-plan.md section 4.1.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from .mapping import normalize_color, spool_to_override
from .tag_observe import SlotObservation
from .tag_resolve import Resolution

Action = Literal["none", "verified", "propose", "conflict", "ambiguous", "unknown_tag"]


@dataclass(frozen=True)
class Proposal:
    ace: int
    slot: int
    action: Action
    reasons: tuple[str, ...] = ()
    spool_id: int | None = None
    candidates: tuple[int, ...] = ()
    uid: str | None = None
    payload: dict | None = None
    label: dict | None = None          # the slot's current hand-set label
    moved_from: tuple[int, int] | None = None
    by_product: bool = False
    head: int | None = None


def _identity(label: Mapping) -> tuple[str, str, str]:
    return (str(label.get("material") or "").strip().upper(),
            str(label.get("brand") or "").strip().upper(),
            normalize_color(label.get("color")).upper())


def labels_match(a: Mapping, b: Mapping) -> bool:
    """Same material, brand and colour. Sub-type is decoration."""
    return _identity(a) == _identity(b)


def _is_our_label(label: Mapping, entry: Mapping | None, obs: SlotObservation) -> bool:
    """True if this plugin wrote ``label`` for this very tag and nobody has
    changed it since."""
    return bool(entry and obs.uid and entry.get("tag_uid") == obs.uid
                and labels_match(label, entry))


def _old_place(spool: Mapping, obs: SlotObservation,
               seen: Mapping[tuple[int, int], SlotObservation]
               ) -> tuple[tuple[int, int] | None, bool]:
    """(where FilamentHub has the spool if elsewhere, is it plausibly gone from there)."""
    loc = spool.get("location")
    if not loc or (loc["ace"], loc["slot"]) == (obs.ace, obs.slot):
        return None, True
    place = (loc["ace"], loc["slot"])
    old = seen.get(place)
    gone = old is not None and (not old.occupied or (
        old.uid is not None and old.uid != obs.uid))
    return place, gone


def _decide(obs: SlotObservation, res: Resolution, *, label: dict | None,
            entry: dict | None, spools: Mapping[int, dict], shared: bool,
            seen: Mapping, materials_db: dict, dismissed: str | None) -> Proposal:
    def out(action: Action, *reasons: str, **extra) -> Proposal:
        return Proposal(obs.ace, obs.slot, action, reasons, uid=obs.uid,
                        head=obs.head, label=label, candidates=res.candidates,
                        by_product=res.status == "product_only", **extra)

    if obs.partial:                                                       # R12
        return out("none", "incomplete read")
    if not obs.occupied or res.status == "no_tag":                        # R1
        return out("none")
    if dismissed is not None and dismissed == obs.tag_key:
        return out("none", "dismissed")
    if shared:                                                            # R2
        return out("ambiguous", "The same tag is reported in two slots. Neighbouring "
                                "slots share an antenna, or one read is old.")
    if res.status == "ambiguous_spools":                                  # R11
        return out("ambiguous", "Two or more spools in FilamentHub claim this tag.")
    if res.status == "product_only" and len(res.candidates) > 1:          # R10
        return out("ambiguous", "The tag names a product, and several spools match it.")
    if res.spool_id is None:                                              # R9
        return out("unknown_tag", "This tag is not linked to a spool yet.")

    spool = spools[res.spool_id]
    payload = spool_to_override(spool, obs.ace, obs.slot, materials_db=materials_db)
    moved_from, gone = _old_place(spool, obs, seen)                       # R8
    notes = [text for wanted, text in (
        (res.status == "product_only", "Matched by product, not by individual roll."),
        (not obs.fresh, "Last known tag; not confirmed by a new read."),   # R7
        (obs.head is not None, "This slot feeds a toolhead."),            # R3
    ) if wanted]
    result = {"spool_id": res.spool_id, "payload": payload, "moved_from": moved_from}
    same = label is not None and labels_match(label, payload)
    if label is not None and not same and not _is_our_label(label, entry, obs):  # R4
        return out("conflict", "The slot's label differs from the tag's spool.",
                   *notes, **result)
    if not gone:
        return out("ambiguous", "FilamentHub has this spool in another slot that "
                                "may still hold it.", *notes, **result)
    if same and moved_from is None and res.status == "linked" and obs.fresh:  # R5
        return out("verified", *notes, **result)
    return out("propose", *notes, **result)


def decide_all(observations: Sequence[SlotObservation],
               resolutions: Mapping[tuple[int, int], Resolution],
               overrides: Mapping[str, dict], desired: Mapping[str, dict],
               spools: Sequence[dict], *, materials_db: dict,
               dismissed: Mapping[str, str]) -> list[Proposal]:
    uses = Counter(o.uid for o in observations if o.uid)
    seen = {(o.ace, o.slot): o for o in observations}
    by_id = {s["spool_id"]: s for s in spools}
    return [_decide(o, resolutions[(o.ace, o.slot)],
                    label=overrides.get(f"{o.ace}_{o.slot}"),
                    entry=desired.get(f"{o.ace}_{o.slot}"),
                    spools=by_id, shared=bool(o.uid) and uses[o.uid] > 1, seen=seen,
                    materials_db=materials_db,
                    dismissed=dismissed.get(f"{o.ace}_{o.slot}"))
            for o in observations]
