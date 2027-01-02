<script>
  import { translate } from "./language.svelte.js";
  import { onMount } from "svelte";
  import { amount } from "./display.js";
  let { id, day, datestamp, search, portable, local, retailers, soldOut } =
    $props();
  let listing = $state.raw(null);
  const stockDate = $derived(listing?.sold_out_on ?? soldOut);
  const size = $derived(listing && amount(listing));
  let current = $state(false);
  onMount(() => {
    if (local) {
      listing = {
        ...local,
        seller: retailers[local.store],
        last_seen: local.sourceDay,
        codes: local.codes.filter((c) => !local.localCodes?.includes(c)),
      };
      return;
    }
    if (
      portable ||
      id.length > 120 ||
      !/^[a-zA-Z0-9][a-zA-Z0-9_.:-]*$/.test(id)
    )
      return;
    const controller = new AbortController();
    fetch("/api/v1/items/" + encodeURIComponent(id) + "/last-seen", {
      signal: controller.signal,
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((result) => {
        if (result?.listing?.id === id) {
          listing = { ...result.listing, sold_out_on: result.sold_out_on };
          current = result.status !== "retired";
        }
      })
      .catch(() => {});
    return () => controller.abort();
  });
</script>

<section class="notice" role="status">
  {#if listing}
    <div>
      <strong>{listing.name}</strong>
      <small>
        {listing.seller}{size && !listing.name.endsWith(" · " + size)
          ? " · " + size
          : ""}
      </small>
      <p>
        {#if current}
          {translate("A newer catalogue includes this item.")}
        {:else if stockDate}
          <strong>{translate("Sold out online")}</strong> · {datestamp(
            stockDate,
          )}
        {:else}
          {translate("Item no longer in current catalogue.")}{listing.ends &&
          listing.ends < "2099" &&
          listing.ends < day
            ? translate(" Offer ended ") + datestamp(listing.ends) + "."
            : listing.last_seen
              ? translate(" Last seen ") + datestamp(listing.last_seen) + "."
              : ""}
        {/if}
      </p>
    </div>
    {#if current}
      <button class="pill" onclick={() => location.reload()}>
        {translate("Get latest prices")}
      </button>
    {:else}
      <div class="actions">
        {#if listing.codes.length}<button
            class="pill"
            onclick={() => search(listing.codes[0])}
          >
            {translate("Find same barcode")}
          </button>{/if}
        <button
          class="pill"
          onclick={() => search(listing.name.split(" · ")[0].slice(0, 100))}
        >
          {translate("Search by name")}
        </button>
      </div>
    {/if}
  {:else if soldOut}
    {translate("Sold out online")} · {datestamp(soldOut)}
  {:else}
    {translate("Item no longer listed. Offer may have expired. Search again.")}
  {/if}
</section>

<style>
  .notice,
  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .notice {
    justify-content: space-between;
    text-align: left;
    overflow-wrap: anywhere;
    line-height: 1.55;
  }
  small {
    display: block;
  }
  p {
    font-size: 14px;
    color: inherit;
    margin-top: 4px;
  }
</style>
