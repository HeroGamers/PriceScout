<script>
  import { translate } from "./language.svelte.js";
  import Share from "@lucide/svelte/icons/share-2";
  let { url, title, basket = false, comparison = false } = $props();
  let feedback = $state("");
  let field = $state();
  async function share() {
    if (navigator.share) {
      try {
        await navigator.share({ title, url });
        return;
      } catch (e) {
        if (e.name === "AbortError") return;
      }
    }
    try {
      if (navigator.clipboard?.writeText)
        await navigator.clipboard.writeText(url);
      else {
        field.focus({ preventScroll: true });
        field.select();
        if (!document.execCommand("copy")) throw Error();
        field.blur();
      }
      feedback = "Link copied";
    } catch {
      feedback = "Copy link";
    }
  }
</script>

<button
  class="pill"
  aria-label={basket
    ? translate("Share basket link")
    : comparison
      ? translate("Share pack prices")
      : translate("Share item")}
  onclick={share}
>
  <Share size={16} /><span aria-live="polite">
    {translate(feedback) ||
      (basket
        ? translate("Share link")
        : comparison
          ? translate("Share pack prices")
          : translate("Share"))}
  </span>
</button>
<input
  class={{ show: feedback === "Copy link" }}
  readonly
  aria-label={basket
    ? translate("Basket link")
    : comparison
      ? translate("Pack price link")
      : translate("Product link")}
  value={url}
  tabindex="-1"
  bind:this={field}
  onfocus={(e) => e.currentTarget.select()}
/>

<style>
  input {
    position: absolute;
    left: 0;
    width: 1px;
    opacity: 0;
    pointer-events: none;
  }
  input.show {
    position: static;
    flex-basis: 100%;
    opacity: 1;
    pointer-events: auto;
    background: var(--light);
    padding: 12px;
    border-radius: 12px;
  }
</style>
