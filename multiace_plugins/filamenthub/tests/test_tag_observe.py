# License: GPL-3.0
import pytest
from filamenthub_plugin.tag_observe import observe_slots
from tag_helpers import slot, state

UID = "04225251C82A81"


def one(s, **kw):
    return observe_slots(state([s], **kw))[0]


def test_stock_untagged_spool_has_no_tag():
    o = one(slot(0, rfid=1))
    assert (o.occupied, o.uid, o.code.kind, o.head) == (True, None, "none", None)


def test_derived_job_sku_is_not_a_tag():
    # Live: untagged slots carry sku "Basic" copied from the print job.
    s = {**slot(0, rfid=1), "sku": "Basic"}
    assert one(s).code.kind == "none"


def test_anycubic_product_code_survives_an_override():
    o = one(slot(0, rfid=2, source="override", rfid_data={
        "sku": "AHPETK-102", "material": "PETG", "color": "#FF0000", "brand": "AC"}))
    assert o.code.kind == "product" and o.decoded["material"] == "PETG"


def test_uid_from_sku_stub_and_slot_uid_wins():
    assert one(slot(0, rfid=2, rfid_data={"sku": UID})).uid == UID
    o = one(slot(0, rfid=2, uid=UID, rfid_data={"sku": "OPENSPOOL"}))
    assert (o.uid, o.uid_origin) == (UID, "slot_uid")


def test_head_assignment():
    assert one(slot(0), heads=[(2, 0, 0)]).head == 2


def test_partial_cascade_is_flagged_not_matched():
    o = one(slot(0, rfid=2, uid="88042252"))
    assert o.uid is None and o.partial


@pytest.mark.parametrize("bad", [
    None, {}, {"aces": None}, {"aces": [None]}, {"aces": [{"idx": 0, "slots": None}]},
    {"aces": [{"idx": 0, "slots": [{"state": "ready"}, "x"]}]}, {"aces": [{"slots": []}]}])
def test_malformed_state_yields_nothing(bad):
    assert observe_slots(bad) == []


def test_rfid_data_of_wrong_type_is_ignored():
    o = one(slot(0, rfid=2, rfid_data="x"))
    assert o.decoded is None and o.code.kind == "none"


def test_empty_slot_drops_a_leftover_uid():
    s = {**slot(0, state="empty"), "uid": UID}
    assert one(s).uid is None
