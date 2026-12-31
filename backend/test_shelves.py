from fastapi.testclient import TestClient

import main
import shelves
from market import Market
from sources.rema import rema_listing


def test_label_evidence_excludes_composites_and_unverified_language():
    for name in ("Økologisk skyr", "Skyr, øko.", "ØKO-SKYR", "Organic skyr"):
        assert shelves.label_evidence({"name": name}, "organic") == "name"
    for name in (
        "Skyr",
        "Økonomipakke",
        "Skyr eller økologisk mælk",
        "Non-organic juice",
        "ikke økologisk",
    ):
        assert not shelves.label_evidence({"name": name}, "organic")
    for flag in ("groupOffer", "variants", "variantConflict"):
        row = {"name": "Økologisk", flag: True, "badges": ["organic"]}
        assert not shelves.label_evidence(row, "organic")
    assert not shelves.label_evidence({"name": "Fuldkornsbrød"}, "wholegrain")
    assert not shelves.label_evidence({"name": "müsli uden MSC"}, "msc")
    assert shelves.in_department({"category": "Frugt-og-groent"}, "produce")
    assert shelves.in_department({"name": "DANSKE ØKO. GULERØDDER"}, "produce")
    assert not shelves.in_department(
        {"name": "Kokosmælk", "kind": "coconut-milk"}, "dairy"
    )
    assert shelves.in_department({"name": "Kylling", "frozen": True}, "frozen")


def test_rema_retains_only_supported_retailer_marks():
    listing = rema_listing(
        {
            "id": 123,
            "department": {"slug": "frugt"},
            "category": {"name": "Grøntsager"},
            "barcodes": [],
            "name": "Gulerødder",
            "underline": "1 kg",
            "images": [],
            "prices": [
                {
                    "price": 7,
                    "deposit": 0,
                    "max_quantity": None,
                    "price_over_max_quantity": 0,
                    "is_campaign": False,
                    "compare_unit_price": 7,
                    "compare_unit": "kg",
                    "starting_at": "2026-12-01",
                    "ending_at": None,
                }
            ],
            "is_available_in_all_stores": True,
            "labels": [
                {"name": "Økologi"},
                {"name": "Nøglehul"},
                {"name": "Økologi"},
                {"name": "Avisvare"},
                None,
            ],
        },
        "2026-12-31",
        {},
    )
    assert listing and listing["badges"] == ["keyhole", "organic"]
    assert shelves.label_evidence(listing, "organic") == "retailer"


def test_api_filters_before_grouping_counts_and_pagination(monkeypatch):
    day = "2026-12-31"
    product = {
        "store": "rema1000",
        "name": "Skyr",
        "category": "Mejeri",
        "price": 1595,
        "sourceDay": day,
        "qty": 500,
        "unit": "g",
        "codes": [],
        "h": [["20261231", 1595]],
    }
    market = Market(
        {
            "stores": {"rema1000": "REMA 1000"},
            "dates": {"rema1000": day},
            "day": day,
            "items": [
                {**product, "id": "plain"},
                {**product, "id": "named", "name": "Økologisk skyr"},
                {**product, "id": "labelled", "badges": ["organic", "keyhole"]},
                {**product, "id": "member", "member": True, "badges": ["organic"]},
                {**product, "id": "unknown", "member": True},
            ],
        },
        day,
    )
    monkeypatch.setattr(main, "current", lambda: market)
    client = TestClient(main.app)
    search = "/api/v1/search?q=skyr&department=dairy&label=organic"
    page = client.get(search + "&limit=1").json()
    assert page["hidden_member_count"] == 1
    assert page["total"] == 2 and page["next_offset"] == 1
    result = client.get(search + "&member=true").json()
    assert {row["id"]: row["label_evidence"]["organic"] for row in result["items"]} == {
        "named": "name",
        "labelled": "retailer",
        "member": "retailer",
    }
    assert all("label_evidence" not in row for row in market.current)
    browse = client.get("/api/v1/categories?department=dairy&label=keyhole").json()
    assert "organic" in browse["labels"] and "produce" in browse["departments"]
    assert [row["id"] for row in browse["items"]] == ["labelled"]
    assert client.get("/api/v1/categories?label=typo").status_code == 422
    assert client.get("/api/v1/search?q=skyr&department=typo").status_code == 422
