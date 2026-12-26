# License: GPL-3.0
import pytest
from filamenthub_plugin.tag_uid import (classify_sku, display_uid,
                                        is_partial_cascade, normalize_uid, uids_match)


@pytest.mark.parametrize("raw,want", [
    ([4, 2, 55, 31, 30, 97, 128], "0402371F1E6180"),
    ("04:22:52:51:c8:2a:81", "04225251C82A81"),
    ("04 22 52 51 C8 2A 81", "04225251C82A81"),
    ("04-22-52-51-c8-2a-81", "04225251C82A81"),
    ("3bbb4ef4", "3BBB4EF4"),
])
def test_normalizes_every_reader_format(raw, want):
    assert normalize_uid(raw) == want


@pytest.mark.parametrize("raw", [
    "VIRT-1A2B3C4D", "00000000000000", "04225", "ZZ225251C82A81", 0, None, "",
    [4, 2], [4, 2, 55, 31, 30, 97, 999], [True] * 7, {"a": 1}])
def test_rejects_what_is_not_a_uid(raw):
    assert normalize_uid(raw) is None


@pytest.mark.parametrize("sku,kind,value", [
    ("AHPETK-102", "product", "AHPETK-102"), ("OPENSPOOL", "format_name", "OPENSPOOL"),
    ("OS-24", "spool_ref", "24"), ("SM17", "spool_ref", "17"),
    ("OS-04A1B2C3D4E5F6", "uid", "04A1B2C3D4E5F6"),
    ("04225251C82A81", "uid", "04225251C82A81"),
    ("", "none", ""), (None, "none", ""), (5, "none", "")])
def test_classifies_sku(sku, kind, value):
    code = classify_sku(sku)
    assert (code.kind, code.value) == (kind, value)


def test_partial_cascade():
    assert is_partial_cascade("88042252")
    assert not is_partial_cascade("3BBB4EF4")
    assert not is_partial_cascade("88225251C82A81")


def test_display_matches_filamenthub_storage_format():
    assert display_uid("04225251C82A81") == "04:22:52:51:c8:2a:81"


def test_uids_match_exact_and_four_byte_prefix():
    assert uids_match("04225251C82A81", "04225251C82A81")
    assert uids_match("3BBB4EF4000000", "3BBB4EF4")   # ACE stub pads 4-byte cards
    assert not uids_match("04225251C82A81", "04225251C82A82")
    assert not uids_match("3BBB4EF4", "3BBB4EF4000000")
