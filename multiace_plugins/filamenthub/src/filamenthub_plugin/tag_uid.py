# License: GPL-3.0
"""RFID tag identities: normalise a UID, classify what an ACE puts in ``sku``."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

UID_HEX_LENGTHS = (8, 14, 20)          # 4, 7 and 10 byte ISO 14443-A UIDs
FOUR_BYTE_HEX = 8
CASCADE_TAG = "88"                     # first byte of an unfinished 7-byte read

_SEPARATORS_RE = re.compile(r"[\s:-]")
_HEX_RE = re.compile(r"^[0-9A-F]+$")
_SPOOL_REF_RE = re.compile(r"^(?:OS-([A-Za-z0-9._-]{1,16})|SM(\d+))$")

CodeKind = Literal["uid", "spool_ref", "product", "format_name", "none"]


@dataclass(frozen=True)
class TagCode:
    kind: CodeKind
    value: str


NO_CODE = TagCode("none", "")


def normalize_uid(value: object) -> str | None:
    """Bare upper-case hex for a real UID, else None. Accepts text with
    separators or the list of byte values the U1 feeder readers report.
    FilamentHub's ``VIRT-`` placeholders are not physical tags."""
    if isinstance(value, (list, tuple)):
        if not all(type(b) is int and 0 <= b <= 255 for b in value):
            return None
        text = "".join(f"{b:02X}" for b in value)
    elif isinstance(value, str):
        text = _SEPARATORS_RE.sub("", value).upper()
    else:
        return None
    if len(text) not in UID_HEX_LENGTHS or not _HEX_RE.match(text):
        return None
    return None if set(text) == {"0"} else text


def is_partial_cascade(uid: str) -> bool:
    return len(uid) == FOUR_BYTE_HEX and uid.startswith(CASCADE_TAG)


def display_uid(uid: str) -> str:
    """``04:22:...`` lower case: how FilamentHub stores nearly all its UIDs."""
    return ":".join(uid[i:i + 2] for i in range(0, len(uid), 2)).lower()


def uids_match(observed: str, stored: str) -> bool:
    """Exact, or a stored 4-byte UID that starts a longer observed one: the
    ACE UID stub always copies 7 bytes, whatever the card's UID length."""
    return observed == stored or (
        len(stored) == FOUR_BYTE_HEX < len(observed) and observed.startswith(stored))


def classify_sku(sku: object) -> TagCode:
    if not isinstance(sku, str) or not sku.strip():
        return NO_CODE
    text = sku.strip()
    for candidate in (text, text[3:] if text.startswith("OS-") else ""):
        if len(candidate) == 14 and (uid := normalize_uid(candidate)):
            return TagCode("uid", uid)
    if text == "OPENSPOOL":
        return TagCode("format_name", text)
    if m := _SPOOL_REF_RE.match(text):
        return TagCode("spool_ref", m.group(1) or m.group(2))
    return TagCode("product", text)
