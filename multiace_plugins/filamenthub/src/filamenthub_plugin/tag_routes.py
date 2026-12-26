# License: GPL-3.0
"""RFID tag endpoints: what each slot's tag suggests, find a spool by tag,
link a tag to a spool, apply a suggestion."""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .config import Config
from .desired_store import load_desired
from .multiace_client import MultiAceClient
from .spoolman import SpoolmanClient
from .tag_observe import SlotObservation, observe_slots
from .tag_policy import decide_all, labels_match
from .tag_resolve import resolve, resolve_uid, spools_with_uid
from .tag_store import load_tags, save_tags, with_code_hint, with_dismissal
from .tag_uid import display_uid, is_partial_cascade, normalize_uid

log = logging.getLogger("filamenthub.plugin")


class LinkReq(BaseModel):
    uid: str
    spool_id: int
    force: bool = False


class ApplyReq(BaseModel):
    ace: int = Field(ge=0)
    slot: int = Field(ge=0)
    spool_id: int
    # What the review step showed. Required, so no caller can skip saying it.
    seen_tag: str | None
    seen_label: dict | None
    seen_head: int | None


class DismissReq(BaseModel):
    ace: int = Field(ge=0)
    slot: int = Field(ge=0)
    tag: str = Field(min_length=1, max_length=64)


@dataclass(frozen=True)
class _Rig:
    observations: list[SlotObservation]
    overrides: dict[str, dict]


def _uid_or_400(text: str) -> str:
    uid = normalize_uid(text)
    if uid is None or is_partial_cascade(uid):
        raise HTTPException(status_code=400, detail="not a complete RFID tag ID")
    return uid


def register_tag_routes(app: FastAPI, cfg: Config,
                        assign_spool: Callable[[int, int, int], Awaitable[tuple]],
                        record_desired: Callable[..., None]) -> None:

    async def hub_spools() -> list[dict]:
        try:
            return await SpoolmanClient(cfg.filamenthub_url, cfg.printer_id).list_spools(
                raise_on_error=True)
        except (httpx.HTTPError, ValueError) as e:
            log.warning("FilamentHub inventory lookup failed: %s", e)
            raise HTTPException(status_code=502, detail="FilamentHub unreachable") from e

    async def read_rig() -> _Rig:
        ma = MultiAceClient(cfg.multiace_url)
        try:
            overrides = await ma.list_overrides()
            if not isinstance(overrides, dict):
                overrides = {}
            return _Rig(observe_slots(await ma.get_state()),
                        {k: v for k, v in overrides.items() if isinstance(v, dict)})
        except (httpx.HTTPError, ValueError) as e:
            log.warning("multiACE state read failed: %s", e)
            raise HTTPException(status_code=502, detail="multiACE unreachable") from e

    async def materials() -> dict:
        return await MultiAceClient(cfg.multiace_url).get_materials()

    @app.get("/tags/slots")
    async def tag_slots():
        try:
            rig = await read_rig()
        except HTTPException:
            return {"slots": [], "observed_ok": False, "hub_ok": None}
        try:
            spools = await hub_spools()
        except HTTPException:
            # Without the inventory every tag would look unknown. Say so instead.
            return {"slots": [], "observed_ok": True, "hub_ok": False}
        notes = load_tags(cfg.tags_state_path)
        proposals = decide_all(
            rig.observations,
            {(o.ace, o.slot): resolve(o, spools, notes["codes"]) for o in rig.observations},
            rig.overrides, load_desired(cfg.desired_state_path), spools,
            materials_db=await materials(), dismissed=notes["dismissed"])
        by_id = {s["spool_id"]: s for s in spools}
        return {"observed_ok": True, "hub_ok": True, "slots": [
            {**asdict(p), "tag": o.tag_key, "tag_format": o.tag_format,
             "decoded": o.decoded, "spool": by_id.get(p.spool_id)}
            for o, p in zip(rig.observations, proposals)]}

    @app.get("/tags/lookup")
    async def tag_lookup(uid: str):
        clean = _uid_or_400(uid)
        spools = await hub_spools()
        return {"uid": clean, "status": resolve_uid(clean, spools).status,
                "spools": spools_with_uid(clean, spools)}

    @app.post("/tags/link")
    async def tag_link(req: LinkReq):
        uid = _uid_or_400(req.uid)
        spools = await hub_spools()
        target = next((s for s in spools if s["spool_id"] == req.spool_id), None)
        if target is None:
            raise HTTPException(status_code=404, detail="spool not found in FilamentHub")
        others = [s["spool_id"] for s in spools_with_uid(uid, spools)
                  if s["spool_id"] != req.spool_id]
        losses = []
        if others:
            losses.append("This tag is on spool " + ", ".join(f"#{i}" for i in others)
                          + " and would be removed from it.")
        if target["card_uid"] not in (None, uid) or target["unreadable_tag"]:
            old = display_uid(target["card_uid"]) if target["card_uid"] else "unreadable"
            losses.append(f"Spool #{req.spool_id} already has another tag ({old}), "
                          "which would be replaced.")
        if losses and not req.force:
            raise HTTPException(status_code=409, detail=" ".join(losses))
        try:
            await SpoolmanClient(cfg.filamenthub_url, cfg.printer_id).set_card_uid(
                req.spool_id, uid, clear_from=others)
        except httpx.HTTPError as e:
            log.warning("FilamentHub tag link failed: %s", e)
            raise HTTPException(status_code=502, detail="FilamentHub write failed") from e
        return {"ok": True, "uid": uid, "spool_id": req.spool_id, "cleared_from": others}

    async def check_apply(req: ApplyReq) -> SlotObservation:
        """Refuse unless the slot is still exactly what the review step showed.
        The browser's copy may be hours old."""
        rig = await read_rig()
        obs = next((o for o in rig.observations
                    if (o.ace, o.slot) == (req.ace, req.slot)), None)
        if obs is None:
            raise HTTPException(status_code=404, detail="multiACE reports no such slot")
        label = rig.overrides.get(f"{req.ace}_{req.slot}")
        same_label = (label is None) == (req.seen_label is None) and (
            label is None or labels_match(label, req.seen_label))
        changed = [what for what, same in (
            ("tag", obs.tag_key == req.seen_tag), ("label", same_label),
            ("toolhead", obs.head == req.seen_head)) if not same]
        if changed:
            raise HTTPException(status_code=409, detail=(
                f"This slot's {' and '.join(changed)} changed since the page was loaded"))
        return obs

    @app.post("/tags/apply")
    async def tag_apply(req: ApplyReq):
        obs = await check_apply(req)
        location, payload, override = await assign_spool(req.spool_id, req.ace, req.slot)
        record_desired(payload, spool_id=req.spool_id, filament_id=None, tag_uid=obs.uid)
        if obs.uid is None and obs.code.kind == "product":
            save_tags(cfg.tags_state_path, with_code_hint(
                load_tags(cfg.tags_state_path), obs.code.value, req.spool_id))
        return {"ok": True, "location": location, "override": override}

    @app.post("/tags/dismiss")
    async def tag_dismiss(req: DismissReq):
        save_tags(cfg.tags_state_path, with_dismissal(
            load_tags(cfg.tags_state_path), req.ace, req.slot, req.tag))
        return {"ok": True}
