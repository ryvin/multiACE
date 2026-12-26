# License: GPL-3.0
"""Which FilamentHub spool is this tag?"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from .mapping import normalize_color
from .tag_observe import SlotObservation
from .tag_uid import uids_match

Status = Literal["linked", "unknown_tag", "ambiguous_spools", "spool_ref",
                 "product_only", "no_tag"]


@dataclass(frozen=True)
class Resolution:
    status: Status
    spool_id: int | None = None
    candidates: tuple[int, ...] = ()


def spools_with_uid(uid: str, spools: Sequence[dict]) -> list[dict]:
    return [s for s in spools if s.get("card_uid") and uids_match(uid, s["card_uid"])]


def resolve_uid(uid: str, spools: Sequence[dict]) -> Resolution:
    ids = tuple(s["spool_id"] for s in spools_with_uid(uid, spools))
    if len(ids) > 1:
        return Resolution("ambiguous_spools", candidates=ids)
    return Resolution("linked", ids[0], ids) if ids else Resolution("unknown_tag")


def _resolve_product(obs: SlotObservation, spools: Sequence[dict],
                     code_hints: Mapping[str, list]) -> Resolution:
    """A product code names a kind of filament, not one roll: offer the spools
    it was used for before, narrowed by the colour on the tag."""
    known = code_hints.get(obs.code.value) or []
    colour = normalize_color((obs.decoded or {}).get("color")).upper()
    ids = tuple(s["spool_id"] for s in spools if s["spool_id"] in known
                and (not colour or normalize_color(s.get("color")).upper() == colour))
    return Resolution("product_only", ids[0] if len(ids) == 1 else None, ids)


def resolve(obs: SlotObservation, spools: Sequence[dict],
            code_hints: Mapping[str, list]) -> Resolution:
    if obs.uid:
        return resolve_uid(obs.uid, spools)
    if obs.code.kind == "spool_ref":
        hit = next((s for s in spools if str(s["spool_id"]) == obs.code.value), None)
        return (Resolution("spool_ref", hit["spool_id"], (hit["spool_id"],)) if hit
                else Resolution("unknown_tag"))
    if obs.code.kind in ("product", "format_name"):
        return _resolve_product(obs, spools, code_hints)
    return Resolution("no_tag")
