# License: GPL-3.0
"""Turn decay71 ``/api/state`` into one tag observation per ACE slot."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .tag_uid import NO_CODE, TagCode, classify_sku, is_partial_cascade, normalize_uid

# ACE slot ``rfid``: 0 empty, 1 spool without a recognised tag, 2 tag read,
# 3 read in progress. Only 2 is an identity (decay71 main.py, ace.py).
RFID_READ = 2


@dataclass(frozen=True)
class SlotObservation:
    ace: int
    slot: int
    occupied: bool
    rfid: int
    uid: str | None
    uid_origin: Literal["slot_uid", "sku_stub", "none"]
    partial: bool                      # a cut-off 7-byte UID: not an identity
    code: TagCode
    tag_format: str
    decoded: dict | None               # what the tag said, even under an override
    head: int | None                   # toolhead fed from this slot

    @property
    def fresh(self) -> bool:
        """The ACE reports the tag now, not a value kept from an earlier read."""
        return self.rfid == RFID_READ

    @property
    def tag_key(self) -> str | None:
        """What identifies this tag for "don't ask again"."""
        return self.uid or self.code.value or None


def _dicts(value: object) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _is_index(value: object) -> bool:
    return type(value) is int and value >= 0


def _observe_slot(ace: int, raw: dict, heads: dict) -> SlotObservation:
    slot = raw["idx"]
    occupied = raw.get("state") != "empty"
    rfid = raw.get("rfid") if type(raw.get("rfid")) is int else 0
    decoded = raw.get("rfid_data") if isinstance(raw.get("rfid_data"), dict) else None
    code, uid, origin = NO_CODE, None, "none"
    if occupied:
        uid = normalize_uid(raw.get("uid"))
        origin = "slot_uid" if uid else "none"
        # The slot's own ``sku`` can be copied from the print job; only
        # ``rfid_data`` is what a tag said.
        if rfid == RFID_READ and decoded:
            code = classify_sku(decoded.get("sku"))
            if uid is None and code.kind == "uid":
                uid, origin = code.value, "sku_stub"
    partial = uid is not None and is_partial_cascade(uid)
    return SlotObservation(
        ace=ace, slot=slot, occupied=occupied, rfid=rfid,
        uid=None if partial else uid, uid_origin="none" if partial else origin,
        partial=partial, code=code, tag_format=str(raw.get("tag_format") or ""),
        decoded=decoded if occupied else None, head=heads.get((ace, slot)))


def observe_slots(state: object) -> list[SlotObservation]:
    if not isinstance(state, dict):
        return []
    heads = {(t.get("ace"), t.get("slot")): t["idx"]
             for t in _dicts(state.get("toolheads")) if _is_index(t.get("idx"))}
    return [_observe_slot(unit["idx"], raw, heads)
            for unit in _dicts(state.get("aces")) if _is_index(unit.get("idx"))
            for raw in _dicts(unit.get("slots")) if _is_index(raw.get("idx"))]
