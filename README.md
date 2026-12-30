# PriceScout DK

A free Danish grocery comparison app for phones, desktop browsers and agents. This beta runs locally by default and supports self-hosting. Public prices require no account. There is no paid placement.

Want to add a store, fix a price or improve the interface? Read the [contributor guide](CONTRIBUTING.md).

- Search **Pepsi Max**, choose **Original** and **1,5 l**, then open a bottle. **Andre priser** distinguishes barcode matches from name and size suggestions. Choose **Samme stregkode** to see verified code matches only. A flyer may cover several variants. **Vis alle** expands the list.
- Choose **Samlet** in search to group the same pack across stores. Open the cheapest result to compare prices for that barcode. **Alle** brings back individual listings. The browser remembers the choice.
- Search **sukkerfri cola** or **energidrikke** and sort by **Kg / liter** to compare brands. Be more specific for a pack calculation. Try **24 dåser Coke Zero**, **6 Faxe Kondi 0 kalorier**, **8 Monster Original** or **9 Red Bull**. **Del pakkepriser** shares the individual drink count, size and optional packaging choice.
- Try **øl**, **IPA**, **øl 6 x 33 cl**, **gin** or **whiskey** with **Kg / liter**. In the beer results, **Alkoholfri** includes products marked 0.5%. **Kun 0,0 %** requires an explicit zero percentage on that seller's listing.
- On a product, open **Hvad koster flere?** to see how purchase limits and quantity discounts affect the total. In the [eight-bottle example](http://127.0.0.1:8765/?item=rema1000-213942&packs=8), try **Kun fysiske butikker**. If splitting the count saves money, **Læg begge i kurven** adds the two quantities in one step. Known pant appears separately. Dated future prices can go up as well as down.
- Try **9 White Monster** to compare single cans with an eight-pack plus one. **8 flasker Pepsi Max** lets you choose a bottle volume. For **Pepsi Max** at 330 ml choose **Emballage → Dåser** or **Flasker** to see how pant changes the amount at checkout. The calculator compares 1 to 48 drinks of one flavour and volume per seller. You can add the exact combination to the basket. Check the separate flyer section for offers covering multiple flavours.
- Try **hakket oksekød** with **Kg / liter** and a maximum fat percentage. **Aspargessnitter** also finds descriptions such as “snittet asparges”. Check whether the quoted weight includes liquid. **Jasminris** finds Jasmine Rice, while **risnudler**, **kokosmælk** and **sojasauce** have separate ingredient comparisons.
- **DK** controls stores, online or physical shopping, membership and optional local delivery prices. While searching, **Vis kun butikker med fund** shows which shops have matching results, including any you have unchecked. The number beside each seller counts individual listings before grouping. Use a shortcut for Coop, Salling or Dagrofa, search a shop by name or press **Kun** to select just one. Choose a city to include local Wolt, SPARtid, Min Købmand Klik & Hent and pickup listings. Drinks are also available for advance order near Glostrup, Brøndby and Grindsted. No geolocation is needed.
- Under **Prishistorik**, tap **Prisfald måned for måned** on a long series. Choose a month to inspect recorded drops and their lows in each year. Sparse histories have no calendar. The app keeps estimates separate from dated offers.
- Save a product with the heart. Go to **Gemte → Sæt prisønske** to set a price per pack before pant and delivery. A badge shows when a selected shop meets your target for that listing or a matching barcode. The check runs on the device while you use the app.
- **Kurv** compares your chosen listings against one shop, two shops and a split where possible. Checked-off purchases stay put. Totals show known deposits separately and include any delivery or travel costs you set. Historical lows need not have occurred together.

## Best offers right now

Clear the search box and choose **Best**. Each card shows a marked offer, its recorded 30- or 90-day low, the number of comparable shops and the saving against the next cheapest selected shop for one pack before fees and deposits. Tap a card to check other stores, conditions and history. **All offers** keeps the broader feed available and opens automatically with only one shop selected.

Cards compare today with the previous 90-day low, using a labelled 30-day comparison if only recent data exists. The next line counts tracked days at or below a nearby price. We use the highest observed price where buying today saves at most 10%, or the previous low if today beats every price by more than 10%. For example, a 9 kr. deal might show **≤ 10 kr. · 21 of 86 tracked days**. Read the timeline left to right through yesterday. Tall green bars mark those days, short grey bars mark higher prices and gaps mean missing observations.

The ranking requires a unique lowest price and matching pack sizes with one shared unrestricted barcode. It excludes stale prices, preorders and uncertain variants. Ordinary shelf prices can be comparison points. Shop, area, channel and membership filters still apply.

For each observed date we take the lowest recorded price across matching listings, excluding today and leaving gaps unfilled. At least three dates are required, including one in the last month. A 90-day low needs evidence older than 30 days too. Otherwise a 30-day low needs three dates in that window. The offer must beat the 90-day median. The score weights the percentage below that median at 60% and the percentage below the next shop at 40%, with a ten-point bonus for a 90-day low.

[Mobile example](docs/images/offers-mobile.png) · [Desktop example](docs/images/offers-desktop.png)

## Watch a price across stores

Search **hakket oksekød**, set a maximum fat percentage and choose **Følg søgning** (Watch search). Enter **80** and choose **Pr. kg**. Under **Gemte** (Saved), the card shows the cheapest current match, the pack cost and any cheaper announced match within your target. Leave the target empty to watch for a listing at any price. A listing does not guarantee local stock.

- Rules follow your current shops, channel and area. A member price must be allowed both when saving and when checking. A unit target requires a known quantity or piece count. Matches use one pack before fees and pant.
- Each matching search contributes one badge while the app is in use. No background messages are sent. Edit or remove a rule under **Gemte**.
- Under **Kurv → Prisændringer**, compare the remaining items at the same shops on announced dates. A complete total includes each shop’s fee once. A partial comparison identifies unpriced items and shows only known changes.
- Price history counts days at or below today’s price after five observed dates in the previous 90 days. Missing dates stay out of the count. Older change records still feed the chart.
- Open **Er der en fejl?** on a product to preview and copy a report. You decide whether to share it.

For quick searches from a desktop address bar, add a custom site search with the shortcut `ps` and URL `http://127.0.0.1:8765/?q=%s` in browsers that support keyword shortcuts. Try `ps pepsi max` while the local service is running.

[Mobile example](docs/images/alerts-mobile.png) · [Desktop example](docs/images/alerts-desktop.png)

## From a shopping list to a basket

Try **Kurv → Beregn fra liste**. Enter up to 30 lines or try the sample list. For example, paste the following.

```text
800 g hakket oksekød maks 12 %
2 l minimælk
10 æg
```

A leading quantity like `2 l` requests at least that much in whole packs. A trailing size like `minimælk 1 l` narrows the product search to that pack. Use `2 x` for two packs, `8 dåser` for eight cans or `8 flasker` for eight bottles. Check the names and purchase conditions, change a selection with **Skift vare**, then add a plan. The browser does the calculations locally. Missing lines are marked before you buy.

### Plan shopping across dates

With a list or basket, open **Kurv → Planlæg indkøb** (Basket → Plan shopping). Choose a deadline, budget, trip limit and minimum worthwhile saving. Click **Compare trips** to send the selected list, store filters and fee estimates to your local PriceScout API. It does not save the plan. This calculation needs the connected site.

Compare buying today with the recommended, cheapest and fewest-trip options. Each shop visit counts separately. The dated calculation excludes unconfirmed flyer variants, so it can differ from the offline estimate. Copy the dated plan or open each trip’s basket link. Prices refresh when the link opens.

[Mobile example](docs/images/trips-mobile.png) · [Desktop example](docs/images/trips-desktop.png) · [REST and MCP planning guide](docs/local-api.md#plan-a-week-of-shopping)

### Compare the cost of a trip

Use **Kurv → Fragt og transport** to enter a fixed estimate for a seller. You could include packing, delivery or the cost of driving there. Your basket and **Beregn fra liste** count this once per shop. The comparison ranks baskets before pant and also shows the payment with known pant. Unconfigured stores add zero. Check minimum orders, availability and checkout fees with the shop.

For example, the 27 December snapshot priced eight 1.5 l Pepsi Max bottles at 64 kr. at BilkaToGo and 89.06 kr. at REMA 1000 after its six-bottle limit. Entering a **hypothetical** 29.95 kr. pickup cost for BilkaToGo makes REMA cheaper by 4.89 kr. Each basket has 24 kr. in refundable deposits. Shared links keep the products and counts. They use the recipient's own estimates.

**Kurv → Sammenlign kurven** shows the lowest prices for 30, 60, 120 or 365 days. **Se priser og datoer** shows which stores and dates contributed. Compare the sum of individual lows with the cheapest date when every item had a recorded price. Past limits, discounts for buying several items, fees and pant are excluded from historical amounts.

## Take it shopping

PriceScout follows your device’s light or dark appearance. Open **DK → Tema** (English **Theme**) to choose light or dark. Returning to the system setting clears the local override. See the [mobile](docs/images/theme-mobile.png) and [desktop](docs/images/theme-desktop.png) previews.

Load [the app](http://127.0.0.1:8765/) on the host. On the same Wi-Fi use the private address printed by the launcher, or scan the QR code in **DK → Åbn PriceScout på telefonen** on desktop. Keep the computer awake.

A **Vis medlemspriser** button with a count appears when a search has matching member offers. This changes the same saved preference as **Butikker → Vis også medlemspriser**. Tap the button again to hide them. For linked regular and Plus prices, open the item to switch between the two and check the retailer’s flyer page and any store exceptions.

Open an item and press **Del**. The browser shares or copies a direct link such as [Pepsi Max at REMA 1000](http://127.0.0.1:8765/?item=rema1000-213942). The desktop QR button opens that item on a phone. With the Windows bridge running, **Del** and QR codes use the home-network address even on localhost. The link contains the listing ID. If you enter a quantity in **Hvad koster flere?**, sharing with the comparison expanded includes the count. Close the comparison for a plain product link. The recipient keeps their own filters and basket. Recently removed offers retain a label and a route back to search for 180 days.

After following an offer to another shop or a flyer, use **Tilbage** or the browser’s Back button to return to the last comparison. **Luk** closes the product view and returns to your results.

For multipacks, **Løse eller pakker?** compares individual drinks. Try [nine White Monsters](http://127.0.0.1:8765/?item=nemlig-5071552&pieces=9) or [24 Pepsi Max cans](http://127.0.0.1:8765/?item=spar-5741000139769&pieces=24&container=can). **Del pakkepriser** in search shares the selected quantity and packaging. From the product page, use **Del** or its QR code while the calculation is open.

Use **Kurv → Del** for a shopping list. The link or QR contains only the product IDs and counts still to buy. On the other phone, review the current prices and any unavailable lines before adding them. Scanning twice keeps the larger of the two counts. Checked purchases stay checked. The link is a snapshot, so later edits stay on the device that made them. Anyone with the link can read the items.

Once the catalogue has loaded, search, history, the basket and indexed barcode matching work in the open tab without the server. Keep that tab open outside Wi-Fi. On plain HTTP, **Scan** accepts a photo or barcode number. Live video needs a secure browser context. Pictures are decoded on the device. Missing codes can be checked explicitly when connected.

**Tjek hyldepris** on a product lets you compare the shelf label against prices for the same barcode and pack count. You can also save a price when a valid global barcode is missing from the catalogue. Review or delete these private observations under **Gemte → Mine hyldepriser**.

For a separate copy use **DK → Hent offlinekopi med min liste**. It embeds prices, filters, saved searches, favourites, price targets, shelf prices and your basket. **Hent kun kataloget** omits personal state. Open the downloaded HTML in a browser before leaving. Support for local HTML files varies on phones. Changes in a downloaded copy stay separate. Browser storage is specific to the address used. Offline copies omit product images.

Under **Butikker → Find butikker efter by eller postnummer**, enter a town or postcode. Expand a chain for addresses or select all matching chains. The search stays on the device. Only the chain selection and shopping channel are saved. The [Fødevarestyrelsen directory](https://www.findsmiley.dk/om-smiley/statistik-og-data/hent-smileydata) identifies registered addresses. Check opening hours, availability and local prices with the store.

## Privacy

Anonymous browsing uses no cookies. Optional sign-in sets a functional session cookie. PriceScout uses no advertising or visitor analytics. Local storage keeps shopping features you use, including your basket, filters, saved searches, saved items, shelf checks and fees. Clear site data to remove them. Personal offline copies are separate files. The local launcher disables routine HTTP access logs.

Product pictures load through the local server from selected public image hosts. The server may request the pictured product from its supplier without sending your browser cookies, search terms or page URL. Disable photos in **Butikker → Privatliv og produktbilleder**. Explicit missing-barcode lookups can send a barcode to Madpris. Following an external link opens the supplier’s site under its own policies.

## Try a collector without a full import

Run a synthetic Coop offer through the same parser as the catalogue from the repository root.

```sh
(cd backend && uv run --locked --extra agents pricescout collect dk.brugsen \
  --fixture packages/collectors/tests/fixtures/coop.html --day 2026-12-28)
```

Self-hosters can [load trusted collectors from a separate checkout](backend/packages/collectors/README.md#external-collectors) with `PRICESCOUT_COLLECTOR_PATHS`. A single uv project can register multiple modules and install locked dependencies in its own environment.

Self-hosters can [disable or replace collectors and restrict access by group](docs/collector-access.md).

The [collector guide](backend/packages/collectors/README.md) covers standalone installation, JSON Lines output, caching and adding a retailer.

## Start the beta

Tested with Python 3.13, uv, Node 24 and npm. From the project root, build the interface and create the initial snapshot. The first collection uses public sources and can take over an hour with all shops enabled. The optional SPARtid and Min Købmand reader uses the frontend's Playwright dependency and system Chromium. Set `CHROMIUM` to the browser executable if needed. Skip the collection command if you already have `data/dk.gz`.

```sh
(cd frontend && npm ci && npm run build)
(cd backend && uv sync --locked --extra agents)
(cd backend && uv run --locked --extra agents python catalog.py)
```

On WSL with systemd user services and localhost forwarding, use the Windows host's private IPv4 address and /24 subnet. Windows Python must be on the WSL path. The following address is an example.

```sh
./pricescout start 192.168.0.100/24
./pricescout status
```

Omit the address for localhost only. Use `./pricescout reload` to restart the API after backend changes and `./pricescout stop` to stop both processes. The launcher creates transient user services. It leaves boot and firewall settings alone. The Windows bridge binds port 8767 on that interface, accepts clients on the chosen private subnet and forwards GET and three bounded JSON POST routes. This is an unauthenticated beta for a trusted network.

For a manual start, run one FastAPI worker. On native Linux you can substitute your private LAN address if you want to serve the phone directly on port 8765. A direct bind does not add the Windows bridge's subnet filter.

```sh
cd backend
uv run --locked --extra agents uvicorn main:app --host 127.0.0.1 --port 8765 --no-access-log
```

Find the [interactive API](http://127.0.0.1:8765/docs), [OpenAPI document](http://127.0.0.1:8765/openapi.json) and [REST and MCP guide](docs/local-api.md) on the host. The optional `agents` extra enables the local MCP adapter and its integration check. The HTTP service also runs without that extra.

## Data and maintenance

On NixOS, import the [PriceScout module](docs/nixos.md) and set `services.pricescout.enable = true;` for localhost. Add `services.pricescout.url` for an HTTPS site with Caddy or nginx.

For an optional loopback origin behind Cloudflare Tunnel, see the [deployment and caching guide](docs/cloudflare.md).

The [local implementation notes](docs/local-beta.md) describe the snapshot, source coverage, change history, matching and refresh policy. The [design documents](docs/README.md) also cover a future multi-user service. Source caches, SQLite data and generated files stay out of version control. Check upstream permissions before publishing data.

One refresh runs after 10 am Copenhagen time while the API is running. See `data/collection.json` for the latest collection attempt, including active sources when it is running, and `data/catalogue.json` for published counts. Run the following in `backend/` to inspect or rebuild the cached data without another network collection.

```sh
uv run --locked --extra agents python catalog.py --cached --preview
uv run --locked --extra agents python catalog.py --cached
```

The preview writes `data/preview.gz`. A successful normal build replaces `data/dk.gz` and its compact companion. While visible, the app checks the local catalogue version about every ten minutes. Press **Opdatér priser** to get new prices in place. If you have left Wi-Fi and the request fails, previously loaded prices remain available. Calendar changes hide known expired offers even without a new import.

## Verification

```sh
cd backend
uv run --locked --extra agents ruff format --check .
uv run --locked --extra agents ruff check .
uv run --locked --extra agents ty check
uv run --locked --extra agents pytest -q
cd ../frontend
npm run check
npm test
npm run build
```

With the local service running and Chromium installed, run the shopping scenarios from the repository root. They use specific products from the December 2026 snapshot. Refresh their expectations when the underlying offers change.

```sh
(cd frontend && CHROMIUM="$(command -v chromium)" npm run test:browser)
(cd backend && uv run --locked --extra agents python verify_agent.py)
```

Pass `TEST_URL=file:///path/to/PriceScout.html` to `node check.mjs` to exercise a generic downloaded copy with networking disabled. The personalised offline test downloads and checks its own file.
