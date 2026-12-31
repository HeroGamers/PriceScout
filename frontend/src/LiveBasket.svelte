<script>
  import { onMount } from "svelte";
  import { translate as t } from "./language.svelte.js";
  import {
    cartState,
    listItems,
    mergeLists,
    unchanged,
    validSession,
  } from "./liveBasket.js";
  import { exchange, newToken } from "./sync.js";
  import Users from "@lucide/svelte/icons/users";
  import Share from "./Share.svelte";
  import { lineTitle } from "./search.js";

  let {
    visible,
    publicPrices,
    invite,
    cart,
    done,
    index,
    onactive,
    ondismiss,
  } = $props();
  const storageKey = "ps-live-basket";
  let live = $state.raw(null);
  let progress = $state(false);
  let failure = $state("");
  let expired = $state(false);
  let conflicts = $state.raw([]);
  let ready = $state(false);
  let storageError = $state(false);
  let timer;
  let disposed = false;
  const items = $derived(listItems(cart, done));
  const pending = $derived(live && !unchanged(items, live.base));
  function save(record, current) {
    try {
      localStorage.setItem(
        storageKey,
        JSON.stringify({ ...record, pending: current, conflicts }),
      );
      storageError = false;
    } catch {
      storageError = true;
    }
  }
  function setActive(record, current) {
    live = record;
    onactive(cartState(current));
    save(record, current);
  }
  onMount(() => {
    try {
      const cached = JSON.parse(localStorage.getItem(storageKey));
      if (publicPrices && validSession(cached)) {
        conflicts = cached.conflicts ?? [];
        setActive(cached, cached.pending);
        if (cached.token === invite) ondismiss();
      }
    } catch {}
    ready = true;
    const poll = () => {
      if (document.visibilityState === "visible") sync();
    };
    const interval = setInterval(poll, 6000);
    window.addEventListener("online", poll);
    document.addEventListener("visibilitychange", poll);
    return () => {
      disposed = true;
      clearTimeout(timer);
      clearInterval(interval);
      window.removeEventListener("online", poll);
      document.removeEventListener("visibilitychange", poll);
    };
  });

  $effect(() => {
    if (!live || !ready) return;
    const current = items;
    save(live, current);
    clearTimeout(timer);
    if (publicPrices && !conflicts.length && !expired)
      timer = setTimeout(() => sync(), pending ? 350 : 800);
    return () => clearTimeout(timer);
  });

  function request(token, body) {
    // Creating or editing a basket can require a cold catalogue load.
    const timeout =
      body.action === "create" || body.action === "change" ? 30000 : 12000;
    return exchange("baskets/live", token, body, AbortSignal.timeout(timeout));
  }
  function problem(error) {
    expired = error.status === 404 && !!live;
    failure =
      error.status === 404
        ? "This live basket has expired or sharing has stopped."
        : error.status === 422
          ? "Check for missing products, purchase limits or more than 100 lines."
          : error.status === 403
            ? "Switch to the public catalogue to share a basket."
            : "Unable to sync. Changes stay on this device until you reconnect.";
  }
  async function start(token) {
    if (progress || !publicPrices || live) return;
    progress = true;
    failure = "";
    try {
      const link = token || newToken();
      const original = items;
      const result = await request(
        link,
        token ? { action: "read" } : { action: "create", items: original },
      );
      if (disposed) return;
      setActive(
        {
          token: link,
          owner: result.owner,
          base: result.items,
          revision: result.revision,
        },
        token ? result.items : items,
      );
      ondismiss();
    } catch (error) {
      problem(error);
    } finally {
      progress = false;
    }
  }
  async function sync() {
    if (
      !live ||
      !ready ||
      !publicPrices ||
      progress ||
      conflicts.length ||
      expired ||
      disposed
    )
      return;
    const record = live;
    progress = true;
    try {
      const sent = items;
      let base = record.base;
      let result;
      if (unchanged(sent, base))
        result = await request(record.token, { action: "read" });
      else {
        try {
          result = await request(record.token, {
            action: "change",
            revision: record.revision,
            items: sent,
          });
          base = sent;
        } catch (error) {
          if (error.status !== 409) throw error;
          result = await request(record.token, { action: "read" });
        }
      }
      if (disposed || live !== record) return;
      failure = "";
      if (result.revision === record.revision) return;
      const merged = mergeLists(base, items, result.items);
      conflicts = merged.conflicts;
      live = { ...record, base: result.items, revision: result.revision };
      if (!unchanged(merged.items, items)) onactive(cartState(merged.items));
    } catch (error) {
      problem(error);
    } finally {
      progress = false;
    }
  }
  function resolve(id, mine) {
    if (!mine) {
      const updated = { ...items };
      if (live.base[id]) updated[id] = live.base[id];
      else delete updated[id];
      onactive(cartState(updated));
    }
    conflicts = conflicts.filter((key) => key !== id);
  }
  async function leave() {
    if (progress || !live) return;
    if (
      live.owner &&
      !expired &&
      !confirm(
        t("Stop sharing for everyone and return to your personal basket?"),
      )
    )
      return;
    if (
      pending &&
      !expired &&
      !live.owner &&
      !confirm(t("Leave without sending your pending changes?"))
    )
      return;
    progress = true;
    try {
      if (live.owner && !expired)
        await request(live.token, { action: "delete", owner: live.owner });
      try {
        localStorage.removeItem(storageKey);
      } catch {
        // The user can still leave if this tab cannot use local storage.
      }
      live = null;
      conflicts = [];
      expired = false;
      failure = "";
      storageError = false;
      onactive(null);
    } catch (error) {
      problem(error);
    } finally {
      progress = false;
    }
  }
  const stateLabel = (line) =>
    line
      ? String(line.count) + (line.done ? " · " + t("Bought") : "")
      : t("Removed");
