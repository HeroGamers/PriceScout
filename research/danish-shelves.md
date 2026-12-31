# Danish product categories and labels

The rules in [dk-shelves.json](../shared/dk-shelves.json) group evidence for browsing. They do not assign GTINs, compare prices, decide substitutions or change the source category.

On 31 December 2026 the public Danish catalogue used both retailer names and URL slugs for the same types of goods. Examples include `Frugt & grønt` and `Frugt-og-groent`, `Mejeri-og-aeg`, `Sodavand` and `Ris-pasta-konserves`. A classified product kind or a shelf name can match a category. With an unclassified item, a small vocabulary of Danish product names at the beginning of a title helps find relevant items. A frozen item can also be found by product type. The categories are approximate. A missing category can mean the source supplied too little information.

The cached [REMA 1000 search catalogue](https://api.digital.rema1000.dk/api/search/products?query=&page=1&per_page=1000) had 3,883 products. Its `labels` objects included the following `name` values.

| Retailer marking | Observed IDs | PriceScout label |
| --- | --- | --- |
| Økologi | 5, 6 | organic |
| Nøglehul | 40 | keyhole |
| Fuldkorn | 43 | wholegrain |
| MSC | 9 | msc |
| ASC | 45 | asc |
| Fairtrade | 41 | fairtrade |
| Rainforest Alliance | 95 | rainforest |
| Svanemærket | 42 | swan |

We match the retailer label name and deduplicate per listing. Two Økologi label IDs on one item give one badge. General campaign markers such as Avisvare are excluded.

The browser and Python API report a separate type of evidence when the product title explicitly includes a label. For example, “øko” is a whole word. “Økonomipakke” does not qualify. Plain “fuldkorn” in a bread title describes the bread and cannot establish the Whole Grain logo. A mixed flyer, a variant conflict or a negated claim cannot establish the label for a specific package. These filters describe the store listing and do not independently verify certification.
