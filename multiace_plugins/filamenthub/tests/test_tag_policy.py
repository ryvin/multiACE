# License: GPL-3.0
"""Resolver + policy. Rules R1-R12: docs/superpowers/plans/2026-12-26-gen1-rfid-plan.md 4.1."""
from filamenthub_plugin.tag_observe import observe_slots
from filamenthub_plugin.tag_policy import decide_all
from filamenthub_plugin.tag_resolve import resolve
from tag_helpers import slot, spool, state

UID, OTHER = "04225251C82A81", "04AAAAAAAAAAAA"


def decide(st, spools, *, overrides=None, desired=None, dismissed=None, codes=None):
    obs = observe_slots(st)
    res = {(o.ace, o.slot): resolve(o, spools, codes or {}) for o in obs}
    out = decide_all(obs, res, overrides or {}, desired or {}, spools,
                     materials_db={}, dismissed=dismissed or {})
    return {(p.ace, p.slot): p for p in out}


def tagged(i=0, uid=UID, **kw):
    return slot(i, rfid=2, uid=uid, **kw)


LABEL_BLUE = {"material": "PLA", "brand": "eSun", "subtype": "", "color": "#0000FF"}


def test_untagged_rig_proposes_nothing():
    got = decide(state([slot(0), slot(1, state="empty")]), [spool(7, uid=UID)])
    assert {p.action for p in got.values()} == {"none"}


def test_linked_tag_is_proposed_with_payload():
    p = decide(state([tagged()]), [spool(7, uid=UID)])[(0, 0)]
    assert (p.action, p.spool_id) == ("propose", 7)
    assert p.payload["material"] == "PLA" and p.payload["color"] == "#0000FF"


def test_refuses_to_overwrite_manual_label():
    p = decide(state([tagged()]), [spool(7, uid=UID, material="PETG", color="000000")],
               overrides={"0_0": {"material": "PLA", "brand": "eSun", "color": "#FF0000"}})[(0, 0)]
    assert p.action == "conflict" and p.payload["material"] == "PETG"


def test_brand_alone_is_a_conflict_but_case_is_not():
    sp = [spool(7, uid=UID)]
    other = {**LABEL_BLUE, "brand": "Sunlu"}
    assert decide(state([tagged()]), sp, overrides={"0_0": other})[(0, 0)].action == "conflict"
    same = {**LABEL_BLUE, "brand": "ESUN", "color": "#0000ff"}
    assert decide(state([tagged()]), sp, overrides={"0_0": same})[(0, 0)].action == "verified"


def test_label_this_plugin_wrote_for_this_tag_may_be_refreshed():
    old = {**LABEL_BLUE, "color": "#111111"}
    desired = {"0_0": {**old, "spool_id": 7, "tag_uid": UID}}
    p = decide(state([tagged()]), [spool(7, uid=UID)], overrides={"0_0": old}, desired=desired)
    assert p[(0, 0)].action == "propose"
    # ...but not once somebody relabelled the slot in multiACE's own picker.
    hand = {**LABEL_BLUE, "color": "#222222"}
    p = decide(state([tagged()]), [spool(7, uid=UID)], overrides={"0_0": hand}, desired=desired)
    assert p[(0, 0)].action == "conflict"


def test_same_uid_in_pair_is_ambiguous():
    got = decide(state([tagged(0), tagged(1)]), [spool(7, uid=UID)])
    assert {p.action for p in got.values()} == {"ambiguous"}


def test_same_uid_across_units_is_ambiguous():
    got = decide(state([tagged(0)], [tagged(0)]), [spool(7, uid=UID)])
    assert {p.action for p in got.values()} == {"ambiguous"}


def test_head_loaded_slot_carries_a_warning():
    p = decide(state([tagged()], heads=[(0, 0, 0)]), [spool(7, uid=UID)])[(0, 0)]
    assert p.action == "propose" and p.head == 0


def test_unknown_tag_never_labels():
    p = decide(state([tagged(rfid_data={"material": "PLA", "color": "#FFFFFF"})]), [])[(0, 0)]
    assert p.action == "unknown_tag" and p.payload is None


def test_uid_claimed_by_two_spools_is_ambiguous():
    p = decide(state([tagged()]), [spool(7, uid=UID), spool(8, uid=UID)])[(0, 0)]
    assert p.action == "ambiguous" and p.candidates == (7, 8) and p.payload is None


def product(sku="PLA-B01"):
    return slot(0, rfid=2, rfid_data={"sku": sku, "material": "PLA", "color": "#0000FF"})


def test_product_match_is_never_verified():
    p = decide(state([product()]), [spool(7)], codes={"PLA-B01": [7]},
               overrides={"0_0": LABEL_BLUE})[(0, 0)]
    assert p.action == "propose" and p.by_product


def test_product_with_several_rolls_asks_the_user():
    p = decide(state([product()]), [spool(7), spool(8)], codes={"PLA-B01": [7, 8]})[(0, 0)]
    assert p.action == "ambiguous" and p.candidates == (7, 8)


def test_product_colour_narrows_candidates():
    p = decide(state([product()]), [spool(7), spool(8, color="FF0000")],
               codes={"PLA-B01": [7, 8, 999]})[(0, 0)]
    assert p.action == "propose" and p.spool_id == 7


def test_spool_ref_to_missing_spool_is_unknown():
    p = decide(state([product("OS-24")]), [spool(23), spool(25)])[(0, 0)]
    assert p.action == "unknown_tag"


def test_moved_spool():
    sp = [spool(7, uid=UID, location={"ace": 0, "slot": 1})]
    got = decide(state([slot(0), slot(1, state="empty")], [slot(0), tagged(1)]), sp)[(1, 1)]
    assert got.action == "propose" and got.moved_from == (0, 1)
    got = decide(state([slot(0), tagged(1, uid=OTHER)], [slot(0), tagged(1)]), sp)[(1, 1)]
    assert got.action == "propose" and got.moved_from == (0, 1)
    got = decide(state([slot(0), slot(1)], [slot(0), tagged(1)]), sp)[(1, 1)]
    assert got.action == "ambiguous"


def test_spool_recorded_on_a_unit_we_cannot_see_is_ambiguous():
    sp = [spool(7, uid=UID, location={"ace": 1, "slot": 1})]
    assert decide(state([tagged()]), sp)[(0, 0)].action == "ambiguous"


def test_partial_cascade_is_not_identity():
    p = decide(state([tagged(uid="88042252")]), [spool(7, uid="88042252")])[(0, 0)]
    assert p.action == "none" and "incomplete" in p.reasons[0]


def test_dismissed_is_quiet_until_another_tag_appears():
    assert decide(state([tagged()]), [], dismissed={"0_0": UID})[(0, 0)].action == "none"
    assert decide(state([tagged()]), [], dismissed={"0_0": OTHER})[(0, 0)].action == "unknown_tag"


def test_stale_read_is_never_verified():
    st = state([slot(0, rfid=1, uid=UID)])
    p = decide(st, [spool(7, uid=UID)], overrides={"0_0": LABEL_BLUE})[(0, 0)]
    assert p.action == "propose" and any("Last known" in r for r in p.reasons)
