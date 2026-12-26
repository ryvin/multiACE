# License: GPL-3.0
import json

import httpx
import pytest
import respx
from filamenthub_plugin.desired_store import load_desired, save_desired
from filamenthub_plugin.tag_store import load_tags
from tag_helpers import slot, state

UID, UID2 = "04225251C82A81", "04AAAAAAAAAAAA"


def raw_spool(spool_id, uid=None, material="PLA", color="0000ff"):
    return {"id": spool_id, "archived": False, "remaining_weight": 800.0,
            "extra": {"card_uid": json.dumps(uid)} if uid else {},
            "filament": {"name": "Blue", "material": material, "color_hex": color,
                         "vendor": {"name": "eSun"}}}


def rig(st, spools, overrides=None):
    respx.get("http://ma.test/api/state").mock(return_value=(
        httpx.Response(200, json=st) if st else httpx.Response(500)))
    respx.get("http://ma.test/api/slot-override").mock(
        return_value=httpx.Response(200, json={"overrides": overrides or {}}))
    respx.get("http://ma.test/api/materials").mock(return_value=httpx.Response(200, json={"db": {}}))
    respx.post("http://ma.test/api/plugin-api/gcode").mock(return_value=httpx.Response(200, json={}))
    respx.get("http://fh.test/api/v1/spool").mock(return_value=(
        httpx.Response(502) if spools is None else httpx.Response(200, json=spools)))
    for s in spools or []:
        respx.get(f"http://fh.test/api/v1/spool/{s['id']}").mock(
            return_value=httpx.Response(200, json=s))
    return {"hub": respx.patch(url__regex=r"http://fh\.test/api/v1/spool/\d+").mock(
                return_value=httpx.Response(200)),
            "label": respx.post("http://ma.test/api/slot-override").mock(
                return_value=httpx.Response(200, json={"ok": True}))}


TAGGED = state([slot(0, rfid=2, uid=UID), slot(1)])


@respx.mock
def test_slots_view(client):
    rig(TAGGED, [raw_spool(7, UID)])
    b = client.get("/tags/slots").json()
    assert (b["observed_ok"], b["hub_ok"]) == (True, True)
    assert [s["action"] for s in b["slots"]] == ["propose", "none"]
    assert b["slots"][0]["spool"]["spool_id"] == 7
    assert b["slots"][0]["uid"] == UID


@respx.mock
def test_slots_view_hub_down_is_not_unknown_tag(client):
    rig(TAGGED, None)
    b = client.get("/tags/slots").json()
    assert b == {"slots": [], "observed_ok": True, "hub_ok": False}


@respx.mock
def test_slots_view_printer_down(client):
    rig(None, [])
    b = client.get("/tags/slots")
    assert b.status_code == 200 and b.json()["observed_ok"] is False


@respx.mock
def test_lookup(client):
    rig(TAGGED, [raw_spool(7, "04:22:52:51:c8:2a:81"), raw_spool(8, UID2), raw_spool(9, UID2)])
    b = client.get("/tags/lookup", params={"uid": "04 22 52 51 C8 2A 81"}).json()
    assert (b["status"], b["spools"][0]["spool_id"]) == ("linked", 7)
    b = client.get("/tags/lookup", params={"uid": UID2}).json()
    assert (b["status"], len(b["spools"])) == ("ambiguous_spools", 2)
    assert client.get("/tags/lookup", params={"uid": "0499999999999A"}).json()["status"] == "unknown_tag"


@respx.mock
@pytest.mark.parametrize("uid", ["hello", "VIRT-1A2B3C4D", "88042252", ""])
def test_lookup_rejects_non_uids(client, uid):
    rig(TAGGED, [])
    assert client.get("/tags/lookup", params={"uid": uid}).status_code == 400


@respx.mock
def test_lookup_hub_down_is_502(client):
    rig(TAGGED, None)
    assert client.get("/tags/lookup", params={"uid": UID}).status_code == 502


@respx.mock
def test_link(client):
    w = rig(TAGGED, [raw_spool(7)])
    r = client.post("/tags/link", json={"uid": UID, "spool_id": 7})
    assert r.status_code == 200 and w["hub"].call_count == 1
    assert client.post("/tags/link", json={"uid": UID, "spool_id": 99}).status_code == 404


@respx.mock
def test_link_refuses_to_steal_a_tag_without_force(client):
    w = rig(TAGGED, [raw_spool(7), raw_spool(8, UID)])
    r = client.post("/tags/link", json={"uid": UID, "spool_id": 7})
    assert r.status_code == 409 and "8" in r.json()["detail"]
    assert not w["hub"].called
    r = client.post("/tags/link", json={"uid": UID, "spool_id": 7, "force": True})
    assert r.json()["cleared_from"] == [8]
    assert [c.request.url.path[-1] for c in w["hub"].calls] == ["8", "7"]


@respx.mock
def test_link_refuses_to_replace_a_spools_other_tag_without_force(client):
    w = rig(TAGGED, [raw_spool(7, UID2)])
    assert client.post("/tags/link", json={"uid": UID, "spool_id": 7}).status_code == 409
    assert not w["hub"].called


