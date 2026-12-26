# License: GPL-3.0
"""Shapes copied from decay71 v2.00 GET /api/state (live rig, 2026-12-25)."""


def slot(idx, *, state="ready", rfid=1, uid="", rfid_data=None, source="derived",
         material="PLA", color="#000000", tag_format=""):
    if state == "empty":
        rfid, material, color, source = 0, "", None, "empty"
    return {"idx": idx, "state": state, "status": state, "rfid": rfid, "material": material,
            "brand": "Generic", "sku": "", "subtype": "", "color": color, "uid": uid,
            "tag_format": tag_format, "rfid_data": rfid_data, "source": source}


def state(*units, heads=()):
    """units: list of slot lists. heads: (head, ace, slot) triples."""
    return {"aces": [{"idx": i, "connected": True, "firmware": "V1.3.863",
                      "caps": {"gen1_tunnel": False}, "slots": s}
                     for i, s in enumerate(units)],
            "toolheads": [{"idx": h, "ace": a, "slot": s} for h, a, s in heads]}


def spool(spool_id, *, uid=None, material="PLA", color="0000FF", vendor="eSun",
          location=None, name="Blue"):
    return {"spool_id": spool_id, "name": name, "material": material, "color": color,
            "vendor": vendor, "weight_remaining_g": 500, "location": location,
            "card_uid": uid, "virtual_tag": False}
