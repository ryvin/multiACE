# License: GPL-3.0
"""Plugin-local tag notes: dismissed tags and learned product codes.

Holds NO tag-to-spool mapping. Which spool a UID belongs to lives in
FilamentHub (``extra.card_uid``) only, so two printers cannot disagree.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile

log = logging.getLogger("filamenthub.plugin")
SCHEMA = 1


def _empty() -> dict:
    return {"schema": SCHEMA, "dismissed": {}, "codes": {}}


def load_tags(path: str) -> dict:
    try:
        with open(path) as f:
            data = json.load(f)
    except FileNotFoundError:
        return _empty()
    except (ValueError, OSError) as e:
        log.warning("tag store unreadable (%s): %s", path, e)
        return _empty()
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        log.warning("tag store has an unknown layout (%s); starting empty", path)
        return _empty()
    return {"schema": SCHEMA, **{
        key: data[key] if isinstance(data.get(key), dict) else {}
        for key in ("dismissed", "codes")}}


def save_tags(path: str, data: dict) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    except OSError:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def with_dismissal(data: dict, ace: int, slot: int, tag: str) -> dict:
    return {**data, "dismissed": {**data["dismissed"], f"{ace}_{slot}": tag}}


def with_code_hint(data: dict, code: str, spool_id: int) -> dict:
    known = data["codes"].get(code, [])
    if spool_id in known:
        return data
    return {**data, "codes": {**data["codes"], code: [*known, spool_id]}}