PETG = {"material": "PETG", "brand": "X", "color": "#000000"}


def apply(client, **seen):
    """seen_*: what the review step showed the user."""
    body = {"ace": 0, "slot": 0, "spool_id": 7, "seen_tag": None, "seen_label": None,
            "seen_head": None, **seen}
    return client.post("/tags/apply", json=body)


@respx.mock
def test_apply_labels_and_records(client, cfg):
    w = rig(TAGGED, [raw_spool(7, UID)])
    save_desired(cfg.desired_state_path, "p", {"1_3": {"ace": 1, "slot": 3, "spool_id": 7}})
    r = apply(client, seen_tag=UID)
    assert r.status_code == 200, r.text
    assert w["hub"].called and w["label"].called
    d = load_desired(cfg.desired_state_path)
    assert d["0_0"]["tag_uid"] == UID and "1_3" not in d   # a spool is in one place


FEEDS = state([slot(0)], heads=[(0, 0, 0)])


@respx.mock
@pytest.mark.parametrize("st,label,seen", [
    (TAGGED, None, {"seen_tag": UID2}),                      # another tag now
    (TAGGED, None, {}),                                      # a tag the user never saw
    (state([slot(0)]), None, {"seen_tag": UID}),             # tag gone
    (FEEDS, None, {}),                                       # started feeding a head
    (state([slot(0)]), None, {"seen_head": 0}),
    (state([slot(0)]), PETG, {}),                            # labelled meanwhile
    (state([slot(0)]), PETG, {"seen_label": {**PETG, "color": "#FFFFFF"}}),
    (state([slot(0)]), None, {"seen_label": PETG}),
])
def test_apply_refuses_when_the_slot_is_not_what_the_user_saw(client, st, label, seen):
    w = rig(st, [raw_spool(7, UID)], {"0_0": label} if label else {})
    assert apply(client, **seen).status_code == 409
    assert not w["hub"].called and not w["label"].called


@respx.mock
def test_apply_replaces_exactly_what_was_shown(client):
    w = rig(FEEDS, [raw_spool(7)], {"0_0": PETG})
    assert apply(client, seen_head=0, seen_label=PETG).status_code == 200
    assert w["label"].call_count == 1


@respx.mock
def test_apply_must_say_what_was_shown(client):
    rig(TAGGED, [raw_spool(7)])
    r = client.post("/tags/apply", json={"ace": 0, "slot": 0, "spool_id": 7})
    assert r.status_code == 422


@respx.mock
def test_link_conflict_names_everything_that_would_be_lost(client):
    rig(TAGGED, [raw_spool(7, UID2), raw_spool(8, UID)])
    d = client.post("/tags/link", json={"uid": UID, "spool_id": 7}).json()["detail"]
    assert "#8" in d and "04:aa:aa:aa:aa:aa:aa" in d


@respx.mock
def test_link_does_not_silently_replace_an_unreadable_tag_value(client):
    w = rig(TAGGED, [raw_spool(7, "my-note"), raw_spool(8, "VIRT-1A2B3C4D")])
    assert client.post("/tags/link", json={"uid": UID, "spool_id": 7}).status_code == 409
    assert not w["hub"].called
    # A FilamentHub placeholder stands for "no physical tag": replacing it is the point.
    assert client.post("/tags/link", json={"uid": UID, "spool_id": 8}).status_code == 200


@respx.mock
@pytest.mark.parametrize("overrides", [
    {"0_0": {"color": 123, "material": 5, "brand": None}}, {"0_0": "x"}, ["x"]])
def test_malformed_labels_do_not_crash(client, overrides):
    rig(TAGGED, [raw_spool(7, UID)], overrides)
    assert client.get("/tags/slots").status_code == 200


@respx.mock
def test_apply_refused_when_printer_state_is_unknown(client):
    w = rig(None, [raw_spool(7, UID)])
    assert apply(client).status_code == 502
    assert not w["hub"].called and not w["label"].called


@respx.mock
def test_apply_to_a_slot_that_does_not_exist(client):
    rig(TAGGED, [raw_spool(7)])
    assert apply(client, ace=5, slot=9).status_code == 404


@respx.mock
def test_apply_learns_product_codes(client, cfg):
    rig(state([slot(0, rfid=2, rfid_data={"sku": "AHPLA-1", "color": "#0000FF"})]), [raw_spool(7)])
    assert client.get("/tags/slots").json()["slots"][0]["action"] == "unknown_tag"
    assert apply(client, seen_tag="AHPLA-1").status_code == 200
    assert load_tags(cfg.tags_state_path)["codes"] == {"AHPLA-1": [7]}
    assert client.get("/tags/slots").json()["slots"][0]["action"] == "propose"


@respx.mock
def test_dismiss(client):
    rig(TAGGED, [])
    assert client.get("/tags/slots").json()["slots"][0]["action"] == "unknown_tag"
    assert client.post("/tags/dismiss", json={"ace": 0, "slot": 0, "tag": UID}).status_code == 200
    assert client.get("/tags/slots").json()["slots"][0]["action"] == "none"