</script>

{#if ready && (live || invite || (publicPrices && visible))}
  {#if !visible && live}
    <p class="active" role="status">
      <Users size={15} />{t("Editing a live basket")}{#if pending}
        · {t("Pending changes")}{/if}
    </p>
  {:else if visible}
    <section class="live" aria-label={t("Live basket")}>
      {#if live}
        <div class="status">
          <strong><Users size={16} />{t("Live basket")}</strong>
          <span role="status">
            {t(
              expired
                ? "Expired"
                : !publicPrices
                  ? "Paused"
                  : conflicts.length
                    ? "Review changes"
                    : failure || pending
                      ? "Pending changes"
                      : "In sync",
            )}
          </span>
        </div>
        {#if !publicPrices}<p>
            {t("Switch to the public catalogue to share a basket.")}
          </p>{/if}
        {#if invite && invite !== live.token}
          <p>{t("Leave your current live basket before joining another.")}</p>
        {/if}
        {#each conflicts as id}
          <div class="conflict">
            <strong>{index[id] ? lineTitle(index[id]) : id}</strong>
            <p>
              {t("Two people changed this item. Choose which version to keep.")}
            </p>
            <button class="pill" onclick={() => resolve(id, true)}>
              {t("Mine")} · {stateLabel(items[id])}
            </button>
            <button class="pill" onclick={() => resolve(id, false)}>
              {t("Shared")} · {stateLabel(live.base[id])}
            </button>
          </div>
        {/each}
        <div class="actions">
          {#if !expired}
            <Share
              url={location.origin + "/#live=" + live.token}
              title={t("Live basket")}
              basket
            />
            <button
              class="pill"
              disabled={progress || !publicPrices || !!conflicts.length}
              onclick={sync}
            >
              {t("Sync now")}
            </button>
          {/if}
          <button class="pill" disabled={progress} onclick={leave}>
            {t(
              expired
                ? "Return to my basket"
                : live.owner
                  ? "Stop sharing"
                  : "Leave live basket",
            )}
          </button>
        </div>
        <p>
          {t(
            "Anyone with the live link can edit this basket. Your personal basket is kept separately.",
          )}
        </p>
      {:else if invite}
        <strong><Users size={17} />{t("Join a live basket")}</strong>
        {#if !publicPrices}<p>
            {t("Switch to the public catalogue to share a basket.")}
          </p>{/if}
        <p>
          {t(
            "Everyone with this link can see and edit quantities and check marks. Your personal basket stays on this device and will return when you leave.",
          )}
        </p>
        <div class="actions">
          <button
            class="solid"
            disabled={progress || !publicPrices}
            onclick={() => start(invite)}
          >
            {t("Join live basket")}
          </button>
          <button
            class="pill"
            onclick={() => {
              failure = "";
              ondismiss();
            }}
          >
            {t("Cancel")}
          </button>
        </div>
      {:else}
        <details>
          <summary><Users size={17} />{t("Shop together")}</summary>
          <p>
            {t(
              "Start with a copy of this basket. Anyone with the live link can edit it. PriceScout keeps item IDs, counts and check marks for 30 days after the last edit.",
            )}
          </p>
          <button class="solid" disabled={progress} onclick={() => start("")}>
            {t("Start live basket")}
          </button>
        </details>
      {/if}
      {#if failure}<p role="alert">{t(failure)}</p>{/if}
      {#if storageError}<p role="alert">
          {t("Keep this tab open. Your browser could not save the live link.")}
        </p>{/if}
    </section>
  {/if}
{/if}

<style>
  .active,
  summary,
  strong,
  .status,
  .actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }
  .status {
    justify-content: space-between;
    font-size: 15px;
    margin-top: 12px;
  }
  .live {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 0 16px;
    margin: 12px 0;
    font-size: 14px;
  }
  .active,
  .status span {
    font-weight: 600;
    color: var(--green);
    font-size: 13px;
  }
  summary {
    cursor: pointer;
    font-weight: 650;
    padding: 13px 0;
  }
  .live p {
    line-height: 1.55;
    margin: 10px 0;
    overflow-wrap: anywhere;
  }
  .actions,
  .live .solid {
    margin: 10px 0;
  }
  .conflict {
    background: var(--light);
    margin: 12px 0;
    padding: 12px;
    border-radius: 12px;
  }
  .conflict button {
    margin: 4px;
  }
  .live > strong {
    margin-top: 14px;
  }
</style>
