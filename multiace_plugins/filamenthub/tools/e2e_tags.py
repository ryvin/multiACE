# License: GPL-3.0
"""Drive the tag UI in a browser against a simulated printer and FilamentHub.

    pip install playwright && playwright install chromium
    python tools/e2e_tags.py [screenshot-dir]

Touches no real device: both backends are the in-process fakes below.
"""
from __future__ import annotations

import json
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from filamenthub_plugin.app import create_app  # noqa: E402
from filamenthub_plugin.config import Config  # noqa: E402
from tag_helpers import slot, state  # noqa: E402

LINKED, CONFLICT, NEW, HEAD = ("04225251C82A81", "04AAAAAAAAAA01", "04BBBBBBBBBB02", "04CCCCCCCCCC03")


def fake_backends() -> tuple[FastAPI, dict]:
    app = FastAPI()

    def sp(i, name, mat, col, ven, uid=None):
        return {"id": i, "archived": False, "remaining_weight": 700.0,
                "extra": {"card_uid": json.dumps(uid)} if uid else {},
                "filament": {"name": name, "material": mat, "color_hex": col,
                             "vendor": {"name": ven}}}
    db = {
        "spools": {s["id"]: s for s in (
            sp(7, "Royal Blue", "PLA", "1E4FA3", "Jayo", LINKED),
            sp(8, "Jet Black", "PETG", "111111", "eSun", CONFLICT),
            sp(9, "Signal Red", "PLA", "D01F2E", "Sunlu"),
            sp(10, "Bone White", "PLA", "F1EBDD", "Overture", HEAD),
            *(sp(i, f"Spare {i}", "PLA", "808080", "Generic") for i in range(20, 32)))},
        "overrides": {"0_1": {"material": "PLA", "brand": "Sunlu", "subtype": "", "color": "#FFD700"}},
        "state": state(
            [slot(0, rfid=2, uid=LINKED), slot(1, rfid=2, uid=CONFLICT, source="override"),
             slot(2, rfid=2, uid=NEW), slot(3, state="empty")],
            [slot(0, rfid=2, uid=HEAD), slot(1), slot(2), slot(3, state="empty")],
            heads=[(0, 1, 0)]),
    }

    @app.get("/api/state")
    def get_state():
        return db["state"]

    @app.get("/api/slot-override")
    def overrides():
        return {"overrides": db["overrides"]}

    @app.post("/api/slot-override")
    async def set_override(r: Request):
        b = await r.json()
        db["overrides"][f"{b['ace']}_{b['slot']}"] = b
        return {"ok": True}

    @app.get("/api/materials")
    def materials():
        return {"db": {}}

    @app.post("/api/plugin-api/gcode")
    def gcode():
        return {}

    @app.get("/api/v1/spool")
    def spools():
        return list(db["spools"].values())

    @app.get("/api/v1/spool/{i}")
    def one(i: int):
        return db["spools"][i]

    @app.patch("/api/v1/spool/{i}")
    async def patch(i: int, r: Request):
        db["spools"][i] = {**db["spools"][i], **(await r.json())}
        return db["spools"][i]

    return app, db


def serve(app) -> str:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    return f"http://127.0.0.1:{sock.getsockname()[1]}"


