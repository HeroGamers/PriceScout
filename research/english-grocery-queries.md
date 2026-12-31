# English grocery searches in the Danish catalogue

The [ingredient vocabulary](../shared/dk-staples.json) maps English grocery terms to the same categories and qualifiers as Danish searches. The mappings affect product discovery and shopping lists. They provide no evidence that two listings share a barcode, brand or pack size.

The public 29 December 2026 snapshot contains these examples. They illustrate why both the offline search and the API check the requested variant before ranking prices.

| Search | Catalogue evidence | Rule |
| --- | --- | --- |
| Salted butter | `fotex-125811` says “Saltet smør 200g”. `fotex-65432` says “Smør i folie usaltet 200 g”. | Match the word `saltet`. The string occurs inside `usaltet`, which means unsalted. Exclude a listing naming both variants from either specific request. |
| Whole chicken | `fotex-92707` says “Hel kylling 1.35 kg”. `fotex-86733` says “Hele kyllingelår”. | Require a whole chicken. A pack of chicken legs has both substrings. |
| Onions | `fotex-18305` describes “Danske Løg 1 kg”, `fotex-138030` describes “Rødløg 500g”, `fotex-116187` describes “Skalotteløg 500 g” and `lovbjerg-tu-11456027` offers “Forårsløg” by the bunch. | Browsing the category includes these varieties. Pricing an unqualified list line uses ordinary onions. Match red onions, shallots and spring onions only on request. |
| Minced meat | `netto-11397477-EA` lists “hakket oksekød” and `netto-11282456-EA` lists “Hakket grisekød”. | Search the general Danish phrase `hakket kød`. Only a specific request for beef selects the beef category. |
| Canned asparagus | `rema1000-100166` lists “Aspargessnitter”. | Include asparagus cuts in the broader `asparges på dåse` category. Retain the existing drained-weight rules. |
| Spirits | `rema1000-510066` lists “Vodka 37,5%”. | The English shortcut uses the same [beverage category](../shared/dk-beverages.json) as `spiritus`. A request for a specific type such as vodka retains its type filter. |

Other generic translations reuse the existing categories for produce, cereals, flour, sugar, rye bread and canned tomatoes. [API tests](../backend/test_staples.py) and [browser-side unit tests](../frontend/search.test.js) check the shared vocabulary and synthetic positive and negative examples. Search terms never change the retailer’s displayed product name.
