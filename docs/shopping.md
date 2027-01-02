# Shopping with PriceScout

[Open PriceScout](https://pricescout.herogamers.dev/) · [Project overview](../README.md)

PriceScout opens in English. Use the language selector beside **DK** to choose **Dansk** or **Automatic**. Automatic follows the first supported language in your browser. The examples below use English menus and Danish product names. Prices and availability vary over time.

## Search and compare

- **Scan** works with the camera, a photo or a typed number. It immediately compares current exact barcode matches across stores, even outside your shopping filters. Missing prices appear as providers respond. Expand **Local delivery & pickup** for area-specific listings and check the location, fees and pickup options. Opening a local price leaves your shopping area unchanged. Prices may differ at your local store. Check dates, member terms and deposits before comparing.
- **Check all stores when I scan** is on by default. Turn it off inside **Scan** to compare already downloaded prices across stores without automatic retailer lookups. Ordinary search, opening a shared link, and invalid or store-local barcodes never start retailer requests. Choose **Check missing stores** in a barcode search to check only your selected sellers. A missing price can also mean the provider has reached its limit or does not carry the barcode.
- **Store results** distinguishes a missing price from a failed lookup. If two services return the same pack and purchase terms at one chain, the scanner shows the store's own shelf price first. A different **Catalogue price** appears underneath and is the price used in the basket. **Plus deposit** without an amount means the fee is unknown.
- **Ingredients & nutrition** in the product details shows available ingredient lists from REMA 1000 or [Open Food Facts](https://world.openfoodfacts.org/). Check the source, date and whether values are per 100 g or 100 ml. PriceScout loads the information from its own cache when you open the panel. Coverage varies by product. Check the actual package for allergens and changes, even when no allergens are listed.
- **Categories & labels** narrows current and upcoming results. Pick a category or a label to browse without entering a search. Combine them with a name to narrow the results further. **Retailer label** indicates a marking supplied by the retailer. **In product name** means PriceScout found an explicit phrase such as “økologisk”. Missing information is common. These filters apply to this search and leave your basket and scanner unchanged.
- Search **Pepsi Max**, choose **Original** and **1,5 l**, then open a bottle. Choose **Same barcode** under **Other prices** to filter both current and upcoming comparisons. Choose **All** to bring back name and size suggestions. A flyer may cover several variants. **Show all** expands the list.
- Choose **Grouped** in search to group the same pack across stores. Open the cheapest result to compare prices for that barcode. **All** brings back individual listings. The browser remembers the choice.
- Search **sukkerfri cola** or **energidrikke** and sort by **Kg / litre** to compare brands. Be more specific for a pack calculation. Try **24 dåser Coke Zero**, **6 Faxe Kondi 0 kalorier**, **8 Monster Original** or **9 Red Bull**. **Share pack prices** shares the individual drink count, size and optional packaging choice.
- Try **øl**, **IPA**, **øl 6 x 33 cl**, **gin** or **whiskey** with **Kg / litre**. In the beer results, **Alcohol-free** includes products marked 0.5%. **Only 0.0%** requires an explicit zero percentage on that seller's listing.
- On a product, open **Buying more?** to see how purchase limits and quantity discounts affect the total. In the [eight-bottle example](https://pricescout.herogamers.dev/?item=rema1000-213942&packs=8), try **Physical stores only**. If splitting the count saves money, **Add both to basket** adds the two quantities in one step. Known pant appears separately. Dated future prices can go up as well as down.
- Try **9 White Monster** to compare single cans with an eight-pack plus one. **8 flasker Pepsi Max** lets you choose a bottle volume. For **Pepsi Max** at 330 ml choose **Packaging → Cans** or **Bottles** to see how pant changes the amount at checkout. The calculator compares 1 to 48 drinks of one flavour and volume per seller. You can add the exact combination to the basket. Check the separate flyer section for offers covering multiple flavours.
- Try **hakket oksekød** with **Kg / litre** and a maximum fat percentage. **Aspargessnitter** also finds descriptions such as “snittet asparges”. Check whether the quoted weight includes liquid. **Jasminris** finds Jasmine Rice, while **risnudler**, **kokosmælk** and **sojasauce** have separate ingredient comparisons.
- **DK** controls stores, online or physical shopping, membership and optional local delivery prices. While searching, **Only show stores with matches** shows which shops have matching results, including any you have unchecked. The number beside each seller counts individual listings before grouping. Use a shortcut for Coop, Salling or Dagrofa, search a shop by name or press **Only** to select just one. Choose a city to include local Wolt, SPARtid, Min Købmand Klik & Hent and pickup listings. Drinks are also available for advance order near Glostrup, Brøndby and Grindsted. No geolocation is needed.
- Under **Price history**, tap **Monthly price drops** on a long series. Choose a month to inspect recorded drops and their lows in each year. Sparse histories have no calendar. The app keeps estimates separate from dated offers.
- Save a product with the heart. Go to **Saved → Set target price** to set a price per pack before pant and delivery. A badge shows when a selected shop meets your target for that listing or a matching barcode. The check runs on the device while you use the app. Background notifications are optional.
- Open [**Basket → Compare stores**](#compare-stores) to see how much an extra stop would save.

## Best offers right now

Clear the search box and choose **Best**. Each card shows a marked offer, its recorded 30- or 90-day low, the number of comparable shops and the saving against the next cheapest selected shop for one pack before fees and deposits. Tap a card to check other stores, conditions and history. **All offers** keeps the broader feed available and opens automatically with only one shop selected.

Cards compare today with the previous 90-day low, using a labelled 30-day comparison if only recent data exists. The next line counts tracked days at or below a nearby price. We use the highest observed price where buying today saves at most 10%, or the previous low if today beats every price by more than 10%. For example, a 9 kr. deal might show **≤ 10 kr. · 21 of 86 tracked days**. Read the timeline left to right through yesterday. Tall green bars mark those days, short grey bars mark higher prices and gaps mean missing observations.

The ranking requires a unique lowest price and matching pack sizes with one shared unrestricted barcode. It excludes stale prices, preorders and uncertain variants. Ordinary shelf prices can be comparison points. Shop, area, channel and membership filters still apply.

For each observed date we take the lowest recorded price across matching listings, excluding today and leaving gaps unfilled. At least three dates are required, including one in the last month. A 90-day low needs evidence older than 30 days too. Otherwise a 30-day low needs three dates in that window. The offer must beat the 90-day median. The score weights the percentage below that median at 60% and the percentage below the next shop at 40%, with a ten-point bonus for a 90-day low.

[Mobile example](images/offers-mobile.png) · [Desktop example](images/offers-desktop.png)

## Online stock

On a BilkaToGo product, **In stock at 12 of 18 locations** means 12 online locations reported stock on the date shown. Availability can change. Check your pickup location before ordering. A price from a secondary source can still appear in search when stock is unknown. PriceScout requires a recent positive check to promote those BilkaToGo prices in **Best offers** or **All offers**.

When BilkaToGo reports no stock at any checked location or Nemlig reports a sellout, PriceScout removes that listing from current prices. Saved items, shared links and old basket lines can show **Sold out online** with the check date. The item stays out of the total. You can still look for the same barcode at other shops. Physical store prices are separate.

[Mobile example](images/stock-mobile.png) · [Desktop example](images/stock-desktop.png)

## Watch a price across stores

Search **hakket oksekød**, set a maximum fat percentage and choose **Watch search**. Enter **80** and choose **Per kg**. Under **Saved**, the card shows the cheapest current match, the pack cost and any cheaper announced match within your target. Leave the target empty to watch for a listing at any price. A listing does not guarantee local stock.

- Rules follow your current shops, channel and area. A member price must be allowed both when saving and when checking. A unit target requires a known quantity or piece count. Matches use one pack before fees and pant.
- Each matching search contributes one badge while the app is in use. Edit or remove a rule under **Saved**.
- Under **Saved → Price notifications**, turn on notifications for this browser. On iPhone, first add PriceScout to the Home Screen and open it there. After a successful refresh a new match, a returning match or a lower qualifying price triggers a single notification. Tap it to open **Saved**. Announced prices are eligible once they take effect.
- Enabling this feature sends your browser push subscription, target listing IDs and amounts, search rules, language and store filters to PriceScout. They expire after 90 days without a sync. Turn off notifications before clearing site data to delete them immediately. Delivery uses your browser’s push service. The notification hides product details.
- Under **Basket → Price changes**, compare the remaining items at the same shops on announced dates. A complete total includes each shop’s fee once. A partial comparison identifies unpriced items and shows only known changes.
- Price history counts days at or below today’s price after five observed dates in the previous 90 days. Missing dates stay out of the count. Older change records still feed the chart.
- Open **Spot a mistake?** on a product to preview and copy a report. You decide whether to share it.

For quick searches from a desktop address bar, add a custom site search with the shortcut `ps` and URL `https://pricescout.herogamers.dev/?q=%s` in browsers that support keyword shortcuts. Try `ps pepsi max`.

[Mobile example](images/alerts-mobile.png) · [Desktop example](images/alerts-desktop.png)

## Compare stores

Add two or more products and open **Basket → Compare stores**. Under **Stores**, select the places you can visit, your area and any membership prices you can use. Choose physical stores to exclude online orders. Each seller counts as one stop. PriceScout compares prices, without calculating driving routes.

Choose **Buy everything at one store** to set your preferred shop. If your basket is already at one eligible shop, PriceScout starts there. Otherwise it starts with the cheapest complete single-store option when available. Compare the total with **2 stores** and **Cheapest**. Both show savings against your chosen shop. If two stores give the lowest price, the same row carries the **Cheapest** label. If the basket needs three or more shops, the shortest complete trip stays visible. **More options** shows other store counts that lower the total.

In this example, a 116 kr. shop costs 96 kr. with a second stop. Visiting four stores would bring it down to 86 kr. The last two stops save another 10 kr. These are sample prices.

<p>
  <img src="images/basket-stores-mobile.png" width="23%" alt="Mobile basket comparing one, two and four stores">
  <img src="images/basket-stores-desktop.png" width="75%" alt="Desktop comparison showing the savings and a breakdown of the single-store total">
</p>

If a shop shows **3 / 4 items**, select it to see which price is missing. PriceScout counts the same listing or a matching barcode in a compatible pack. Where possible, it offers similar packs for review. Choose a substitute only after checking the product and ingredients. The comparison uses it only for that shop. There is no whole-basket total or saving against a shop until every line is priced. A missing price can mean a gap in the catalogue. A listed price does not guarantee local stock.

Select a row to check products, quantities and costs by store. Fees count once per shop and known deposits appear separately. Checked purchases stay in your basket and only the remaining items need stops. **Use this basket** applies your choice. **Undo** restores the previous basket. The comparison works on your device, including in an offline copy.

## Receipts and spending

Under **Saved → Receipts & spending**, choose **Add receipt**. Take a clear, straight photo of a Danish receipt or pick a saved picture. The browser loads the Danish reader from PriceScout on demand and processes the photo locally. You can also paste text, choose a text file or CSV with a description and line total, or fill out the form yourself. Use one receipt per import, with up to 200 lines.

Check the date, store, line descriptions and amounts against the receipt. Each amount is the full line total. Enter discounts and refunds as negative amounts. Mark pant and returned deposits as **Deposit**. The sum must match the printed total before you can save. Remove any personal details the reader included. The app warns about duplicate dates, stores and totals.

Choose a month to see spending by store. The optional monthly budget counts purchases after discounts, excluding deposits. **Total paid** includes deposits. Open a saved receipt to edit or delete it. Receipts and budgets are saved only in this browser. Photos and source text are discarded. Clearing site data removes your history. Shared baskets, offline downloads, the API and MCP do not include it.

## Shop online

In **Basket → Shop online**, select Nemlig or BilkaToGo to preview unchecked items that have a current match. Enable online prices and the relevant shops in your filters. PriceScout uses the shop's own listing or a matching barcode and compatible pack. It excludes ambiguous offers, checked purchases and quantities without a valid price. The preview lists unmatched lines separately and shows the subtotal before deposits and delivery.

Choose **Review at Nemlig** to open its basket with product numbers and quantities, or **View at BilkaToGo** to open a product list and set quantities there. Only the shop you open receives those details. Review your existing basket, quantities, prices and availability at the store before you pay. PriceScout does not log in, order or check out.

## Shop together

Choose **Basket → Shop together → Start live basket** on the public catalogue. Use **Share link** in the live section to invite someone. The person opening the link must choose **Join live basket** before loading the list. Keep the link private. Anyone with the link can see and edit quantities and check marks. **Share** in the basket heading still sends a one-time copy.

While the live basket is active, adding a product from Search updates it too. Open tabs check every six seconds while visible. Edits retry when you reconnect. If you both change the same line differently, choose **Mine** or **Shared** to continue. Each shopper sees prices for their own selected stores.

**Leave live basket** restores your personal basket. **Stop sharing** on the creator’s device deletes the server copy and disables the link for everyone. PriceScout stores only public item IDs, counts, check marks and access metadata for up to 100 lines. Access expires 30 days after the last edit. The link, edits and creator control stay in your browser until you leave. Clearing site data removes those controls on that device.

## From a shopping list to a basket

Try **Basket → Price a list**. Enter up to 30 lines or try the sample list. For example, paste the following.

```text
800 g minced beef max 12%
2 l milk
10 eggs
```

A leading quantity like `2 l` requests at least that much in whole packs. A trailing size like `milk 1 l` narrows the product search to that pack. Use `2 x` for two packs, `8 cans` or `8 dåser` for eight cans, and `8 bottles` or `8 flasker` for eight bottles.

PriceScout starts with the cheapest complete list. You can pick a one-store price as your reference and compare the savings for a second stop. If a request such as `Pepsi Max` gives different pack sizes across plans, the comparison shows the sizes beside the savings. Add `1.5 l` after the name to compare that size. **Change item** lets you choose a particular product. Check the names and purchase conditions before adding the list. The browser calculates prices locally and flags any missing lines.

Try a second example with different pack sizes and ingredients.

```text
2 bottles Pepsi Max 1.5 l
400 g minced beef
1 kg onions
200 g salted butter
```

With physical stores selected, the 29 December 2026 catalogue priced this list at 85.90 kr. at REMA 1000. Adding Netto brought it down to 73.90 kr. A third stop at Kvickly saved another 2.95 kr., bringing the total to 70.95 kr. These prices allow different brands and exclude deposits.

[Mobile example](images/basket-list-mobile.png) · [Desktop example](images/basket-list-desktop.png)

Use `minced meat` if you are open to different meats, including pork and blends. For a particular ingredient, try `whole chicken`, `minced beef max 12%` or `unsalted butter`. A list line for `onions` means ordinary onions. Ask for `spring onions`, `shallots` or `red onions` by name. Product names stay as the retailer supplied them. For other ingredients, try the Danish product name if an English search has no matches.

### Plan shopping across dates

With a list or basket, open **Basket → Plan shopping**. Set **Shop from** and **Shop by** to the same date for one shopping day or choose a range. Add a budget, trip limit and minimum worthwhile saving. Click **Compare trips** to send the selected list, store filters and fee estimates to your local PriceScout API. It does not save the plan. This calculation needs the connected site.

A typed list can use a dated flyer price for one clearly specified pack. Look for **Flyer price · check the pack** and confirm the size and terms at the store. A basket line stays tied to the selected listing or its confirmed barcode matches.

Compare buying today with the recommended, cheapest and fewest-trip options. Each shop visit counts separately. The dated calculation excludes unconfirmed flyer variants, so it can differ from the offline estimate. Copy the dated plan or open each trip’s basket link. Prices refresh when the link opens.

[Mobile example](images/trips-mobile.png) · [Desktop example](images/trips-desktop.png) · [REST and MCP planning guide](local-api.md#plan-a-week-of-shopping)

### Compare the cost of a trip

Use **Basket → Delivery and travel** to enter a fixed estimate for a seller. You could include packing, delivery or the cost of driving there. Your basket and **Price a list** count this once per shop. The comparison ranks baskets before pant and also shows the payment with known pant. Unconfigured stores add zero. Check minimum orders, availability and checkout fees with the shop.

For example, the 27 December snapshot priced eight 1.5 l Pepsi Max bottles at 64 kr. at BilkaToGo and 89.06 kr. at REMA 1000 after its six-bottle limit. Entering a **hypothetical** 29.95 kr. pickup cost for BilkaToGo makes REMA cheaper by 4.89 kr. Each basket has 24 kr. in refundable deposits. Shared links keep the products and counts. They use the recipient's own estimates.

**Basket → Basket price history** (or **Compare basket** for a single item) shows the lowest prices for 30, 60, 120 or 365 days. **View prices and dates** shows which stores and dates contributed. Compare the sum of individual lows with the cheapest date when every item had a recorded price. Past limits, discounts for buying several items, fees and pant are excluded from historical amounts.

## Take it shopping

PriceScout follows your device’s light or dark appearance. Open **DK → Theme** to choose light or dark. Returning to the system setting clears the local override. See the [mobile](images/theme-mobile.png) and [desktop](images/theme-desktop.png) previews.

Open [PriceScout](https://pricescout.herogamers.dev/) on your phone. If you run your own local instance, connect to the same Wi-Fi as the host and use the private address printed by the launcher, or scan the QR code in **DK → Open PriceScout on your phone** on desktop. Keep the host awake when using the local instance.

A **Show member prices** button with a count appears when a search has matching member offers. This changes the same saved preference as **Stores → Include member prices**. Tap the button again to hide them. For linked regular and Plus prices, open the item to switch between the two and check the retailer’s flyer page and any store exceptions.

Open an item and press **Share**. The browser shares or copies a direct link such as [Pepsi Max at REMA 1000](https://pricescout.herogamers.dev/?item=rema1000-213942). The desktop QR button opens that item on a phone. With the Windows bridge running, **Share** and QR codes use the home-network address even on localhost. The link contains the listing ID. If you enter a quantity in **Buying more?**, sharing with the comparison expanded includes the count. Close the comparison for a plain product link. The recipient keeps their own filters and basket. Recently removed offers retain a label and a route back to search for 180 days.

After following an offer to another shop or a flyer, use **Back** or the browser’s Back button to return to the last comparison. **Close** closes the product view and returns to your results.

For multipacks, **Singles or packs?** compares individual drinks. Try [nine White Monsters](https://pricescout.herogamers.dev/?item=nemlig-5071552&pieces=9) or [24 Pepsi Max cans](https://pricescout.herogamers.dev/?item=spar-5741000139769&pieces=24&container=can). **Share pack prices** in search shares the selected quantity and packaging. From the product page, use **Share** or its QR code while the calculation is open.

Use **Basket → Share** for a shopping list. The link or QR contains only the product IDs and counts still to buy. On the other phone, review the current prices and any unavailable lines before adding them. Scanning twice keeps the larger of the two counts. Checked purchases stay checked. The link is a snapshot, so later edits stay on the device that made them. Anyone with the link can read the items.

On HTTPS or localhost, open **Stores → Install and use offline → Keep prices offline**. Wait for the confirmation before leaving Wi-Fi. You can install PriceScout from your browser menu or add it to your home screen. The installed app and a normal tab can reopen disconnected with the last complete public catalogue. When connected, PriceScout refreshes this copy on load and checks for changes every ten minutes while visible. **Remove offline prices** deletes the saved catalogue. The browser may reclaim storage when space is low.

Search, history, the basket and indexed barcode matching also work in an already loaded tab without the server. On plain HTTP, **Scan** accepts a photo or barcode number. Live video needs a secure browser context. Pictures are decoded on the device. Missing codes can be checked explicitly when connected.

The app checks price dates even offline. Four days after the last observation, a shelf price gets an **Older price** label and stops counting towards your total. From day eight, the price disappears from search. Your basket keeps the item so a new observation can restore the total. Dated offers follow their published period. When connected, use **Find same barcode** on an older listing with a single global barcode, then **Check missing stores** to request prices where supported.

**Check shelf price** on a product lets you compare the shelf label against prices for the same barcode and pack count. You can also save a price when a valid global barcode is missing from the catalogue. Review or delete these private observations under **Saved → My shelf prices**.

For a separate copy use **DK → Download offline copy with my list**. It embeds your language preference, prices, filters, saved searches, favourites, price targets, shelf prices and basket. **Download catalogue only** omits personal state and defaults to English. Open the downloaded HTML in a browser before leaving. Support for local HTML files varies on phones. Changes in a downloaded copy stay separate. Browser storage is specific to the address used. Offline copies omit product images.

Under **Stores → Find stores by city or postcode**, enter a town or postcode. Expand a chain for addresses or select all matching chains. The search stays on the device. Only the chain selection and shopping channel are saved. The [Fødevarestyrelsen directory](https://www.findsmiley.dk/om-smiley/statistik-og-data/hent-smileydata) identifies registered addresses. Check opening hours, availability and local prices with the store.

## Privacy

Anonymous browsing uses no cookies. Optional sign-in sets a functional session cookie. PriceScout uses no advertising or visitor analytics. Local storage keeps shopping features you use, including your basket, filters, saved searches, saved items, shelf checks, receipts, budgets and fees. Clear site data to remove them. Personal offline copies are separate files. The local launcher disables routine HTTP access logs.

Product pictures load through the PriceScout server from selected public image hosts. The server may request the pictured product from its supplier without sending your browser cookies, search terms or page URL. Disable photos in **Stores → Privacy and product images**. To check missing prices, the scanner sends the barcode through the PriceScout server to external price providers. They receive no photo, personal location or device details from PriceScout. Following an external link opens the supplier’s site under its own policies.
