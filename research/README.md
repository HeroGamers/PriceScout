# Danish grocery prices, 27 December 2026

See [comparison features](comparison-features.md) for a review of shopping lists, price tracking and deal evidence.

Start with a question a shopper can verify. Can I buy eight 500 ml cans of Monster Ultra White near me for less by changing the package or waiting until tomorrow? Make the answer auditable down to the pack, seller, channel, date and source. A general grocery search engine can come later.

## A verified product family

[Carlsberg Danmark’s January 2026 trade list, p. 22](https://shop.carlsbergdanmark.dk/-/media/DK/PDFs/Prislister/2026/Prisliste-Januar-2026_Off-trade_LOW.pdf#page=22) prints the individual can, selling unit and outer tray codes alongside each other. Use it for identity. Its wholesale prices do not establish supermarket prices.

| Ultra White | Retail GTIN | Combinations that satisfy exactly eight cans |
| --- | --- | --- |
| [500 ml can](https://beepr.dk/products/5060337502290/monster-ultra-white) | `5060337502290` | Eight singles, or four with one four-pack |
| [4 × 500 ml](https://beepr.dk/products/5060751218142/monster-ultra-50-cl-4-pk) | `5060751218142` | Two packs, or one with four singles |
| [8 × 500 ml](https://beepr.dk/products/5060947547568/energidrik-8x0-5-l-monster-ultra) | `5060947547568` | One pack |

The carton of eight still contains cans marked with the first code. The tray containing three such cartons has yet another code, `5060947547575`. Store packaging relationships with count and evidence. A flat array of numbers loses the distinction. If the shopper specifies a sealed eight-pack, only the third retail line qualifies.

Beepr displayed 79 DKK for the eight-pack at Føtex and 15 DKK for a single at Netto in the pages consulted. Eight singles would cost 120 DKK, a 41 DKK difference before any fees or limits. These pages were crawled at different times. This illustrates the calculation and cannot establish the cheapest local purchase today. Check whether each price includes pant. Eight eligible half-litre metal cans carry [8 DKK refundable pant in Denmark](https://danskretursystem.dk/om-pant/pantmaerker-og-pantsatser/).

## What worked without an app or account

### REMA 1000

I fetched one [store 1 catalogue](https://cphapp.rema1000.dk/api/v1/catalog/store/1/withchildren), four [search pages](https://api.digital.rema1000.dk/api/search/products?query=&page=1&per_page=1000) and one [advertised-only search](https://api.digital.rema1000.dk/api/search/products?query=&page=1&per_page=1000&filter%5Bis_advertised%5D=1). These are observed application interfaces. I found no service commitment or blanket permission to redistribute their contents. Store 1 is a reference scope, with no evidence of local stock for a chosen branch.

| Check | Result at catalogue timestamp 2026-12-27 01:45 CET |
| --- | ---: |
| Distinct IDs in each full response | 3,963 |
| Same ID and identical barcode set across both | 3,963 |
| At least one candidate EAN-13 | 3,844 (97.0%) |
| Multiple candidates on one ID | 1,589 (40.1%) |
| Distinct candidates | 7,736 |
| Candidates shared across different IDs in this catalogue | 0 |
| IDs with a positive promotional quantity limit field | 108 |
| Advertised-only search results | 288 |
| Future price rows in unfiltered search | 259 |
| Future rows flagged campaign or advertised | 0 |

The screen follows [Priskurven's REMA source](https://github.com/KSiig/priskurven/blob/15ad499d38707ec63e6c3386cb335c26c4c45dcd/src/sources/rema.ts). It counts unique 13-digit strings with a valid check digit excluding prefixes 20–29. This deliberately misses short valid codes. It does not establish GS1 assignment, which code is current, or whether the codes are interchangeable. No energy drink named Monster appeared in this catalogue. Absence from the response cannot establish chain-wide absence.

Prefer the search view when it suffices. It includes `barcodes`, `is_available_in_all_stores` and dated `prices[]`. The catalogue has `bar_codes`, `pricing.normal_price`, `price_changes_on`, deposit and weight fields. Treat these as two views of the same retailer. Preserve raw validity timestamps and check date boundaries against [the shop](https://shop.rema1000.dk/) before normalising.

For example, SKU 63861 (Kohberg rugbrødsboller, 500 g) showed 12 DKK for the first six and 24.50 for each additional pack. Eight cost **121 DKK**, even though multiplying the headline price by eight gives 96. Its next price starts 2 January at 24.50 DKK. In this case waiting costs money. Do not equate any future date with a future discount.

### Daglige Priser

[Herover/heissepreise](https://github.com/Herover/heissepreise) has a public MIT codebase. GitHub reported its last push in August 2025, while the [live job log](https://dagligepriser.dk/data/log.txt) recorded successful fetches on 26 December 2026. A running job can outlive repository activity. The log listed seven successful fetches including the three below. It did not establish fresh Lidl or Nemlig data.

| Download | Historical rows | Present in latest list |
| --- | ---: | ---: |
| [Netto](https://dagligepriser.dk/data/latest-canonical.netto.compressed.json) | 10,795 | 4,498 |
| [Føtex](https://dagligepriser.dk/data/latest-canonical.fotex.compressed.json) | 68,564 | 15,818 |
| [REMA 1000](https://dagligepriser.dk/data/latest-canonical.rema1000.compressed.json) | 11,896 | 3,737 |

[The merge and export code](https://github.com/Herover/heissepreise/blob/ee40c5cdcf134f6eb20596cda027b7862c996c04/analysis.js) stores changes in price, quantity or unit. A change date is neither a fresh observation nor proof that every intervening day was covered. The latest list flag does not establish stock. The export lacks GTINs. [The Salling adapter](https://github.com/Herover/heissepreise/blob/ee40c5cdcf134f6eb20596cda027b7862c996c04/stores/salling-lib.js) selects the first store price in a result. Do not label it as a nationwide shelf price.

The following cases from the downloads above are useful for [testing the design](design.md).

* Føtex 84526, Ultra White 2 L, changed to 40 DKK on 10 July, 50 on 17 July and 58 on 30 September 2026. If confirmed as a four-pack, two at the July low would be 80 DKK. An eight-pack at 79 would already beat that particular historical deal. Verify the pack before combining.
* Føtex 158451 and 158452 had identical Strawberry Dreams names and 500 ml fields, at 21.95 and 58 DKK. The latter follows the 2 L price pattern. Flag suspected pack errors for review. Price similarity alone cannot prove the count.
* Netto 38707301-EA is simply a sugar-free 500 ml Monster. The label alone cannot distinguish White, Zero Sugar and other flavours. Føtex 124074 was a historical 4 L Ultra listing marked absent, despite its last recorded 79 DKK price.

## Code worth reading

| Project | What to reuse or investigate | Limits |
| --- | --- | --- |
| [KSiig/priskurven](https://github.com/KSiig/priskurven/tree/15ad499d38707ec63e6c3386cb335c26c4c45dcd/src/sources) | MIT TypeScript collectors for REMA, Nemlig, Lidl, Salling and individual Dagrofa stores. Source plus SKU is the observation key. | Salling adapters need per-chain configuration. This version does not extract Salling GTINs. |
| [MikkelVibe/Tilbudsfinder](https://github.com/MikkelVibe/Tilbudsfinder/tree/3f5166b0693601bd70d952f6751d2f818ee2ad4d/app/Scrapers) | [Salling client](https://github.com/MikkelVibe/Tilbudsfinder/blob/3f5166b0693601bd70d952f6751d2f818ee2ad4d/app/Scrapers/Salling/SallingCatalogClient.php) reads Føtex `active_gtin` and `gtins`, BilkaToGo EAN. [REMA matcher](https://github.com/MikkelVibe/Tilbudsfinder/blob/3f5166b0693601bd70d952f6751d2f818ee2ad4d/app/Scrapers/Rema1000/RemaOfferMatcher.php) handles ambiguous offers. | I found no repository licence. Treat as a reference. I did not verify live Salling fields or a matching Netto field. Several flyer collectors depend on Tjek. |
| [NJohansen/handle-mcp](https://github.com/NJohansen/handle-mcp/blob/3f57b3dc65413980eae5aa04326fbc5f74580815/docs/tools.md) | MIT Python client for REMA, Nemlig and BilkaToGo. Documents product search, offers and when to look up EAN on a detail page. | Its Nemlig and BilkaToGo search requires login. No need for carts, accounts or checkout in a price index. |
| [Tilbudstrolden](https://github.com/olgasafonova/tilbudstrolden-mcp) | Useful warning for anyone depending on eTilbudsavis. | On 22 December the author reported that Tjek blocked its offer access. [Tjek](https://tjek.com/apis-and-sdks) describes its API as customer-only. Avoid relying on unofficial access. |

The distinction is between published code, a working endpoint and permission to retain or redistribute the data. Track all three per source. [Salling's developer portal](https://developer.sallinggroup.dev/) is a separate access route. I could not verify a general Netto/Føtex price feed there.

For personal use, [Goma's MCP](https://goma.gg/ai-assistenter) already advertises upcoming offers, comparisons and history. [Prej](https://prej.dk/api/dokumentation) documents 25 free calls/day with seven days of history. [Its terms](https://prej.dk/vilkaar-api) restrict systematic copying and standalone redistribution. [Open Food Facts Open Prices](https://github.com/openfoodfacts/open-prices/blob/main/docs/guides/data.md) offers ODbL exports for international price observations. Check coverage and licensing before mixing data. The project name also overlaps this repository's working name.

## Reproduce the checks

Both Python 3.9+ scripts read local files only. Fetch into temporary storage. These URLs change over time, so record the source time and compare counts. For the 27 December run, search had four pages. Check `meta.pagination.last_page` on page one before fetching the remainder.

```bash
work=$(mktemp -d)
curl -fsSL --compressed 'https://cphapp.rema1000.dk/api/v1/catalog/store/1/withchildren' -o "$work/catalog.json"
curl -fsSL --compressed 'https://api.digital.rema1000.dk/api/search/products?query=&page=1&per_page=1000' -o "$work/search-1.json"
last=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["meta"]["pagination"]["last_page"])' "$work/search-1.json")
for ((page=2; page<=last; page++)); do
  curl -fsSL --compressed "https://api.digital.rema1000.dk/api/search/products?query=&page=$page&per_page=1000" -o "$work/search-$page.json"
done
python3 research/check_rema.py "$work/catalog.json" "$work"/search-*.json
for chain in netto fotex rema1000; do
  curl -fsSL --compressed "https://dagligepriser.dk/data/latest-canonical.$chain.compressed.json" -o "$work/history-$chain.json"
done
python3 research/check_history.py Monster "$work"/history-*.json
python3 research/check_history.py 84526 "$work/history-fotex.json" --changes 12
```

## Category search and scanning experiments

Use the same files as above. The category prototype covers two Danish product families. It is a test of the search design rather than a complete grocery taxonomy.

```bash
files=("$work/history-netto.json" "$work/history-fotex.json" "$work"/search-*.json)
python3 research/category_search.py 'apargessnitter' "${files[@]}"
python3 research/category_search.py 'asparges på dåse' "${files[@]}"
python3 research/category_search.py 'hakket oksekød' --max-fat 12 "${files[@]}"
```

The REMA data for 27 December and the Daglige Priser files for 26 December produced these examples.

* Seven listings matched cut asparagus. Føtex 54720 referred to both pieces and whole spears, so it went to review. Price per listed kg is provisional where drained weight is unknown. A broader preserved asparagus query also returns whole candidates. The files do not reliably distinguish cans from jars.
* The lowest plain beef candidate was Netto 11397477-EA (14–18%, 1 kg, 89 DKK). A 12% fat ceiling moved REMA 400172 (800 g, 76.95 DKK) to first place at 96.19 DKK/kg, with limited distribution. REMA 400466 includes 35% vegetables and other ingredients, so its 74.88 DKK/kg is ineligible. Føtex 160946 had 575 g in its name and 580 g in its structured field. Results cover the supplied files only, with no local stock verification.

The following separate prototype makes live requests to REMA DK. It accepts a typed or keyboard-scanner EAN-13, reuses same-day results and stores successful observations in the specified SQLite file. Refresh is a single pass, with no installed background job.

```bash
python3 research/price_check.py --db "$work/prices.db" 5740700987182
python3 research/price_check.py --db "$work/prices.db" 7312040017683
python3 research/price_check.py --db "$work/prices.db" --refresh
```

REMA's [Carlsberg barcode query](https://api.digital.rema1000.dk/api/search/products?query=5740700987182) returned four results including unrelated brands. Only one matched the barcode. [Absolut](https://api.digital.rema1000.dk/api/search/products?query=7312040017683) matched a 700 ml bottle at 99 DKK. In this snapshot 45 spirits and one shots listing sat under Kiosk, outside Drikkevarer. The experiment includes those categories without importing other kiosk products. [The Monster eight-pack query](https://api.digital.rema1000.dk/api/search/products?query=5060947547568) returned no results. A miss cannot establish stock status. Only the two exact hits were refreshed during testing.

## Salling barcode checks, 31 December 2026

The [føtex plus scanner](https://www.foetex.dk/om-foetex/foetex-app/foetex-plus/) can display an in-store price. For an exact barcode missing from the catalogue, PriceScout uses the same anonymous [product lookup](https://p-club.dsgapps.dk/api/cp/v2/productinfo?articleId=5741000119020&storeId=2230) for three fixed reference branches. The branch numbers came from the respective apps. The following observations of Pepsi Max 330 ml (GTIN `5741000119020`) verified the mapping.

| Branch | Price excluding pant |
| --- | ---: |
| Bilka 5253 | 6.89 kr |
| Føtex 2230 | 7.25 kr |
| Netto 7339 | 6.89 kr |

The Føtex response agreed with the app on barcode, internal article number, size and shelf price. The anonymous response only indicated `PANT`, so the adapter leaves the deposit amount unknown. It never uses the account-based article service or forwards phone headers.

The supplied Føtex directory identifies the lookup parameter as `vikingStoreId`. For example, Vanløse uses `2230` and has a separate `sapSiteId` of `1330`. A regional comparison of the same barcode returned internal article `84331100100` at all 12 stores. The table shows the raw price observations. Food Odense supplied neither a name nor a size, so the scanner would reject that result. The other 11 responses specified Pepsi Max 0.33 l.

| Format | Locations and Viking IDs | Price excluding pant |
| --- | --- | ---: |
| Føtex | Vanløse 2230, Fisketorvet 2205, Kalundborg 2216, Odense Vesterbro 2233, Skejby 2223, Aalborg 2232 | 7.25 kr |
| Food | Guldsmedgade 2201, [Odense 2103](https://p-club.dsgapps.dk/api/cp/v2/productinfo?articleId=5741000119020&storeId=2103) | 7.25 kr |
| Go! | Trøjborg 2385 | 7.25 kr |
| City | [Odense 2317](https://p-club.dsgapps.dk/api/cp/v2/productinfo?articleId=5741000119020&storeId=2317), Nørreport 2313, Islands Brygge 2316 | 7.95 kr |

The difference persisted within Odense and Copenhagen. This comparison covers one product on one day. It does not establish a general price rule for City or identify which shop supplied the catalogue's 7.95 kr observation. The scanner uses one regular store for a missing chain price and warns that local prices may vary. An existing fresh, exact public price skips the lookup. Checks run on demand and share a [daily limit and cache policy](../docs/local-beta.md). No branch price enters the scheduled catalogue.

## Additional sources used in the local beta

The [beta coverage table](../docs/local-beta.md) lists the December snapshot by seller. These are integration findings for a private installation. Public access to a page alone does not establish a redistribution licence.

* [Madpris API](https://madpris.gratis.dk/api-dokumentation) lists public product and history operations. PriceScout shares a daily budget between clients, keeps bulk and individual checks separate, and reads only individual seller observations with matching dates and codes. A merged group may contain several barcodes, or a store entry with none. At Føtex and BilkaToGo the product URL can provide a second join key for historical SKU records.
* [Tilbudsugen](https://www.tilbudsugen.dk/partner) publishes chain pages with an action to load all offers, including [SuperBrugsen](https://www.tilbudsugen.dk/partner/superbrugsen-122?tfsf=1). One response per selected chain contains richer offer and date information than the initial screen. [MineTilbud](https://minetilbud.dk/tilbudsavis/brugsen/) shows individual leaflet pages. Only selected catalogues with a public product feed are used. A single advertised bottle price can require buying six bottles. Records without reliable quantity terms stay out of automatic plans.
* At [SuperBrugsen Hammerum](https://wolt.com/da/dnk/herning/venue/superbrugsen-hammerum) and [Brugsen Høm](https://wolt.com/da/dnk/ringsted/venue/daglibrugsen-hm), the shelf name “Max 1500 ml - Pepsi” carries GTIN `5741000123676`. This was the same bottle as REMA 1000 SKU `213942`. The two delivery prices differed on 27 December. The importer requires a link to a visible item, the expected Danish venue and DKK. With explicit pant it verifies the net price against the displayed unit price. Local delivery records never establish a nationwide price. The same applies to the five sampled Wolt Market branches.
* [Coop Discountmatch](https://kampagner.coop.dk/discountmatch/) describes a marketing programme. We could not use it as an item-level feed. It provides no basis for substituting a competitor's observation for a Coop store.
* [Helsam](https://helsam.dk/collections/mad-drikke) provided a food collection. A further page returned HTTP 429 during exploration, so the import is limited to one page with backoff. [Motatos](https://www.motatos.dk/kategori/drikke) and [Nemlig](https://www.nemlig.com/tilbud) have selected public shelf observations. Watch expiry, order costs and the difference between a single price and a multibuy.

* [SPARtid](https://spar.dk/spartid) links participating grocery web shops. [SPAR Risskov](https://risskov.spar.dk/produkter/pepsi-max-24-stk-5741000139769) listed the Pepsi Max 24-pack as 792 cl for 69 DKK, with a limit of four per customer per day and a price of 117.95 DKK for subsequent packs. This is a local online observation from 27 December. The shop's own [drinks shelf](https://risskov.spar.dk/produkter/drikkevarer/sodavand-og-vand) has some erroneous unit labels. Do not silently interpret “50 LT” as “50 CL”.
* [Aarstiderne](https://www.aarstiderne.com/dagligvarer/mejeri/smor-aeg-haevemidler) displays both regular and membership prices. Keep the two quotations distinct. [Økologisk-Supermarked](https://www.okologisk-supermarked.dk/shop/foedevarer-tilbud-7344c1.html) shows pack amounts, displayed prices and stock information on its public shelves.
* The [Open Prices API](https://prices.openfoodfacts.org/api/docs) supports a Danish country and DKK filter. Its contribution data has [separate attribution and licence terms](https://openfoodfacts.github.io/open-prices/guides/data/). The beta keeps the data in a separate file and endpoint and only retrieves it weekly.

See [the adapters](../backend/sources) for parsers and cache policies. The normal way to inspect an existing download is to run `uv run --locked --extra agents python catalog.py --cached --preview` from `backend/`. This leaves the served catalogue unchanged.

## Checking retail labels

These checks were made on 27 December 2026. A label can identify a package without establishing the current price in a physical shop.

- The [REMA bottle](https://shop.rema1000.dk/varer/213942) and the [Nemlig bottle](https://www.nemlig.com/produkt/5003525) of Pepsi Max 1.5 l carry GTIN `5741000123676`. Nemlig's working product path is `/produkt/{sku}`. The [reader](../backend/sources/nemlig_codes.py) validates the canonical product and shelf description before it trusts structured data. It ignores suggested products on the same page. This allows other retailers to match a known bottle without treating all Pepsi variants as interchangeable.
- [Paradiso Aspargessnitter](https://www.nemlig.com/produkt/5024577) established 430 g total and 240 g drained on GTIN `5707381011230`. Use the 240 g for kg prices and minimum-weight lists. The [First Price tin at Sartorvet](https://www.sartorvet.com/aspargessnit-first-price.html) had 430 g but lacked equivalent evidence for the drained mass. Preserve the package size and withhold the kg calculation. The shipping weight in metadata cannot answer this question.
- A [Sartorvet tuna page](https://www.sartorvet.com/5741600702561-glyngore-tun-i-vand-150-g.html) contained SKU `5701018047418` on the purchase form and GTIN `5741600702561` in structured data. Both numbers pass checksums. The adapter rejects conflicting evidence. [Sartorvet](https://www.sartorvet.com/handelsbetingelser) can display trade and consumer prices together. For the First Price tin the price including VAT was 17.50 DKK. Keep the public consumer price.
- [Jware's rice shelf](https://jware.dk/produkter/online-supermarked/ris/) includes large pantry packs. See the [shopping terms](https://jware.dk/handelsbetingelser/). A large bag's kg price may make sense for a family even when the smallest package costs less. [Bevco](https://www.bevco.dk/collections/vodka) published individual bottle sizes and litre prices. Some [coffee cards](https://www.bevco.dk/collections/kaffe) gave a volume unit for an amount that matched 100 g. Use the printed mass and price to calculate the kg comparison.
- Chain filters follow the published [Coop](https://coop.dk/butikker/), [Salling Group](https://sallinggroup.com/kaeder-butikker) and [Dagrofa](https://www.dagrofa.dk/kaeder/) groupings. Selecting a chain does not turn a delivery quote into a shop price.

### White Monster in the December flyers

The [MENY](https://www.tilbudsugen.dk/single/11448092), [SPAR](https://www.tilbudsugen.dk/single/11441829) and [Min Købmand](https://www.tilbudsugen.dk/single/11446555) ads showed white Monster Ultra alongside Original. They advertised 8 × 500 ml at 79 DKK plus pant through 31 December. At [one krone per eligible can](https://danskretursystem.dk/om-pant/pantmaerker-og-pantsatser/), that is 87 DKK at checkout. Eight loose cans at 10 DKK each would cost 88 DKK with the same deposit. The [review record](../shared/dk-flyer-reviews.json) binds the pictured flavour to these specific ads. It is a useful lead for a shopper who can check the shelf. It provides no stock guarantee or transferable barcode.

### Local shops and pantry foods checked on 27 December 2026

[SPAR Kastetvej](https://kastetvej.spar.dk/), [SPAR Glostrup](https://glostrup.spar.dk/), [Min Købmand Rødovre](https://rodovre.minkobmand.dk/) and [Min Købmand Blans](https://blans.minkobmand.dk/) use a similar public product-card layout to SPAR Risskov. Each branch has its own channel, prices and limits. Retain the branch as part of the listing key even for identical barcodes. Rødovre and Glostrup fall under the København filter, Kastetvej under Aalborg and Blans under Sønderborg. A city filter groups nearby observations. It cannot confirm delivery to a particular address.

| Web shop and sample shelf | Consumer price basis |
| --- | --- |
| [Pandasia](https://pandasia.dk/vare-kategori/ris/jasmin-ris/) | [DKK including VAT](https://pandasia.dk/handelsbetingelser/) |
| [WakuWaku](https://wakuwaku.dk/kategori/dagligvarer/ris/) | [Consumer prices and delivery terms](https://wakuwaku.dk/handelsbetingelser/) |
| [Vietnam Supermarked](https://vietnamsupermarked.dk/vare-kategori/asiatiske-ris/) | [Prices include VAT and packaging](https://vietnamsupermarked.dk/handelsbetingelser/). Require the VAT-inclusive suffix in the price block. |
| [Den Kinesiske Købmand](https://www.denkinesiskekoebmand.dk/ris) | [DKK including VAT unless marked](https://www.denkinesiskekoebmand.dk/handelsbetingelser). Only unambiguous single prices are admitted. |
| [Saigon Marked](https://saigonmarked.dk/collections/dagligvarer) | [Consumer terms](https://saigonmarked.dk/pages/handelsbetingelser). Check cartons such as 30 × 70 g against a 2.1 kg total. |
| [SMAU](https://smau.dk/vare/basmati-ris-1-kg/) | [Aarhus shop and pickup terms](https://smau.dk/handelsbetingelser/). These are local web prices. Stock and ability to order online are unknown. |

### Public membership prices

The [public membership cards](https://medlem.coop.dk/medlemsfordele/medlemstilbud/medlemstilbud/) give the store logo, dates and separate buying and reference prices. [Coop's explanation](https://medlem.coop.dk/medlemsfordele/medlemstilbud/) lists Kvickly and SuperBrugsen. On 27 December 2026 a 750 ml bottle of 1000 Stories was advertised at 79 DKK for members and 99 DKK for other shoppers. The printed 105.33 DKK per litre corresponds to the member price. A third-party row labelled the other amount as a member price. The importer drops such conflicting rows and keeps the primary card.

[Netto+](https://netto.dk/netto-plus/) showed five public membership promotions on the same day, including 99 g KitKat at 20 DKK. In each case the visible member amount matched the DKK value in the page metadata. They were marked as mixed offers. Their example sales codes do not establish which SKU a shopper can buy. [Bilka Plus](https://www.bilka.dk/plus/) and [Føtex Plus](https://www.foetex.dk/om-foetex/foetex-app/foetex-plus/) explain their programmes but the pages checked did not provide comparable item prices.

### Sources left out of the import

On 27 December 2026, a spot check of [SpisSmart's Brugsen table](https://spissmart.dk/tilbud/brugsen/) found a plausible same-price name match for 71 of 72 offers already in the local catalogue. The remaining entry was a bouquet. Package sizes and conditions still need checking against the original adverts. The table paired 89 DKK with 33 cl beer where [Brugsen](https://brugsen.coop.dk/) specified 15–18 containers. The [Bilka table](https://spissmart.dk/tilbud/bilka/) also listed 9 DKK for 1.5 litre Pepsi Max, while [the dated Bilka offer](https://www.tilbudsugen.dk/single/11464187) and Hverdag both indicated 8 DKK. Leave these tables out to avoid duplicate offers, conflicting prices and misleading unit costs.

On the review date, [Alledagligvarer](https://alledagligvarer.dk/agents/) described agent use, [Prej](https://prej.dk/api/dokumentation) required an API key and restricted ingestion, and [Goma](https://goma.gg/ai-assistenter) described an authenticated integration. [Supermarkedspriser](https://supermarkedspriser.dk/data) provided aggregate shopping-basket data. None of these sources was used to populate the local catalogue.

### Drink pricing and packaging checked on 27 December 2026

[These allowlisted pages](../shared/dk-drink-pages.json) use a daily cache with a 20-hour minimum age, 13 seconds between requests to a single shop and a host pause on errors. A refusal pauses that shop for at least 48 hours and honours longer Retry-After values. The one available Købogspar record was captured before rate limiting. The importer takes a single in-stock DKK offer per SKU or variant. A verified empty shelf or unavailable product replaces its old prices. An included pant amount is subtracted before comparing litres.

| Shop | Pack evidence | Shopping terms |
| --- | --- | --- |
| [JustMore](https://justmore.dk/energidrikke) | A [Monster Ultra order](https://justmore.dk/Monster-Ultra-50cl-daase---pris-inkl-pant) was 24 cans at 20 kr. including 1 kr. pant each. PriceScout compares 456 kr. before pant. | Use the minimum quantity and price with VAT from both displays on the shelf. Ignore unquantified volume discounts. [Terms and delivery](https://justmore.dk/handelsbetingelser). |
| [Købogspar](https://koebogspar.dk/products/monster-ultra-white-500ml) | One 500 ml White Monster cost 14.95 kr. including 1 kr. pant. The two offer records match the visible price and variant. | Compare 13.95 kr. per can before [delivery](https://koebogspar.dk/policies/terms-of-service). |
| [Bodyman](https://www.bodyman.dk/24-x-monster-energy-ultra-50-cl/FP8765-4R.html) | The White case is 24 × 500 ml. The page explicitly says it has no Danish pant. Other listings without that statement keep an unknown deposit. | Follow the variant URL and SKU. A case barcode and a single-can barcode cannot be assumed interchangeable. [Terms](https://www.bodyman.dk/generelle-vilkaar.html). |
| [MX Eventudlejning](https://mxeventudlejning.dk/pepsi-max-24x33cl-pant/) | The listed price for 24 cans of Pepsi Max was 120 kr. plus 24 kr. pant. | Section 3 of the [terms](https://mxeventudlejning.dk/betingelser-vilkaar/) covers purchase without hire. [Glostrup pickup](https://mxeventudlejning.dk/afhentning-returnering/) needs scheduling. Delivery and weekend charges may apply. |
| [Skafte](https://skafte.dk/sodavand/pepsi-cola) | The [24 cans](https://skafte.dk/sodavand/pepsi-cola/pepsi-max-daase) and [24 bottles](https://skafte.dk/sodavand/pepsi-cola/pepsi-max-24x33cl) each hold 7.92 l. Pant was 24 kr. and 36 kr. respectively. | Use the complete VAT-inclusive price and deposit for each case. Skip packages with an additional packaging charge. [Free collection in Brøndby](https://skafte.dk/levering-afhentning). |
| [Fadøl’s Lageret](https://www.fadoelslageret.dk/vare/pepsi-max/) | Count, individual volume and added pant are printed separately. Match them to a single VAT-inclusive price. | [Grindsted ordering and delivery](https://www.fadoelslageret.dk/information/handelsbetingelser/). A special order may have a lead time. |

The [reviewed packaging evidence](../shared/dk-drink-labels.json) identifies the [sleek can](https://checkout.7-eleven.dk/pepsi-max-33-cl-sleek-can/) and the [12-bottle](https://digitalassets.sallinggroup.com/image/upload/e_trim:2/b_white,c_pad,e_sharpen:80,f_auto,q_auto,w_690,h_690/87ada77b6119943a1db0195358bc2321) and [24-bottle](https://www.nemlig.com/produkt/5605602) cases. The count, volume, GTIN and flavour must all match. [Dansk Retursystem](https://danskretursystem.dk/om-pant/pantmaerker-og-pantsatser/) lists 1 kr. for Pant A and 1.50 kr. for Pant B. The [12-bottle listing on Wolt](https://wolt.com/da/dnk/copenhagen/venue/wolt-market-kbh-roskildevej/pepsi-max-12-pak-pet-itemid-19674d57c569bbccc997639e) reported 12 kr. The expected deposit is 18 kr. Keep each store's stated figure, flag the discrepancy and avoid propagating the conflicting amount.

### Checking a case against a single-bottle volume

For Salling SKU `72937` the [product photograph](https://digitalassets.sallinggroup.com/image/upload/e_trim:2/b_white,c_pad,e_sharpen:80,f_auto,q_auto,w_690,h_690/f3c7a77343bded9082568474accb5630) shows 24 PET bottles of Pepsi Max. The 27 December 2026 [Madpris](https://madpris.gratis.dk/api-dokumentation) record for `5712873158317` gave 330 ml, 105 kr. and 13.26 kr./l. That rate agrees with the catalogue total of 7.92 l. The 330 ml refers to each bottle. The estimated 36 kr. deposit is separate.

An integer multiple suggested by a unit price needs corroboration. A retailer's own catalogue total, an independent matching barcode or a [reviewed photo](../shared/dk-salling-packs.json) can supply evidence. Reviews bind the SKU, barcode, count, volume and photo. The [Royal Pilsner listing](https://www.bilkatogo.dk/produkt/royal-pilsner/138631/) had a [Thor photo](https://digitalassets.sallinggroup.com/image/upload/e_trim:2/b_white,c_pad,e_sharpen:80,f_auto,q_auto,w_690,h_690/aad58388c209638feb8ee35ef77bcf7d). Leave that case unresolved. Glass bottles sold in a crate may carry a separate charge for the crate.

### Regional grocery prices

Use the [public Danish venue directory](https://wolt.com/sitemap/venues/dnk-1.xml) to locate a shop and check its public menu. [MENY Silkeborg](https://wolt.com/da/dnk/silkeborg/venue/meny-silkeborg) and [MENY Roskilde C](https://wolt.com/da/dnk/roskilde/venue/meny-roskilde-c) are separate local sellers. The [branch registry](../shared/dk-wolt-branches.json) records the exact city and shop identifier for additional locations. Accept only the named seller in Denmark with prices in DKK and an allowlisted food or drink shelf. Retain the delivery platform as the channel. The listing cannot establish a walk-in price or whether the delivery area covers a particular street.

[Min Købmand Slagelse](https://wolt.com/da/dnk/slagelse/venue/min-kobmand-slagelse) and [Hasle City Supermarked](https://wolt.com/da/dnk/aarhus/venue/hasle-city-supermarked) used a different menu layout. The storefront contains the complete item list. Map only the explicitly listed item IDs of selected grocery shelves and use a real shelf link on the same storefront. A partial response still needs individual visible item links. This saved eleven requests during the first Hasle import and avoids an extra 25 page requests across both shops on a regular refresh.

[Cola](https://www.nemlig.com/kategori/drikkevarer/sodavand/cola), [minced beef](https://www.nemlig.com/kategori/koed/oksekoed/hakket-oksekoed) and [alcohol-free beer](https://www.nemlig.com/kategori/drikkevarer/oel/alkoholfri-oel) repeated items already present on Nemlig's parent shelves in this sample. The [tinned vegetable shelf](https://www.nemlig.com/kategori/ris-pasta-konserves/konserves/groentkonserves) exposed 25 additional items among 70 on display. The adapter checks for a crowded parent shelf and an actual link to a selected food category. It verifies the nested category key before using the public HTML.

### Manufacturer packaging records

The [January 2026 retail catalogue from Carlsberg Danmark](https://shop.carlsbergdanmark.dk/-/media/DK/PDFs/Prislister/2026/Prisliste-Januar-2026_Off-trade_LOW.pdf#page=15) distinguishes an individual bottle or can from the retail multipack. The two can have different GTINs. The separate EDI column can describe a shipping case or pallet. We recorded only the consumer pack facts in [dk-supplier-packs.json](../shared/dk-supplier-packs.json). A match requires agreement with the store's brand, volume, count and any declared container. The supplier's wholesale prices play no role in the price comparison.

- Coca-Cola Zero cans `5740700982972` and six-packs `5740700982958` appear on page 15. REMA 1000 also lists older barcodes `5740700998485` and `5740700992605` for the same respective formats, supported by the [January 2018 catalogue, page 10](https://carlsbergdanmark.dk/media/1uchzm4q/prisliste-off-trade-jan-2018.pdf#page=10). We require every barcode on each listing to describe that particular format.
- [Page 19](https://shop.carlsbergdanmark.dk/-/media/DK/PDFs/Prislister/2026/Prisliste-Januar-2026_Off-trade_LOW.pdf#page=19) distinguishes Coca-Cola Zero 1.5 l `57095967` from the caffeine-free version `57112923`. A shop name contradicting its barcode remains visible with a warning.
- [Pages 22 and 23](https://shop.carlsbergdanmark.dk/-/media/DK/PDFs/Prislister/2026/Prisliste-Januar-2026_Off-trade_LOW.pdf#page=22) distinguish the single, four-pack and eight-pack of Monster Original and Ultra White, and the 568 ml Mega cans. [Monster's Danish catalogue](https://www.monsterenergy.com/da-dk/products/) and [Lando Norris product page](https://www.monsterenergy.com/da-dk/energy-drinks/monster-energy/lando-norris-zero-sugar/) document zero-sugar variants. The name “Monster Energy” alone cannot establish Original.
- [Jware's product page](https://jware.dk/produkt/faxe-kondi-0-kalorier-6-pk-33-cl/) confirms Faxe Kondi 0 kalorier for `5741000129630`. The shorthand “Faxe Kondi 0 6X33 CL” includes a separate zero before the pack count. “Faxe Kondi 0,5 L” gives a bottle volume alone.

### Checking measurements for local listings

The same barcode can appear with a total weight on one shelf and a drained weight on another. The [reviewed labels](../shared/dk-drained-weights.json) record the source and both amounts. [Bonduelle](https://www.bonduelle.dk/produkter/p/majs-1-x-150-g/03083680664745) gives 140 g drained for 150 g of corn. The [three-pack](https://www.delitea.se/bonduelle-majs-3-pack) has its own barcode and 420 g drained in total. [Amanda](https://amanda-seafoods.dk/forbruger-produkt/tun-1/) and [Glyngøre](https://wolt.com/da/dnk/copenhagen/venue/meny-nordhavn/glyngore-tun-i-vand-msc-itemid-e5c4812de416cac1f692f1e1) list 105 g drained in 150 g tins of tuna in water. [Lykkeberg's product catalogue, page 5](https://www.lykkeberg.com/wp-content/uploads/2023/08/Produktkatalog_DETAIL_DK_Uden-MSC_2023.pdf#page=5) gives 160 g in 370 g jars for two herring varieties. A Wolt description can also supply both explicit weights. Exclude the outer packaging and avoid guessing when weights or dish names disagree. For instance, [Skipper dildsild](https://wolt.com/da/dnk/holstebro/venue/spar-holstebroo/skipper-dildsild-bidder-itemid-0637cf28eb02e04b837eac66) lists 600 g and 230 g drained. Keep a conflicting 225/570 title out of unit comparisons.

Some Wolt partner prices were quoted per kg on a drink shelf. Keep the original value and withhold the unit price until another listing on the same exact barcode supplies an unambiguous volume. A 565 g package cannot establish 500 ml. Two [raspberry](https://erhverv.aarstiderne.com/dagligvarer/juice-saft/juice-most/able-hindbarbrus) and [blueberry](https://www.aarstiderne.com/dagligvarer/nytaar/bobler-vin-cocktails/able-blabarbrus) drinks are 75 cl. [Teedawn Wheat Dreams](https://www.strandgaarden24.dk/collections/alle-aktive-varer/products/teedawn-wheat-dreams-0-0) is 500 ml. Correct a tenfold difference only for those reviewed barcodes with the expected pant and an independent volume. When an apparent single-can volume conflicts with the pant on a multipack, require another shop to confirm the package count, can size and total on that barcode.

## Direct Føtex and Bilka editions, 27 December 2026

The [Føtex weekly page](https://www.foetex.dk/foetex-avis/) and [Bilka weekly page](https://www.bilka.dk/bilkaavisen/) linked public HTML editions with printed page text. One request per edition supplied all pages. The local adapter keeps checked offer facts. It makes no per-product requests. The page number refers to the viewer position.

- [Føtex page 16](https://avis.foetex.dk/naeste-uges-avis/uge-53/?page=16) places two Plus amounts between or after ordinary offers. The 700 g bag of baby potatoes costs 18 kr. or 16 kr. with Plus. The 200 g Bimi offer costs 22 kr. or 20 kr. with Plus. Each price was checked against its printed kg rate.
- [Føtex page 28](https://avis.foetex.dk/naeste-uges-avis/uge-53/?page=28) prints Monster as a group offer. The user's dated app screenshots supplied flavour evidence. The cover excludes føtex Go and føtex City and limits the range at føtex food.
- [Bilka page 34](https://avis.bilka.dk/bilka/aviser/bilka-2026/uge-53-food/?page=34) lists a 2 × 100 g dessert for 28 kr. The total is 200 g at 140 kr./kg. The decimal punctuation differs from the Føtex edition.

## Bacardi comparisons, 27 December 2026

Føtex and BilkaToGo item 40561 identify Carta Blanca white rum, 70 cl, with GTIN 5010677013147. REMA 1000 item 510501 explicitly names Carta Blanca 37.5% and supplies that code alongside 5010677014205. Netto item 86011300010-EA says “Bacardi · Hvid rom” and has a suggested match from Madpris. [Netto’s indexed offer](https://www.tilbudsugen.dk/single/11460974) names Carta Blanca at the same size and price of 75 kr. The Netto link is an inference for comparison. Preserve the suggested status for barcode searches.

The cached Føtex flyer for 27–31 December (week 53, page text 26, “Spiritusmarked”) advertises several drinks at 89 kr across 50–150 cl. The [Bacardi](https://www.tilbudsugen.dk/single/11458569) and [Baileys](https://www.tilbudsugen.dk/single/11458571) records use the upper bound. Leave those sizes unknown unless corrected by the source.

## Everyday search checks

The [Coop sales ranking reported by Detailfolk](https://detailfolk.dk/detailnyheder/coop_de_10_mest_solgte_fdevarer_i_2015.html) covers ten foods sold in Coop stores in 2015. [Coop Analyse](https://coopanalyse.dk/analyse/02_678-bananer/) also identifies bananas as a high-volume product in its 2023 sales. Treat the ten queries as a historical Danish test set. Current nationwide popularity remains unknown.

### Reproduce the benchmark

Run from the repository root with a local catalogue. The optional [Hverdag offer archive](https://github.com/mmelkersen/hverdag/blob/main/site/data/history/tilbud-2026.json) contains structured records from Netto, Føtex, Bilka, REMA 1000 and 365discount. Keep the downloaded file locally for repeatable comparisons. The upstream file changes over time.

```sh
mkdir -p data/benchmark
curl --fail --location --skip-existing https://raw.githubusercontent.com/mmelkersen/hverdag/main/site/data/history/tilbud-2026.json -o data/benchmark/tilbud-2026.json
(cd backend && uv run --locked --extra agents python audit_search.py \
  --history ../data/benchmark/tilbud-2026.json \
  --report ../data/benchmark/results.json)
node frontend/audit-search.mjs
```

Omit the download and `--history` for current offers alone. Save the report under a separate name and pass its path to `--baseline` on the next run. The comparison lists changed top-five IDs and fails on newly empty searches. Use the same snapshot to isolate ranking changes. Check for expired promotions when comparing different days.

### What the checks measure

The 436 queries include the ten Coop categories above plus [426 fixed cases](dk-queries.json). They cover 90 category searches, 79 alternate spellings and translations, 28 pack requests, four reviewed product groups, 168 searches drawn from Tilbudsugen titles advertised by at least four chains on 27 December 2026, and 57 queries for recurring archived titles. Keep the cases fixed between runs. The December sample includes seasonal products.

The Python check uses in-store prices without membership on the snapshot day. It checks group prices and sizes, tracks missing advertised offers and reports empty searches separately. Matching shelf and ad evidence may collapse when store, product family, measurement, price and terms agree. The Node check runs the frontend search functions and compares counts and the first five grouped IDs against the report. Agreement does not guarantee relevance.

Historical replay uses the Hverdag adapter on batches of expired offers sharing a start date. Each title counts once per chain and ISO start week even if the feed repeats it. The report lists recurring titles for future review. It checks whether the expected title can be retrieved, without inferring which variants were included or adding old prices to the shopping catalogue.

On the 27 December snapshot, 434 searches had current hits. The 500 g minced beef and K-Salat pålægssalat searches were empty. The replay covered 13,137 expired records starting 17 September through 24 December 2026 and retrieved all 620 expected title, chain and week combinations. This partial autumn and winter sample cannot establish annual seasonality or sales volume.

When combining shelf records, a suggested code needs a matching label in a coded record from the same seller plus confirmation of the code at another seller. A multi-code listing needs one unambiguous product group and an independently matching label. Both checks require matching pack measurements and reject known variant conflicts. These links affect browsing only.

### Direct collection checks on 28 December 2026

[BilkaToGo's category sitemap](https://www.bilkatogo.dk/sitemap-categories.xml) links public shopping pages, including [carrots](https://www.bilkatogo.dk/kategori/frugt-og-groent/groentsager/kartofler-og-rodfrugter/guleroedder/) and [cola](https://www.bilkatogo.dk/kategori/drikkevarer/sodavand/cola/). The anonymous browser loads prices by branch. The first page in each of twelve departments yielded 366 results. For example, Arla sødmælk varied between 8 and 13.60 DKK. The adapter requires agreement across in-stock branches, checks the printed unit rate, excludes complex campaigns and preserves caps. A previous listing also needs the same SKU, label and pack. The original source remains available for unmatched rows. No BilkaToGo observation becomes a Bilka, Føtex or Netto shelf price.

Run the frontend npm install and provide Chromium on PATH or set `CHROMIUM`. The collector waits five seconds between pages. It replaces its cache only after the whole pass and backs off on throttling. Prices are eligible through the next calendar day.

[Netto](https://netto.dk/netto-avisen/), [Kvickly](https://kvickly.coop.dk/avis-pdf/), [SuperBrugsen](https://superbrugsen.coop.dk/avis-pdf/) and [Brugsen](https://brugsen.coop.dk/avis-pdf/) provided downloadable PDFs. [365discount](https://365discount.coop.dk/365avisen-pdf/) returned 404 for its linked edition. Keep its other sources enabled. Install Poppler's `pdftotext` on PATH, set `PDFTOTEXT` or provide `data/bin/pdftotext`. The adapter uses the public download action, validates the file origin and caches only parsed facts per edition. It ignores pages with membership or weekday restrictions. A metric size and unit price must reproduce a printed amount within rounding tolerance. Netto sometimes joins unrelated words, so its text only corroborates existing ads. Coop can supply independent listings. The printed Brugsen edition extended into January. An existing shorter campaign keeps its original dates.

The extra delivery categories at [SuperBrugsen Hammerum](https://wolt.com/da/dnk/herning/venue/superbrugsen-hammerum) and [Brugsen Høm](https://wolt.com/da/dnk/ringsted/venue/daglibrugsen-hm) include baby food, spreads, desserts and household supplies. These apply only to the named Wolt locations.

The search benchmark now reports `source_impact` before duplicate suppression. It counts surviving stores for each query after dropping each aggregator and all five together. This measures listing availability on a saved snapshot. It does not simulate losing aliases, codes or history imported previously.

[SuperBrugsen’s interactive flyer](https://superbrugsen.coop.dk/avis/) and [365avisen](https://365discount.coop.dk/365avis/) use Incito publication IDs. On 28 December 2026 both landing pages loaded, but the embedded requests returned HTTP 401 during anonymous browser checks. The PDF reader takes IDs only from the separate ShopGun wrapper. The stores table and current Coop flyer listings link to the public interactive pages for manual checks. These links follow the current edition and do not establish which individual products are included.

### Online availability at BilkaToGo and Nemlig, 2 January 2027

The [public PriceScout catalogue](https://pricescout.herogamers.dev/api/v1/catalog?compact=true) for 2 January included eight BilkaToGo æbleskiver listings at 5 kr. Madpris had observed those prices on 31 December. Seven were marked down and six led the home ranking. Each SKU carried the missing flag in the [Daglige Priser feed](https://dagligepriser.dk/data/latest-canonical.bilkatogo.compressed.json). The secondary import had filled those gaps.

I opened an [anonymous BilkaToGo list of those eight packs and one control](https://www.bilkatogo.dk/s?pl=id%2080600,108667,144536,88307,108668,88308,108666,180044,40065). The retailer's product numbers and labelled barcodes matched the PriceScout listings. All eight packs said **Udsolgt**. Every `storeData` entry for those packs reported `inStock: false`, including location 1655. The control reported stock at 13 of the same 18 locations. A second list of 36 other secondary prices returned 31 matching products. Four had no stock, 27 had stock somewhere and five were absent. Absence from either feed cannot establish a sellout.

The [collector](../backend/sources/bilkatogo.py) reads stock independently of whether a category price qualifies. It also checks up to 20 public lists of 36 secondary-only SKUs per pass, prioritising reductions. Only public catalogue product numbers enter those lists. The shop loads its own anonymous search results. No app login, personal barcode history, search terms or shopping state are needed. Both passes reuse files for 20 hours, space page visits by five seconds and share a pause of at least 48 hours after a refusal. Longer retry instructions take precedence. An incomplete set of stock flags is inconclusive. The importer accepts observations from the catalogue date or the day before and checks the price date and any matching barcode before removing a listing. Stock changes never change the price date.

An offline replay removed the twelve confirmed sellouts from 97,323 current listings. Every retained price and observation date stayed the same. The resulting home feeds had no BilkaToGo æbleskiver.

On the cached [Nemlig](https://www.nemlig.com/tilbud) shelves for 29 December, a single SKU could appear under both `Available` and `SoldOut`. Previously, the offers page could override a more recent stock report. Using the latest explicit status removed 56 of 6,281 listings. All 6,225 retained rows were identical. Neither online feed establishes physical shop stock.

### Product photos and barcodes at BilkaToGo, 31 December 2026

The [BilkaToGo cola shelf](https://www.bilkatogo.dk/kategori/drikkevarer/sodavand/cola/) returned SKU `40065` for Pepsi Max 1.5 l. Its product details carried EAN `5741000123676`, the same code as [REMA 1000 SKU 213942](https://shop.rema1000.dk/varer/213942). REMA's search record provides small, medium and large versions of the same photo. The [BilkaToGo page for Kærgården Smørbar 200 g](https://www.bilkatogo.dk/produkt/sm-rbar/19721/) used Salling asset `6bada9f3-7af4-47f8-a538-27f1e12179b5`. The site's display URL added `t_DigitalAiLogo` to the transformation path. Madpris also supplied the same asset ID for Føtex and BilkaToGo. The image host alone cannot identify the price source.

The [browser collector](../backend/sources/bilkatogo.mjs) already receives these fields on its twelve category pages. It keeps the first product image URL and the card's `product_details` section. The [adapter](../backend/sources/bilkatogo.py) reads only the labelled EAN, checks the product ID when supplied and validates the code before matching. Two meat listings supplied six-digit numbers. These cannot establish a cross-store match. The existing price, unit, stock and campaign checks still apply. The collection interval is at least 20 hours with five seconds between pages. No product detail requests are needed during collection.

I replayed 323 cards from eleven shelves against the same cached retailer histories and Madpris observations. The separate cola check retained only a sample of the barcode evidence, so it is excluded from these counts. Both runs accepted the same 194 BilkaToGo prices. The direct fields increased listings with a barcode from 159 to 193 and those with a photo URL from 159 to 194. All 159 previous codes agreed. Prices, quantities, units, purchase limits and deposits stayed the same. These are sample counts for the online channel. A photo URL does not establish permission to redistribute the picture.

### Weekly eTilbudsavis offers, 31 December 2026

The [eTilbudsavis site](https://etilbudsavis.dk/) returned a category index and separate, paginated offers by publication from [Tjek](https://etilbudsavis.tjek.com/). Anonymous requests without device data used the default København market. The initial check covered 25 weekly editions at 12 grocery chains. A separate check using LET-KØB's saved public publication ID returned 34 usable offers for a thirteenth chain. The index also included seasonal and nonfood publications. A listing in the index alone gives no product prices or guarantee of complete national coverage.

An anonymous server check returned seven German grocery businesses and no Danish ones. A Danish language preference alone did not change that result. Specifying a fixed market in central København on both requests returned 16 Danish grocery businesses, 26 eligible weekly editions and five matching offers in a five-record sample from REMA 1000. The importer now sends this fixed market for every page.

The next REMA 1000 weekly edition returned 145 records. The [direct importer](../backend/sources/tjek.py) retained 113 grocery offers. Of these, 89 began on 2 January and 24 on 7 January 2027. The remaining 32 records were in other departments. Parallel print and interactive editions sometimes used different IDs for the same offer. Compare dates, sizes and price conditions before counting these as distinct offers.

An offline replay combined the 26 normalized weekly editions with earlier retailer caches. It produced 1,223 upcoming listings across 11 chains, including 50 app or member prices. Removing the overlapping Hverdag, Tilbudsugen, MineTilbud and shopping MCP caches left all 1,223 upcoming listings unchanged. Current listings fell from 80,382 to 73,897. The difference includes overlapping ads, specific variants and special campaigns. These counts describe the saved sample and cannot establish how many distinct products a fresh collection would lose.

The first replay included some ambiguous mix-and-match totals. One Bilka ad priced a choice of 80–250 g snacks at 36 kr. and printed a maximum rate for multiple purchases. The label alone gave no reliable count. The importer now excludes such deals unless it can check the count and price for the whole bundle. A føtex offer of two 230 ml sauces for 35 kr. matched the printed 76.09 kr. per litre.

The [local trial](../docs/etilbudsavis.md) reuses the index and completed editions for 12 hours. The interface can change, and the sample does not establish access to every campaign, a particular branch's stock or permission to redistribute the data.

### Matching retailer dates without an interactive feed

On 28 December 2026 both [365avis](https://365discount.coop.dk/365avis/) and [SuperBrugsen](https://superbrugsen.coop.dk/avis/) showed the validity period in HTML even when the interactive viewer returned no listings. The [365discount print landing page](https://365discount.coop.dk/365avisen-pdf/) carried the same edition ID as the 147 [Hverdag](https://github.com/mmelkersen/hverdag) offers. Its printed start was 27 December. The secondary feed used 26 December. The same discrepancy affected 199 Netto records before existing PDF checks.

The collector caches edition dates independently of the PDF download. It delays an early Hverdag start by one day only when the retailer, edition ID and end date match. This check runs before classifying offers as current or upcoming. The offer price still comes from its original source. No Incito document or credentials are needed for this check.

### Incito section evidence

A supplied 365discount section from the 27–31 December 2026 edition contained four offer cards. Each card paired an accessibility label ending in a DKK amount with nested text for the title, terms and printed price. The layout renders 79.95 as 7995 with superscript styling. The reader checks the printed digits against the labelled amount. It ignores unrelated page badges, including off-canvas pack sizes. Offer IDs identify adverts within an edition. The sample supplied no GTINs.

Use saved catalogue metadata and matching section response bodies only. Keep raw captures outside the repository. Omit headers, credentials and request logs. The section body lacks an edition identifier, so supply sections from one edition together. The publication layout containing embedded requests is unnecessary.

```sh
cd backend
uv run --locked --extra agents python -m sources.incito /tmp/catalog.json /tmp/section-*.json
```

Check the output and skipped count. Adding `--save` replaces that edition’s parsed evidence in `data/incito/`. Run `catalog.py --cached --preview` to check the resulting matches. This offline reader makes no network requests and only supports the observed three-text card structure. It matches existing ads by store, dates, title, price and membership, withholding conflicting sizes and limits. It leaves the original source and price intact. A match adds `incitoEvidence` with edition and offer IDs. Variable weights are price bases, and ranges remain unsized. In the first-page sample all four offers matched existing Hverdag rows. The remaining pages have not been evaluated.
