<script>
  import { translate } from "./language.svelte.js";
  import { onMount } from "svelte";
  import { amount } from "./search.js";
  let { id, day, datestamp, search, portable, local, retailers } = $props();
  let listing = $state.raw(null);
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
          listing = result.listing;
          current = result.status !== "retired";
        }
      })
      .catch(() => {});
    return () => controller.abort();
  });
</script>

<section class="notice" role="status">
  {#if listing}
    <strong>{listing.name}</strong>
    <small>
      {listing.seller}{amount(listing) ? " · " + amount(listing) : ""}
    </small>
    {#if current}<p>{translate("Der er et nyere katalog med varen.")}</p>
      <button class="pill" onclick={() => location.reload()}>
        {translate("Hent nye priser")}
      </button>
    {:else}
      <p>
        {translate(
          "Varen er ikke længere i det aktuelle katalog.",
        )}{listing.ends && listing.ends < "2099" && listing.ends < day
          ? translate(" Tilbuddet sluttede ") + datestamp(listing.ends) + "."
          : listing.last_seen
            ? translate(" Sidst set ") + datestamp(listing.last_seen) + "."
            : ""}
      </p>
      {#if listing.codes.length}<button
          class="pill"
          onclick={() => search(listing.codes[0])}
        >
          {translate("Find samme stregkode")}
        </button>{/if}
      <button
        class="pill"
        onclick={() => search(listing.name.split(" · ")[0].slice(0, 100))}
      >
        {translate("Søg på navnet")}
      </button>
    {/if}
  {:else}
    {translate(
      "Varen findes ikke længere i kataloget. Tilbuddet kan være udløbet. Søg efter varen igen.",
    )}
  {/if}
</section>

<style>
  .notice {
    text-align: left;
    overflow-wrap: anywhere;
    line-height: 1.55;
  }
  small {
    display: block;
  }
  p {
    font-size: 14px;
    margin: 6px 0;
  }
  button {
    margin: 5px 6px 0 0;
  }
</style>
