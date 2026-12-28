"""Integration check for a local running beta with the agents extra enabled."""

import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

from references import share_origin


async def run():
    config = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).with_name("agent.py"))]
    )
    async with Client(config, read_timeout_seconds=45) as client:
        tools = (await client.list_tools()).tools
        print("Read-only MCP tools:", [tool.name for tool in tools])
        assert all(t.annotations and t.annotations.read_only_hint for t in tools)
        assert not any(t.name == "check_barcode" for t in tools)

        async def call(name, **args):
            result = await client.call_tool(name, args)
            if result.is_error or result.structured_content is None:
                raise RuntimeError(f"{name} returned {str(result.content)[:180]}")
            response = result.structured_content
            print(name, len(str(response)), list(response)[:6])
            return response

        stores = await call("list_stores")
        assert any(row["id"] == "rema1000" for row in stores["stores"])
        local = await call("find_branches", place="8000", limit=4)
        if local["as_of"]:
            assert local["source"] == "Fødevarestyrelsen"
            assert "rema1000" in local["stores"] and "netto" in local["stores"]
            assert local["total"] > 4 and len(local["items"]) == 4
            assert all(i["postcode"] == "8000" for i in local["items"])
        matches = await call(
            "search_prices",
            q="Pepsi Max 1,5 l",
            flavour="Original",
            filters={"stores": ["rema1000"]},
        )
        assert matches["items"][0]["qty"] == 1500
        sku = matches["items"][0]["id"]
        item = matches["items"][0]
        assert item["store_name"] == "REMA 1000"
        assert item["product_url"] == "http://127.0.0.1:8765/?item=" + sku
        if origin := share_origin():
            assert item["share_url"] == origin + "/?item=" + sku
        else:
            assert "share_url" not in item
        code = matches["items"][0]["codes"][0]
        grouped = await call("search_prices", q=code, group_by_pack=True)
        assert grouped["listing_total"] > grouped["total"]
        assert sku in grouped["items"][0]["pack_group"]["listing_ids"]
        results = await call("search_prices", q="Fireball", group_by_product=True)
        bottle = results["items"][0]
        assert bottle["product_group"]["path"] == "/?product=fireball-70-cl"
        prices = await call("compare_product", product_key=bottle["productKey"])
        assert prices["items"][0]["price"] == bottle["price"]
        assert len(prices["series"]) >= 2
        codes = await call("barcode_prices", code=code)
        assert any(r["id"] == sku for r in codes["items"])
        guava = await call(
            "barcode_prices", code="5056784919958", filters={"stores": ["fotex"]}
        )
        if guava["snapshot_day"] == "2026-12-27" and guava["day"] <= "2026-12-31":
            off = await call(
                "search_prices",
                q="Monster Ultra Vice Guava",
                filters={"stores": ["fotex"]},
            )
            assert off["hidden_member_count"] == 1 and off["items"][0]["price"] == 1600
            assert "føtex City" in off["items"][0]["storeNotice"]
            assert not guava["items"]
            ad = next(
                i
                for i in guava["flyer_matches"]
                if i["id"] == "fotex-avis-20261227-monster-ultra-vice-guava"
            )
            assert (ad["price"], ad["memberOffer"]["price"]) == (1600, 1400)
        reported = await call("community_prices", code="5701205001582")
        assert reported["licence"] == "ODbL 1.0"
        assert all(
            r["code"].zfill(14) == "05701205001582" for r in reported["observations"]
        )
        alternatives = await call("compare_prices", item_id=sku)
        assert alternatives["same_code"]
        eight = await call("compare_prices", item_id=sku, packs=8)
        amount = eight["quantity"]
        assert amount["packs"] == 8 and amount["now"]
        assert amount["product_url"] == item["product_url"] + "&packs=8"
        if origin:
            assert amount["share_url"] == item["share_url"] + "&packs=8"
        assert amount["now"][0]["total"] == min(v["total"] for v in amount["now"])
        offer = next(r for r in amount["now"] if r["item_id"] == sku)
        if item.get("limit") == 6 and item.get("over"):
            assert offer["total"] == 6 * item["price"] + 2 * item["over"]
        assert offer["deposit"] == item["deposit"] * 8
        physical = await call(
            "compare_prices",
            item_id=sku,
            packs=8,
            filters={"channel": "store"},
            store_fees={"rema1000": 200},
        )
        current = physical["quantity"]
        if offer["total"] == 8906 and any(
            row["store"] == "spar" and row["total"] == 14360 for row in current["now"]
        ):
            pair = current["two_stores"]
            assert pair["total"] == 8590 and pair["fee_total"] == 200
            assert pair["savings_vs_single"] == 516
            assert pair["basket_url"].endswith(
                "/#basket=1~rema1000-213942,6~spar-5741000123676,2"
            )
            if origin:
                assert (
                    pair["share_url"]
                    == origin + "/#basket=1~rema1000-213942,6~spar-5741000123676,2"
                )
        history = await call("price_history", item_id=sku, same_code=True)
        assert history["series"][0]["changes"]
        if months := history["series"][0].get("monthly_price_drops"):
            assert len(months["counts"]) == 24 and "months" not in months
            assert sum(v or 0 for v in months["counts"]) == months["count"]
        await call("upcoming_offers", limit=2)
        packs = await call("compare_packs", item_id="nemlig-5071552", pieces=9)
        assert (
            packs["product_url"]
            == "http://127.0.0.1:8765/?item=nemlig-5071552&pieces=9"
        )
        if origin:
            assert packs["share_url"] == origin + "/?item=nemlig-5071552&pieces=9"
        assert packs["plans"][0]["total"] > 0
        assert packs["plans"][0]["basket_url"].startswith(
            "http://127.0.0.1:8765/#basket=1~"
        )
        food = {
            "lines": [
                {
                    "id": "food",
                    "query": "hakket oksekød",
                    "max_fat_percent": 12,
                    "amount": 800,
                    "unit": "g",
                },
                {"id": "soda", "item_id": sku, "amount": 1},
            ]
        }
        batch = await call("price_ingredients", ingredients=food)
        assert {line["id"] for line in batch["lines"]} == {"food", "soda"}
        quote = await call("quote_basket", basket=food)
        assert quote["best"]["basket_url"].startswith(
            "http://127.0.0.1:8765/#basket=1~"
        )
        if origin := share_origin():
            assert quote["best"]["share_url"].startswith(origin + "/#basket=1~")
        assert (
            quote["complete"]
            and quote["best"]["total"] > 0
            and len(quote["best"]["assignments"]) == 2
        )
        with_fee = await call(
            "quote_basket",
            basket={
                "lines": [{"id": "soda", "item_id": sku, "amount": 8}],
                "stores": [item["store"]],
                "store_fees": {item["store"]: 2995},
                "history_days": 120,
            },
        )
        charged = with_fee["best"]
        report = with_fee["history"]
        assert report["current_subtotal"] == charged["subtotal"]
        assert (
            report["chosen"]["same_day_low"]["total"]
            == report["same_code"]["independent_low"]["total"]
        )
        assert charged["total"] == offer["total"] + 2995
        assert charged["with_known_deposit"] == charged["total"] + offer["deposit"]
        assert charged["fee_total"] == 2995 and "2995" not in charged["basket_url"]
        incomplete = await call(
            "quote_basket",
            basket={"lines": [{"id": "unknown", "query": "notarealfoodxyz"}]},
        )
        assert not incomplete["complete"] and incomplete["missing"]
        compact = await call("compare_prices", item_id=sku, compact=True)
        assert len(compact["quantity"]["now"]) <= 3 and "same_code" not in compact
        prompts = await client.list_prompts()
        assert {p.name for p in prompts.prompts} >= {
            "meal_plan",
            "deal_hunt",
            "shopping_trips",
        }
        prompt = await client.get_prompt("shopping_trips", {"preferences": "two shops"})
        assert prompt.messages
        assert (await call("resolve_listing", item_id=sku))["status"] == "current"
        assert (await call("source_coverage", store=item["store"]))["stores"]
        await call("search_flyer_history", q="Pepsi Max")
        categories = await call("browse_categories")
        assert categories["items"]
        await call("browse_categories", category=categories["items"][0]["category"])
        await call("find_deals", limit=3)
        await call("food_label", item_id=sku)
        evaluation = await call("evaluate_price", item_id=sku, price=1000)
        assert evaluation["evaluated_price"] == 1000
        comparisons = await call("compare_batch", comparison={"item_ids": [sku]})
        assert comparisons["items"][0]["offers"]
        timed = await call(
            "plan_shopping",
            plan={
                "from": stores["day"],
                "items": [{"item_id": sku, "amount": 8}],
                "budget": 50000,
                "stores": [item["store"]],
                "store_fees": {item["store"]: 2995},
            },
        )
        assert timed["complete"] and timed["within_budget"]
        trip = timed["plans"][timed["today"]]["trips"][0]
        assert (
            trip["total"] == charged["total"]
            and trip["basket_url"] == charged["basket_url"]
        )
        failed = await client.call_tool(
            "compare_prices", {"item_id": "invalid-item-99"}
        )
        assert failed.is_error and "expired" in str(failed.content)
        print("MCP shopping checks passed")


if __name__ == "__main__":
    asyncio.run(run())
