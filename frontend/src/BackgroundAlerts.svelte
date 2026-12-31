<script>
  import { onMount, untrack } from "svelte";
  import { language, translate as t } from "./language.svelte.js";
  import { registerWorker, supported } from "./localApp.js";
  import { newToken, exchange } from "./sync.js";
  import Bell from "@lucide/svelte/icons/bell";
  let { visible, publicPrices, stores, settings, targets, rules, saved } =
    $props();
  const storageKey = "ps-price-alerts";
  const canPush =
    supported() && "Notification" in window && "PushManager" in window;
  let device = $state("");
  let availability = $state.raw(null);
  let progress = $state(false);
  let message = $state("");
  let last = "";
  let queue = Promise.resolve();
  let active = true;
  const preferences = $derived({
    language: language.current,
    stores: [...stores],
    channel: settings.channel,
    area: settings.area,
    member: settings.member,
    targets: Object.fromEntries(
      saved.filter((id) => targets[id]).map((id) => [id, targets[id]]),
    ),
    rules: rules.map(
      ({ q, fat, size, flavour, offers, member, unit, target }) => ({
        q,
        fat,
        size,
        flavour,
        offers,
        member,
        unit,
        target,
      }),
    ),
  });
  const count = $derived(
    Object.keys(preferences.targets).length + preferences.rules.length,
  );
  async function configure() {
    if (!publicPrices) return;
    try {
      const result = await fetch("/api/v1/alerts", { cache: "no-store" });
      if (!result.ok) throw Error();
      availability = await result.json();
    } catch {
      availability = null;
      if (device)
        message = "Could not sync notifications. Retry when connected.";
    }
  }
  onMount(() => {
    try {
      const id = localStorage.getItem(storageKey);
      if (id && /^[a-f0-9]{64}$/.test(id)) device = id;
    } catch {}
    window.addEventListener("online", configure);
    return () => {
      active = false;
      window.removeEventListener("online", configure);
    };
  });
  $effect(() => {
    if (publicPrices && (visible || device) && !availability)
      untrack(configure);
  });
  $effect(() => {
    if (!device || !availability?.available || !publicPrices) return;
    const value = JSON.stringify(preferences);
    const id = device;
    const handle = setTimeout(() => {
      if (value === last) return;
      queue = queue.then(() => sync(id, value));
    }, 400);
    return () => clearTimeout(handle);
  });
  function subscriptionData(subscription) {
    const { endpoint, keys } = subscription.toJSON();
    return { endpoint, keys };
  }
  async function sync(id, value) {
    if (!active || device !== id || !publicPrices) return;
    try {
      const current = await navigator.serviceWorker.getRegistration();
      const subscription = await current?.pushManager?.getSubscription();
      if (!subscription || Notification.permission !== "granted") {
        await remove(id);
        return;
      }
      await exchange("alerts", id, {
        subscription: subscriptionData(subscription),
        preferences: JSON.parse(value),
      });
      last = value;
      message = "";
    } catch {
      message = "Could not sync notifications. Retry when connected.";
    }
  }
  async function enable() {
    if (progress || !publicPrices || !count || !canPush) return;
    progress = true;
    message = "";
    let subscription;
    const id = newToken();
    try {
      if ((await Notification.requestPermission()) !== "granted") {
        message = "Notifications are blocked. Allow them in browser settings.";
        return;
      }
      const registration = await registerWorker();
      const raw = availability.key.replaceAll("-", "+").replaceAll("_", "/");
      const applicationServerKey = Uint8Array.from(atob(raw), (c) =>
        c.charCodeAt(0),
      );
      subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey,
      });
      if (!publicPrices) throw Error();
      localStorage.setItem(storageKey, id);
      const value = JSON.stringify(preferences);
      await exchange("alerts", id, {
        subscription: subscriptionData(subscription),
        preferences: JSON.parse(value),
      });
      last = value;
      device = id;
    } catch {
      try {
        await subscription?.unsubscribe();
        localStorage.removeItem(storageKey);
      } catch {}
      message =
        "Could not turn on notifications. Check browser support and try again.";
    } finally {
      progress = false;
    }
  }
  async function remove(id) {
    await exchange("alerts", id, { enabled: false });
    device = "";
    last = "";
    message = "";
    localStorage.removeItem(storageKey);
    const current = await navigator.serviceWorker?.getRegistration();
    const subscription = await current?.pushManager?.getSubscription();
    await subscription?.unsubscribe();
  }
  async function disable() {
    progress = true;
    const id = device;
    try {
      await queue;
      if (device === id) await remove(id);
    } catch {
      message = "Could not turn off notifications. Retry when connected.";
    } finally {
      progress = false;
    }
  }
</script>

{#if visible && (device || (publicPrices && availability?.available))}
  <details class="notifications">
    <summary>
      <Bell size={17} />{t("Price notifications")}<span>
        {device ? t("On") : t("Off")}
      </span>
    </summary>
    {#if device || canPush}
      <p>
        {t(
          "Get a notification after a refresh when a price target or saved search matches for the first time, matches again or gets cheaper.",
        )}
      </p>
      <p>
        {t(
          "If enabled, PriceScout stores your push subscription, price targets, watched searches and store filters for 90 days after the last sync. Turning this off deletes them from the server.",
        )}
      </p>
      {#if !count}<p>{t("Set a target price or watch a search first.")}</p>{/if}
      {#if device}
        <button class="pill" disabled={progress} onclick={disable}>
          {t("Turn off notifications")}
        </button>
      {:else}
        <button class="solid" disabled={progress || !count} onclick={enable}>
          {t("Turn on notifications")}
        </button>
      {/if}
    {:else}
      <p>
        {t(
          "Use a browser with Web Push. On iPhone, add PriceScout to the Home Screen and open it there.",
        )}
      </p>
    {/if}
    {#if message}<p role="status">{t(message)}</p>
      {#if device}<button
          class="pill"
          onclick={() => {
            last = "";
            configure();
          }}
        >
          {t("Retry")}
        </button>{/if}
    {/if}
  </details>
{/if}

<style>
  .notifications {
    border: 1px solid var(--line);
    margin: 14px 0;
    border-radius: 16px;
    padding: 0 16px;
    background: var(--surface);
    font-size: 14px;
  }
  summary {
    cursor: pointer;
    font-weight: 650;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 14px 0;
  }
  summary span {
    margin-left: auto;
    color: var(--green);
  }
  p {
    line-height: 1.55;
    margin-top: 0;
  }
  button {
    margin-bottom: 14px;
  }
</style>