def main() -> None:
    shots = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
    shots.mkdir(parents=True, exist_ok=True)
    backend, db = fake_backends()
    base = serve(backend)
    tmp = Path(tempfile.mkdtemp())
    url = serve(create_app(Config(
        filamenthub_url=base, printer_id="demo", multiace_url=base, port=0, ace_state_url=base,
        desired_state_path=str(tmp / "d.json"), tags_state_path=str(tmp / "t.json"))))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.set_default_timeout(8000)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        cell = lambda a, s: page.locator(  # noqa: E731
            f'.slot-cell:has(.slot[data-ace="{a}"][data-slot="{s}"])')
        dialog, body = page.locator("#tag-dialog"), page.locator("#tag-body")

        page.goto(url)
        expect(cell(0, 0).locator(".tag-row")).to_contain_text("Royal Blue")
        expect(cell(0, 1).locator(".tag-row")).to_contain_text("disagree")
        expect(cell(0, 2).locator(".tag-row")).to_contain_text("New tag")
        assert page.locator(".tag-row").count() == 4, "untagged slots must stay quiet"
        page.screenshot(path=str(shots / "tags-desktop.png"), full_page=True)

        # Conflict: both sides shown, cancelling changes nothing.
        cell(0, 1).get_by_role("button", name="Review").click()
        expect(body).to_contain_text("Sunlu")
        expect(body).to_contain_text("Jet Black")
        page.screenshot(path=str(shots / "tags-conflict.png"))
        body.get_by_role("button", name="Cancel").click()
        assert db["overrides"]["0_1"]["brand"] == "Sunlu"

        # Relabelled elsewhere while the review is open: refuse, then show it.
        cell(0, 1).get_by_role("button", name="Review").click()
        db["overrides"]["0_1"] = {"material": "ABS", "brand": "Changed", "color": "#00FF00"}
        body.get_by_role("button", name="Replace label").click()
        expect(body).to_contain_text("label changed")
        expect(body).to_contain_text("ABS")
        assert db["overrides"]["0_1"]["brand"] == "Changed"
        body.get_by_role("button", name="Cancel").click()

        # Suggestion for a free slot.
        cell(0, 0).get_by_role("button", name="Review").click()
        body.get_by_role("button", name="Use this spool").click()
        expect(cell(0, 0).locator(".tag-row")).to_contain_text("matches")
        assert db["overrides"]["0_0"]["color"] == "#1E4FA3"

        # Slot feeding a toolhead is called out before anything is written.
        cell(1, 0).get_by_role("button", name="Review").click()
        expect(body).to_contain_text("feeds toolhead 1")
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        assert "1_0" not in db["overrides"]

        # New tag: link it, then label the slot.
        cell(0, 2).get_by_role("button", name="Link").click()
        body.get_by_label("Filter spools").fill("signal")
        body.get_by_role("button", name="Signal Red").click()
        body.get_by_role("button", name="Use this spool").click()
        expect(cell(0, 2).locator(".tag-row")).to_contain_text("matches")
        assert json.loads(db["spools"][9]["extra"]["card_uid"]) == "04:bb:bb:bb:bb:bb:02"

        # Find by tag: nonsense, then a known tag placed in an untagged slot.
        page.get_by_label("Find by tag").fill("banana")
        page.get_by_role("button", name="Find").click()
        expect(page.locator("#tag-note")).to_contain_text("not a tag ID")
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_label("Find by tag").fill("04:AA:AA:AA:AA:AA:01")
        page.get_by_role("button", name="Find").click()
        expect(body).to_contain_text("Jet Black")
        page.screenshot(path=str(shots / "tags-find-phone.png"))
        body.get_by_role("button", name="ACE 1 · Slot 1").click()
        expect(body).to_contain_text("belongs to another spool")
        body.get_by_role("button", name="Cancel").click()
        page.get_by_role("button", name="Find").click()
        body.get_by_role("button", name="ACE 2 · Slot 2").click()
        body.get_by_role("button", name="Use this spool").click()
        expect(dialog).to_be_hidden()
        assert db["overrides"]["1_1"]["material"] == "PETG"
        page.screenshot(path=str(shots / "tags-phone.png"), full_page=True)

        # Reusable tag: its spool is finished, so it moves to the next one.
        page.get_by_role("button", name="Find").click()
        body.get_by_role("button", name="on a different spool").click()
        body.get_by_label("Filter spools").fill("spare 25")
        body.get_by_role("button", name="Spare 25").click()
        expect(body).to_contain_text("#8 and would be removed")
        page.screenshot(path=str(shots / "tags-move-phone.png"))
        body.get_by_role("button", name="instead").click()
        expect(body).to_contain_text("Spare 25")
        assert json.loads(db["spools"][25]["extra"]["card_uid"]) == "04:aa:aa:aa:aa:aa:01"
        assert json.loads(db["spools"][8]["extra"]["card_uid"]) == ""
        page.keyboard.press("Escape")
        overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert overflow <= 0, f"page scrolls sideways by {overflow}px"
        assert not errors, errors
        browser.close()
    print("E2E TAGS PASS", shots)


if __name__ == "__main__":
    main()
