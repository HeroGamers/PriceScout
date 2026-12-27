<script>
  import { setContext } from "svelte";
  import { pushState, replaceState } from "$app/navigation";
  import { page } from "$app/state";
  let { children } = $props();
  setContext("navigation", {
    pushState,
    replaceState,
    depth: () => Number(page.state.product) || 0,
    detail: () => page.state.detail,
  });
</script>

{@render children()}
