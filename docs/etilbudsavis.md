# eTilbudsavis weekly flyers

The optional importer uses the [public shopping MCP](https://etilbudsavis.dk/agenter).
Run it manually from `backend/` with the agents extra enabled.

```sh
uv run --locked --extra agents python -m sources.etilbudsavis 365discount brugsen superbrugsen kvickly fotex netto rema1000
uv run --locked --extra agents python catalog.py --cached --preview
```

Check `data/preview.gz` before publishing locally with `catalog.py --cached`.
The regular catalogue job reads saved results offline. Run the importer again for new editions.
Use `--help` for the supported chain keys.

Discovery uses København as a fixed sample market. Offers may vary by branch.
The connector logs searches, so collection uses publication IDs and never forwards
shopping queries, baskets or device locations. The CLI caches discovery and each
completed edition for 12 hours and spaces calls at least a second apart.
An interrupted download leaves previously saved editions intact.

The adapter filters weekly grocery publications, checks offer dates in Copenhagen
time and skips ambiguous prices, including separate app and member prices.
It preserves the original listing ID when matching an existing price. It also
corrects a one-day UTC start shift on compatible listings. Check the linked
offer for purchase limits, variants and deposits. A generic offer does not prove
that a particular flavour is included.

This is a local trial. Confirm bulk collection and redistribution terms before
scheduling imports or publishing this data externally.
