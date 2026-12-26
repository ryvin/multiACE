# License: GPL-3.0
"""Async client for Spoolman (proxied through FilamentHub's nginx).

Returns spool bindings grouped by (ACE, slot) for the configured printer.
Treats spools whose `extra.filamenthub.location.ace` is missing as ace=0
so single-ACE installs and pre-migration spools render correctly.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from .http import http_client
from .tag_uid import display_uid, normalize_uid

log = logging.getLogger("filamenthub.spoolman")


def _decode_fh(raw) -> dict:
    """Decode a Spoolman ``extra.filamenthub`` value into a dict.

    The field is a *text* extra field whose value is a JSON-encoded string —
    and FilamentHub stores it double-encoded (a JSON string whose content is
    the object's JSON text). Peel up to a few layers until a dict is reached;
    return {} if it can't be decoded to one.
    """
    val = raw
    for _ in range(4):
        if isinstance(val, dict):
            return val
        if not isinstance(val, str):
            return {}
        try:
            val = json.loads(val)
        except (ValueError, TypeError):
            return {}
    return val if isinstance(val, dict) else {}


def _decode_scalar(raw) -> str:
    """Text extra field holding a scalar: normally one layer of JSON quoting,
    sometimes two or none."""
    val = raw
    for _ in range(3):
        if not isinstance(val, str):
            return ""
        try:
            val = json.loads(val)
        except ValueError:
            return val
    return val if isinstance(val, str) else ""


def _encode_fh(fh: dict) -> str:
    """Encode a filamenthub dict the way Spoolman's text extra field expects:
    a JSON string whose content is the object's JSON text (double-encoded), so
    a scan and an assign produce byte-compatible values."""
    return json.dumps(json.dumps(fh))


# FilamentHub's provenance tag for a location set by a deliberate user pick.
ASSERTED_BY_ASSIGN = "user:assign"


def _std_location(printer: str, ace: int, slot) -> str:
    """Spoolman's standard ``location`` string, formatted exactly as FilamentHub
    ``spool_watcher.write_location`` does: ``"<printer>/ace<n> T<slot>"`` for a
    non-zero ACE, else ``"<printer> T<slot>"``. (FilamentHub additionally gates
    the ``/ace<n>`` form on the printer being multi-ACE; ace > 0 already
    implies that here.)"""
    if ace > 0:
        return f"{printer}/ace{ace} T{slot}"
    return f"{printer} T{slot}"


@dataclass
class SpoolBinding:
    spool_id: int
    name: str | None
    material: str | None
    color: str | None
    weight_remaining_g: float | None
    vendor: str | None = None


class SpoolmanClient:
    def __init__(self, base_url: str, printer_id: str, timeout_s: float = 3.0) -> None:
        self._base = base_url.rstrip("/")
        self._printer_id = printer_id
        self._timeout = timeout_s

    async def list_all_bindings(self) -> dict[int, dict[int, SpoolBinding]]:
        """Returns {ace: {slot: SpoolBinding}} for spools bound to this printer.
        Empty dict on timeout, network error, or non-2xx response."""
        try:
            async with http_client(self._timeout) as client:
                resp = await client.get(f"{self._base}/api/v1/spool")
        except (httpx.HTTPError, httpx.TimeoutException) as e:
            log.warning("Spoolman unreachable: %s", e)
            return {}
        if resp.status_code >= 400:
            log.warning("Spoolman returned %d", resp.status_code)
            return {}

        try:
            spools = resp.json()
        except ValueError:
            log.warning("Spoolman returned non-JSON")
            return {}

        out: dict[int, dict[int, SpoolBinding]] = {}
        for sp in spools:
            try:
                fh_raw = (sp.get("extra") or {}).get("filamenthub")
                if not fh_raw:
                    continue
                fh = _decode_fh(fh_raw)
                loc = fh.get("location")
                if not isinstance(loc, dict) or loc.get("printer") != self._printer_id:
                    continue
                ace = int(loc.get("ace", 0))
                slot = int(loc["slot"])
            except (KeyError, ValueError, TypeError, AttributeError) as e:
                log.debug("Skipping malformed spool extra: %s", e)
                continue

            fil = sp.get("filament") or {}
            ven = fil.get("vendor")
            vendor = ven.get("name") if isinstance(ven, dict) else ven
            binding = SpoolBinding(
                spool_id=int(sp["id"]),
                name=fil.get("name"),
                material=fil.get("material"),
                color=fil.get("color_hex"),
                weight_remaining_g=sp.get("remaining_weight"),
                vendor=vendor,
            )
            out.setdefault(ace, {})[slot] = binding
        return out

    async def list_spools(self, *, raise_on_error: bool = False) -> list[dict]:
        """Return all (non-archived) spools for the FilamentHub picker, each as
        ``{spool_id, name, material, color, vendor, weight_remaining_g,
        location}`` where ``location`` is ``{ace, slot}`` if the spool is placed
        on *this* printer, else ``None``.

        If ``raise_on_error`` is True, a FilamentHub network/HTTP failure is
        re-raised instead of being swallowed into an empty list — callers that
        need to distinguish "FilamentHub unreachable" from "no spools" should
        pass this."""
        try:
            async with http_client(self._timeout) as client:
                resp = await client.get(f"{self._base}/api/v1/spool")
                resp.raise_for_status()
                spools = resp.json()
        except (httpx.HTTPError, ValueError) as e:
            log.warning("list_spools failed: %s", e)
            if raise_on_error:
                raise
            return []

        out: list[dict] = []
        for sp in spools:
            if sp.get("archived"):
                continue
            fil = sp.get("filament") or {}
            ven = fil.get("vendor")
            vendor = ven.get("name") if isinstance(ven, dict) else ven
            location = None
            fh_raw = (sp.get("extra") or {}).get("filamenthub")
            if fh_raw:
                try:
                    fh = _decode_fh(fh_raw)
                    loc = fh.get("location")
                    if (isinstance(loc, dict) and loc.get("printer") == self._printer_id
                            and loc.get("slot") is not None):
                        location = {"ace": int(loc.get("ace", 0)), "slot": int(loc["slot"])}
                except (ValueError, TypeError, KeyError, AttributeError):
                    pass
            card_uid = _decode_scalar((sp.get("extra") or {}).get("card_uid"))
            uid = normalize_uid(card_uid)
            virtual = card_uid.upper().startswith("VIRT-")
            out.append({
                "spool_id": int(sp["id"]),
                "name": fil.get("name"),
                "material": fil.get("material"),
                "color": fil.get("color_hex"),
                "vendor": vendor,
                "weight_remaining_g": sp.get("remaining_weight"),
                "location": location,
                "card_uid": uid,
                "virtual_tag": virtual,
                "unreadable_tag": bool(card_uid.strip()) and uid is None and not virtual,
            })
        return out

    async def _set_location(self, client, spool_id, location) -> None:
        """GET a spool, set its ``extra.filamenthub`` location, and PATCH it
        back — mirroring FilamentHub ``spool_watcher.write_location``.

        ``location`` is a {printer, ace, slot} dict to bind, or None to clear.
        The PATCH carries *every* pre-existing ``extra`` key (``card_uid``,
        ``tags``, ``pressure_advance_matrix``, ...) unchanged, replacing only
        ``filamenthub``; inside it, other fields (``td``, ``color_measured``,
        ``virtual_tag``, ...) are kept. Spoolman's standard top-level
        ``location`` string is set too (cleared to "" on unbind)."""
        resp = await client.get(f"{self._base}/api/v1/spool/{spool_id}")
        resp.raise_for_status()
        existing_extra = dict(resp.json().get("extra") or {})
        fh = {**_decode_fh(existing_extra.get("filamenthub")), "schema": 1}
        if location is None:
            fh["location"] = None
            std_location = ""
        else:
            fh["location"] = {
                **location,
                "asserted_at": datetime.now(timezone.utc).isoformat(),
                "asserted_by": ASSERTED_BY_ASSIGN,
            }
            std_location = _std_location(
                location["printer"], int(location.get("ace", 0)), location["slot"])
        patch = {
            "location": std_location,
            "extra": {**existing_extra, "filamenthub": _encode_fh(fh)},
        }
        presp = await client.patch(f"{self._base}/api/v1/spool/{spool_id}", json=patch)
        presp.raise_for_status()

    async def set_card_uid(self, spool_id: int, uid: str, *,
                           clear_from: Sequence[int] = ()) -> None:
        """Make ``uid`` the RFID tag of ``spool_id``. Spools in ``clear_from``
        give up their claim first; if that fails nothing is linked, so a tag
        never ends up on two spools."""
        async with http_client(self._timeout) as client:
            for other in clear_from:
                await self._patch_card_uid(client, other, "")
            await self._patch_card_uid(client, spool_id, display_uid(uid))

    async def _patch_card_uid(self, client, spool_id: int, value: str) -> None:
        url = f"{self._base}/api/v1/spool/{spool_id}"
        resp = await client.get(url)
        resp.raise_for_status()
        extra = {**(resp.json().get("extra") or {}), "card_uid": json.dumps(value)}
        (await client.patch(url, json={"extra": extra})).raise_for_status()

    async def assign_spool(self, spool_id: int, ace: int, slot: int) -> dict:
        """Bind a spool to (ace, slot) on this printer — the same effect as an
        RFID scan. Returns the {printer, ace, slot} location that was bound
        (the stored copy additionally carries asserted_at/asserted_by)."""
        location = {"printer": self._printer_id, "ace": int(ace), "slot": int(slot)}
        async with http_client(self._timeout) as client:
            await self._set_location(client, spool_id, location)
        return location

    async def unassign_slot(self, ace: int, slot: int, *, raise_on_error: bool = False,
                            spool_id: int | None = None):
        """Make a slot blank: clear the location of the spool bound to
        (ace, slot) on this printer. Returns the cleared spool_id, or None if
        nothing matched.

        ``spool_id`` limits the clear to that one spool (the one the plugin
        assigned). Several spools can claim one slot, e.g. a months-old
        assignment left in FilamentHub; without it the first match is cleared.

        ``raise_on_error`` is forwarded to the internal ``list_spools()`` call
        so a FilamentHub outage can be surfaced instead of read as "empty"."""
        want = {"ace": int(ace), "slot": int(slot)}
        spools = await self.list_spools(raise_on_error=raise_on_error)
        target = next((s for s in spools if s["location"] == want
                       and (spool_id is None or s["spool_id"] == spool_id)), None)
        if target is None:
            return None
        async with http_client(self._timeout) as client:
            await self._set_location(client, target["spool_id"], None)
        return target["spool_id"]