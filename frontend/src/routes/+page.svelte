<script>
  import {
    translate,
    dateLocale,
    language,
    startLanguage,
    chooseLanguage,
  } from "../language.svelte.js";
  import { theme, startTheme, chooseTheme } from "../theme.svelte.js";
  import "@fontsource-variable/inter";
  import { getContext, onMount, tick } from "svelte";
  import { changes, recentChanges } from "../history.js";
  import SourceHealth from "../SourceHealth.svelte";
  import History from "../History.svelte";
  import { bestOffers, currentDeals, dealBadge } from "../deals.js";
  import {
    indexProducts,
    groupProducts,
    overviewPath,
    productName,
  } from "../products.js";
  import ProductOverview from "../ProductOverview.svelte";
  import { alternatives } from "../comparison.js";
  import {
    registers,
    searchPool,
    comparisonPool,
    barcodeFlyers,
  } from "../catalogue.js";
  import PackComparison from "../PackComparison.svelte";
  import QuantityPrice from "../QuantityPrice.svelte";
  import {
    packRequest,
    namedDrink,
    piecePath,
    pieceRequest,
    readPieces,
  } from "../packs.js";
  import ListPlanner from "../ListPlanner.svelte";
  import TripPlanner from "../TripPlanner.svelte";
  import BasketPlans from "../BasketPlans.svelte";
  import BasketComparison from "../BasketComparison.svelte";
  import StoreFees from "../StoreFees.svelte";
  import {
    unavailable,
    listingReservations,
    repeatsListing,
    validFees,
    feeTotal,
    additionalFees,
  } from "../basket.js";
  import CommunityPrices from "../CommunityPrices.svelte";
  import { loadCommunity } from "../community.js";
  import PreviousPrices from "../PreviousPrices.svelte";
  import BarcodeLookup from "../BarcodeLookup.svelte";
  import ShelfCheck from "../ShelfCheck.svelte";
  import CheckLog from "../CheckLog.svelte";
  import { cleanChecks } from "../shelf.js";
  import { marketDay, onDay } from "../calendar.js";
  import { prepare, readSnapshot } from "../snapshot.js";
  import { downloadOffline } from "../offline.js";
  import { numericCode } from "../barcode.js";
  import Share from "../Share.svelte";
  import Branches from "../Branches.svelte";
  import { thumbnail } from "../photo.js";
  import Stores from "../Stores.svelte";
  import SharedBasket from "../SharedBasket.svelte";
  import SharedProduct from "../SharedProduct.svelte";
  import { basketPath, readBasket, isBasketLink } from "../shareBasket.js";
  import ShareIcon from "@lucide/svelte/icons/share-2";
  import { savedPrices, bookmark } from "../watch.js";
  import OfferReport from "../OfferReport.svelte";
  import SearchWatch from "../SearchWatch.svelte";
  import WatchedSearches from "../WatchedSearches.svelte";
  import { evaluateWatches, ruleKey, validRules } from "../searchWatches.js";
  import Saved from "../Saved.svelte";
  import TargetPrice from "../TargetPrice.svelte";
  import LastSeen from "../LastSeen.svelte";
  import PhoneLink from "../PhoneLink.svelte";
  import QrCode from "@lucide/svelte/icons/qr-code";
  import Compare from "../Compare.svelte";
  import CalendarDays from "@lucide/svelte/icons/calendar-days";
  import {
    eligible,
    areaStores,
    displayOffers,
    onlineStores,
    sourceName,
    weeklyFlyers,
  } from "../filters.js";
  const navigation = getContext("navigation");
  const productDepth = $derived(portable ? 0 : navigation.depth());
  let comparison = $state();
  let initialComparison = $state.raw(null);
  let linkOrigin = $state("");
  let missingProduct = $state("");
  let opening = $state("");
  let incoming = $state.raw(null);
  let showQR = $state(false);
  const phoneLink = $derived(
    !portable &&
      !!linkOrigin &&
      !/^https?:\/\/(?:localhost|127\.0\.0\.1|\[::1\])(?::|$)/.test(linkOrigin),
  );
  let sharedPacks = $state(0);
  let sharedPieces = $state.raw(null);
  import { itemPath, linkParams } from "../links.js";
  const detailPath = $derived(
    !selected
      ? "/"
      : overview
        ? overviewPath(overview)
        : sharedPieces
          ? piecePath(selected, sharedPieces)
          : itemPath(selected, sharedPacks),
  );
  function setSharedPacks(packs) {
    if (portable || modal !== "details" || !selected || sharedPacks === packs)
      return;
    sharedPacks = packs;
    if (packs) sharedPieces = null;
    navigation.replaceState(itemPath(selected, packs), {
      product: productDepth,
    });
  }
  function setSharedPieces(value) {
    if (
      portable ||
      modal !== "details" ||
      !selected ||
      (!value && !sharedPieces)
    )
      return;
    sharedPieces = value;
    if (value) sharedPacks = 0;
    navigation.replaceState(detailPath, { product: productDepth });
  }
  const searchPath = () =>
    q.trim() ? "/?q=" + encodeURIComponent(q.trim()) : "/";
  function followLink() {
    if (portable) return;
    const params = linkParams(location.search);
    const id = params.get("item");
    const packs = params.get("packs") || "";
    if (!data) {
      opening =
        id &&
        /^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,119}$/.test(id) &&
        !isBasketLink(location.hash)
          ? id
          : "";
      return;
    }
    opening = "";
    if (isBasketLink(location.hash)) {
      incoming = readBasket(location.hash);
      page = "basket";
      missingProduct = "";
      q = "";
      show("sharedBasket");
      return;
    }
    const key = params.get("product");
    const rows = products.get(key);
    missingOverview = !!key && !rows;
    if (rows) {
      const row = rows.find((r) => r.id === navigation.detail()?.id) || rows[0];
      show("details", row, true, 0, null, key);
      return;
    }
    missingProduct = id && !Object.hasOwn(index, id) ? id : "";
    if (id && !missingProduct)
      show(
        "details",
        index[id],
        true,
        /^[1-9]\d{0,2}$/.test(packs) ? Number(packs) : 0,
        namedDrink(index[id]) ? readPieces(params) : null,
      );
    else if (modal === "details" || modal === "sharedBasket") {
      if (params.has("q")) q = params.get("q") || "";
      dismiss();
    }
  }
  import Compass from "@lucide/svelte/icons/compass";
  import ScanBarcode from "@lucide/svelte/icons/scan-barcode";
  import Search from "@lucide/svelte/icons/search";
  import Heart from "@lucide/svelte/icons/heart";
  import ShoppingBasket from "@lucide/svelte/icons/shopping-basket";
  import Plus from "@lucide/svelte/icons/plus";
  import Minus from "@lucide/svelte/icons/minus";
  import X from "@lucide/svelte/icons/x";
  import SlidersHorizontal from "@lucide/svelte/icons/sliders-horizontal";
  import ChevronDown from "@lucide/svelte/icons/chevron-down";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import ChevronLeft from "@lucide/svelte/icons/chevron-left";
  import Check from "@lucide/svelte/icons/check";
  import Camera from "@lucide/svelte/icons/camera";
  import Info from "@lucide/svelte/icons/info";
  import Trash2 from "@lucide/svelte/icons/trash-2";
  import ShoppingBag from "@lucide/svelte/icons/shopping-bag";
  import {
    lookup,
    comparisonCategory,
    querySpec,
    searchFacets,
    filterFacets,
    hasCode,
    codeKey,
    money,
    lineTitle,
    lineDetail,
    norm,
    unit,
    amount,
    cost,
    gauge,
  } from "../search";
  import "./style.css";
  let data = $state.raw();
  let items = $state.raw([]);
  let later = $state.raw([]);
  let mode = $state("now");
  let settings = $state({
    channel: "all",
    member: false,
    onlyOffers: false,
    area: "",
  });
  let table = $state.raw(registers());
  let index = $state.raw(Object.create(null));
  let community = $state.raw(new Map());
  let byCode = $state.raw(new Map());
  let day = $state(marketDay());
  let downloading = $state(false);
  let failedDownload = $state(false);
  let undoCart = $state.raw(null);
  let q = $state("");
  let page = $state("search");
  let saved = $state([]);
  let checks = $state.raw([]);
  let bookmarks = $state.raw({});
  let targets = $state.raw({});
  const watchRows = $derived(
    data
      ? savedPrices(
          saved,
          bookmarks,
          targets,
          index,
          byCode,
          later,
          stores,
          settings,
          day,
        )
      : [],
  );
  let rules = $state.raw([]);
  let watchError = $state(false);
  const searchAlerts = $derived(
    data
      ? evaluateWatches(rules, table, items, later, stores, settings, day)
      : [],
  );
  const hits = $derived(
    watchRows.filter((row) => row.hit).length +
      searchAlerts.filter((r) => r.hit || r.next).length,
  );
  function updateWatch(original, value) {
    const others = rules.filter((r) => ruleKey(r) !== ruleKey(original));
    rules = value ? [value, ...others] : others;
    watchError = !remember("searchWatches", rules);
  }
  function reopenWatch(rule) {
    search(rule.q);
    fat = rule.fat;
    flavour = rule.flavour;
    size = rule.size;
    settings.onlyOffers = rule.offers;
    settings.member = settings.member && rule.member;
  }
  let cart = $state({});
  let fees = $state.raw({});
  let draft = $state("");
  let cartLabels = $state.raw({});
  let done = $state([]);
  const sharePath = $derived(basketPath(cart, done));
  let stores = $state([]);
  let sort = $state("best");
  let grouped = $state(true);
  let overview = $state("");
  let productView = $state("mine");
  let missingOverview = $state(false);
  const products = $derived(indexProducts(items, later));
  let photos = $state(true);
  let previousFilters;
  let fat = $state(0);
  let flavour = $state("");
  let size = $state("");
  let max = $state(40);
  let selected = $state.raw();
  let modal = $state("");
  let video = $state();
  let controls = $state.raw();
  let scanError = $state("");
  let manual = $state("");
  let error = $state("");
  let version = "";
  let published = false;
  let checked = 0;
  let pending = $state(false);
  let updating = $state(false);
  let loading = $state(0);
  let updateError = $state(false);

  async function checkLatest() {
    if (
      portable ||
      document.hidden ||
      updating ||
      Date.now() - checked < 10 * 60000
    )
      return;
    checked = Date.now();
    const previous = version;
    try {
      const res = await fetch("/api/v1/info", { cache: "no-store" });
      if (!res.ok) return;
      const info = await res.json();
      if (["127.0.0.1", "localhost"].includes(location.hostname))
        linkOrigin = info.shareOrigin || location.origin;
      if (previous && previous === version && info.catalogueETag && !updating)
        pending = info.catalogueETag !== version;
    } catch {
      // The phone may have left home. Keep the loaded prices and the basket.
    }
  }

  let dialog = $state();
  let searchbox = $state();
  let historyPanel = $state();
  const i = $derived(selected);
  const area = $derived(data?.areas?.[settings.area]);
  const nearby = $derived(
    data ? areaStores(data.areas, settings.area, Object.keys(data.stores)) : [],
  );
  const physical = $derived(
    nearby
      .filter((key) => table.channels.store[key])
      .sort((a, b) => data.stores[a].localeCompare(data.stores[b], "da")),
  );
  const coverage = $derived(
    settings.channel === "all"
      ? table.coverage
      : table.channels[settings.channel],
  );
  const available = $derived(
    nearby.filter((key) => settings.channel === "all" || coverage?.[key]),
  );
  const storeCount = $derived(
    available.filter((k) => stores.includes(k)).length,
  );
  function chooseChannel(key) {
    settings.channel = key;
    if (!storeCount) stores = [...available];
  }
  function chooseArea(key) {
    settings.area = key;
    const selectedBranches = Object.keys(data.areas[key]?.branches || {});
    stores = [...new Set([...stores, ...selectedBranches])];
    if (!stores.some((k) => nearby.includes(k)))
      stores = Object.keys(data.stores);
  }
  const groups = $derived(
    data
      ? Object.keys(data.stores).map((s) => [
          s,
          lines.filter((row) => row.store === s),
        ])
      : [],
  );
  const viewLabels = {
    search: "Søg",
    saved: "Gemte",
    scan: "Scan",
    basket: "Kurv",
    details: "Detaljer",
    sharedBasket: "Delt kurv",
    shareBasket: "Del kurv",
    stores: "Butikker",
    sources: "Priskilder",
  };
  const tabs = [
    ["search", Search],
    ["saved", Heart],
    ["scan", ScanBarcode],
    ["basket", ShoppingBasket],
  ];
  const popular = [
    "Hakket oksekød",
    "Monster",
    "Smør",
    "Aspargessnitter",
    "Pepsi Max",
    "Kaffe",
  ];
  const liveCamera =
    typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
  const portable = typeof window !== "undefined" && !!window.portableCatalogue;
  const coop = [
    "abc",
    "letkob",
    "kvickly",
    "brugsen",
    "superbrugsen",
    "365discount",
  ];

  const shortDate = (s) =>
    new Date(s + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
    });
  const date = (s) =>
    new Date(s + "T12:00:00").toLocaleDateString(dateLocale(), {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  const prefs = portable ? window.portablePrefs : null;
  const prefix = portable
    ? "ps-offline-" + (prefs?.stamp || "base") + "-"
    : "ps-";
  const remember = (key, value) => {
    try {
      localStorage.setItem(prefix + key, JSON.stringify(value));
      return true;
    } catch {
      return false;
    }
  };
  function setChecks(values) {
    checks = values;
    return remember("checks", values);
  }
  function removeCheck(entry) {
    setChecks(checks.filter((c) => c !== entry));
  }
  function restore(k, d) {
    try {
      return (
        JSON.parse(localStorage.getItem(prefix + k)) ?? prefs?.values[k] ?? d
      );
    } catch {
      return prefs?.values[k] ?? d;
    }
  }
  onMount(startLanguage);
  onMount(startTheme);
  onMount(() => {
    // Let SvelteKit restore page.state before reading the destination's
    // comparison filters and scroll position. A hash traversal may emit both events.
    let pendingLink;
    function restoreLink() {
      clearTimeout(pendingLink);
      pendingLink = setTimeout(followLink, 0);
    }
    loadCommunity(portable)
      .then((data) => (community = data))
      .catch(() => {});
    photos = restore("photos", true) !== false;
    saved = restore("saved", []);
    checks = cleanChecks(restore("checks", []));
    bookmarks = restore("bookmarks", {});
    targets = restore("targets", {});
    rules = validRules(restore("searchWatches", []));
    grouped = restore("grouped", true) !== false;
    settings = { ...settings, ...restore("filterSettings", {}) };
    cart = restore("cart", {});
    cartLabels = restore("cartLabels", {});
    done = restore("done", []);
    q = new URLSearchParams(location.search).get("q") || "";
    linkOrigin = location.origin;
    if (!portable) {
      window.addEventListener("popstate", restoreLink);
      window.addEventListener("hashchange", restoreLink);
      followLink();
      published = !!document.querySelector("link[data-manifest]");
      if (!published) checkLatest();
    }
    load();
    const clock = setInterval(checkDay, 60000);
    window.addEventListener("pageshow", checkDay);
    document.addEventListener("visibilitychange", checkDay);
    if (!portable) import("@zxing/browser").catch(() => {});
    return () => {
      stop();
      clearInterval(clock);
      clearTimeout(pendingLink);
      window.removeEventListener("popstate", restoreLink);
      window.removeEventListener("hashchange", restoreLink);
      window.removeEventListener("pageshow", checkDay);
      document.removeEventListener("visibilitychange", checkDay);
    };
  });
  function found(batch) {
    const all = stores.length === Object.keys(data.stores).length;
    install({ ...data, items: [...data.items] }, batch, {
      table,
      available: items,
      later,
      day,
    });
    if (all) stores = Object.keys(data.stores);
  }
  function resetFilters() {
    settings = {
      channel: "all",
      member: true,
      onlyOffers: false,
      area: settings.area,
    };
    stores = Object.keys(data.stores);
    mode = "now";
  }
  function install(d, extra, prepared) {
    let active = prepared?.day === day ? prepared : prepare(d, day);
    if (extra?.items?.length) {
      let changed = false;
      const ids = new Set();
      for (const row of extra.items) {
        if (
          !row.id ||
          !row.store ||
          row.codes.length !== 1 ||
          !onDay(row, day) ||
          row.starts > day ||
          ids.has(row.id)
        )
          continue;
        const old = active.table.byCode
          .get(codeKey(row.codes[0]))
          ?.find((i) => i.store === row.store);
        if (old) {
          if (
            !old.stale ||
            old.codes.length !== 1 ||
            old.flyer ||
            old.future?.length ||
            (old.starts && old.ends)
          )
            continue;
          const pos = d.items.findIndex((i) => i.id === old.id);
          if (pos === -1) continue;
          const replacement = { ...row, id: old.id };
          if (row.qty && old.qty === row.qty && old.unit === row.unit) {
            replacement.h = [...changes(row), ...changes(old)];
            replacement.dailyRuns = old.dailyRuns;
          }
          d.items[pos] = replacement;
        } else {
          if (active.table.byId[row.id]) continue;
          d.items.push(row);
        }
        changed = true;
        ids.add(row.id);
        d.stores[row.store] ??= extra.stores[row.store];
        if (!d.dates[row.store] || d.dates[row.store] < row.sourceDay)
          d.dates[row.store] = row.sourceDay;
      }
      if (changed) active = prepare(d, day);
    }
    table = active.table;
    index = table.byId;
    byCode = table.byCode;
    later = active.later;
    items = active.available;
    data = d;
  }
  function checkDay() {
    checkLatest();
    const next = marketDay();
    if (!data || day === next) return;
    day = next;
    install(data);
    checkSelected();
  }
  function checkSelected() {
    if (selected) {
      if (overview) {
        const group = products.get(overview);
        if (group)
          selected = group.find((r) => r.id === selected.id) || group[0];
        else {
          missingOverview = true;
          dismiss();
        }
      } else if (index[selected.id]) selected = index[selected.id];
      else {
        missingProduct = selected.id;
        dismiss();
      }
    }
  }
  async function offlineCopy() {
    downloading = true;
    failedDownload = false;
    try {
      await downloadOffline({
        saved,
        checks,
        bookmarks,
        targets,
        searchWatches: rules,
        fees,
        grouped,
        cart,
        cartLabels,
        done,
        filterSettings: settings,
        stores,
        "all-stores": stores.length === Object.keys(data.stores).length,
        extra: {
          stores: data.stores,
          items: items.filter((i) => i.codeSource === "checked"),
        },
      });
    } catch {
      failedDownload = true;
    } finally {
      downloading = false;
    }
  }
  async function load() {
    if (updating) return;
    const first = !data;
    updating = true;
    loading = 0;
    updateError = false;
    error = "";
    try {
      const discoveries = portable
        ? null
        : fetch("/api/v1/discoveries")
            .then((r) => (r.ok ? r.json() : null))
            .catch(() => null);
      let res;
      let release = "";
      if (portable) {
        const bytes = Uint8Array.from(atob(window.portableCatalogue), (c) =>
          c.charCodeAt(0),
        );
        res = new Response(
          new Blob([bytes])
            .stream()
            .pipeThrough(new DecompressionStream("gzip")),
        );
      } else if (published) {
        const manifest = await fetch("/api/v1/info");
        if (!manifest.ok) throw Error();
        const info = await manifest.json();
        if (
          info.catalog !== "/api/v1/catalog?compact=true" &&
          !/^\/catalog\/dk\/[a-f0-9]{64}\.json$/.test(info.catalog)
        )
          throw Error();
        release = info.catalogueETag;
        checked = Date.now();
        res = await fetch(info.catalog);
      } else res = await fetch("/api/v1/catalog?compact=true");
      if (!res.ok) throw Error();
      const { data: d, ready } = await readSnapshot(res, day, (value) => {
        if (first) loading = value;
      });
      if (!Array.isArray(d.items) || !d.items.length || !d.stores || !d.day)
        throw Error();
      install(d, portable ? prefs?.values.extra : await discoveries, ready);
      fees = validFees(first ? restore("fees", {}) : fees, d.stores);
      const legacy = saved.filter((id) => !bookmarks[id] && index[id]);
      if (legacy.length) {
        bookmarks = {
          ...bookmarks,
          ...Object.fromEntries(
            legacy.map((id) => [id, bookmark(index[id], d.stores, day)]),
          ),
        };
        remember("bookmarks", bookmarks);
      }
      version = release || res.headers.get("etag") || "";
      pending = false;
      if (!d.areas?.[settings.area]) settings.area = "";
      stores = restore("stores", Object.keys(d.stores)).filter(
        (s) => d.stores[s],
      );
      if (
        !stores.some((k) => nearby.includes(k)) ||
        restore("all-stores", false) ||
        (restore("all-stores", null) === null &&
          stores.length === 15 &&
          stores.includes("bilka"))
      )
        stores = Object.keys(d.stores);

      if (first) followLink();
      else {
        checkSelected();
        loadCommunity(false)
          .then((value) => (community = value))
          .catch(() => {});
      }
    } catch {
      if (first) error = "Kunne ikke hente priserne. Tjek forbindelsen.";
      else updateError = true;
    } finally {
      updating = false;
    }
  }
  const scanned = $derived(numericCode(q.trim()) ? q.trim() : "");
  const beef = $derived(spec.kind === "beef");
  const spec = $derived(querySpec(q));
  const beerMode = $derived(
    spec.zeroOnly ? 2 : spec.kind === "beer-free" ? 1 : 0,
  );
  const beerSwitch = $derived(
    ["beer", "beer-free"].includes(spec.kind) &&
      !spec.form &&
      !spec.qty &&
      !spec.count &&
      !spec.q,
  );
  function chooseBeer(term) {
    q = term;
    max = 40;
    if (!portable) navigation.replaceState(searchPath(), {});
  }
  const criteria = $derived({ ...settings });
  const sellerSet = $derived(new Set(stores));
  const advertised = $derived(
    barcodeFlyers(table, scanned, criteria, sellerSet),
  );
  const allowed = $derived(items.filter((i) => eligible(i, criteria)));
  const nextList = $derived(
    later
      .filter((i) => eligible(i, criteria) && sellerSet.has(i.store))
      .sort((a, b) => a.starts.localeCompare(b.starts)),
  );
  const futureMatches = $derived(
    q.trim().length > 1
      ? lookup(nextList, q, sort, stores, beef ? fat : 0)
      : nextList,
  );
  const currentMatches = $derived(
    q.trim().length > 1
      ? displayOffers(
          lookup(
            searchPool(table, allowed, q, criteria),
            q,
            sort,
            sellerSet,
            beef ? fat : 0,
          ),
        )
      : [],
  );
  const showUpcoming = $derived(mode === "later" && page === "search");
  const facets = $derived(
    searchFacets([...currentMatches, ...(q.trim() ? futureMatches : [])], q),
  );
  const activeFlavour = $derived(
    facets.flavours.includes(flavour) ? flavour : "",
  );
  const activeSize = $derived(
    facets.sizes.some(([k]) => k === size) ? size : "",
  );
  const searchRule = $derived.by(() => {
    const sizeRow = facets.sizes.find(([key]) => key === activeSize)?.[1];
    const current = {
      q: q.trim(),
      fat: beef ? fat : 0,
      flavour: activeFlavour,
      size: activeSize,
      sizeLabel: sizeRow ? amount(sizeRow) : "",
      offers: settings.onlyOffers,
      member: settings.member,
    };
    return rules.find((r) => ruleKey(r) === ruleKey(current)) || current;
  });
  const nextMatches = $derived(
    filterFacets(futureMatches, activeFlavour, activeSize),
  );
  const results = $derived(
    filterFacets(currentMatches, activeFlavour, activeSize),
  );
  const members = $derived(items.filter((row) => row.member));
  const memberCount = $derived.by(() => {
    if (page !== "search" || q.trim().length < 2) return 0;
    const includeMember = { ...criteria, member: true };
    const pool = showUpcoming ? later.filter((row) => row.member) : members;
    const offers = lookup(
      pool.filter((row) => eligible(row, includeMember)),
      q,
      sort,
      sellerSet,
      beef ? fat : 0,
    );
    return filterFacets(
      showUpcoming ? offers : displayOffers(offers),
      activeFlavour,
      activeSize,
    ).length;
  });
  // Count individual offers before grouping identical packs. Include unchecked
  // shops so shoppers can tell which filter is hiding a useful result.
  const shopHits = $derived.by(() => {
    if (modal !== "stores" || page !== "search" || q.trim().length < 2)
      return null;
    let rows = showUpcoming ? nextMatches : results;
    if (storeCount !== available.length) {
      const pool = showUpcoming
        ? later.filter((r) => eligible(r, criteria))
        : searchPool(table, allowed, q, criteria);
      const hits = lookup(pool, q, sort, available, beef ? fat : 0);
      rows = filterFacets(
        showUpcoming ? hits : displayOffers(hits),
        activeFlavour,
        activeSize,
      );
    }
    const counts = new Map();
    for (const { store } of rows)
      counts.set(store, (counts.get(store) || 0) + 1);
    return counts;
  });
  const groupedHits = $derived(
    !scanned && page === "search" && !showUpcoming && q.trim()
      ? groupProducts(results, q, products, sellerSet, criteria, day)
      : null,
  );
  const canGroup = $derived(!!groupedHits?.counts.size);
  const groupActive = $derived(grouped && canGroup);
  function groupResults(active) {
    grouped = active;
    remember("grouped", grouped);
    max = 40;
  }
  let offerView = $state("best");
  const home = $derived(page === "search" && !q.trim());
  const ranked = $derived(bestOffers(items, byCode, sellerSet, criteria, day));
  const showBest = $derived(
    home && !showUpcoming && offerView === "best" && storeCount >= 2,
  );
  const deals = $derived(
    showBest ? [...ranked.keys()] : currentDeals(allowed, sellerSet),
  );
  function chooseOffers(view) {
    mode = "now";
    offerView = view;
    max = 40;
  }
  const reserved = $derived(listingReservations(cart, index));
  function basketIssue(k) {
    const row = index[k];
    return (
      unavailable(row, cart[k], settings.area) ||
      (row && repeatsListing(row, reserved)
        ? "Samme stregkode to gange i butikken. Behold én pris."
        : "")
    );
  }
  const lines = $derived(
    data
      ? Object.keys(cart)
          .filter((k) => !basketIssue(k))
          .map((k) => index[k])
      : [],
  );
  const total = $derived(lines.reduce((v, i) => v + cost(i, cart[i.id]), 0));
  const fee = $derived(
    feeTotal(
      fees,
      lines.map((row) => row.store),
    ),
  );
  const extraFees = $derived(additionalFees(fees, lines));
  const pant = $derived(
    lines.reduce((v, i) => v + (i.deposit || 0) * cart[i.id], 0),
  );
  const count = $derived(Object.values(cart).reduce((a, b) => a + b, 0));
  const missing = $derived(data ? Object.keys(cart).filter(basketIssue) : []);
  // A stale or out-of-area listing can still identify a live equivalent.
  // An unknown ID or a repeated listing cannot safely be priced or dropped.
  const comparisonLines = $derived(
    missing.some(
      (k) =>
        !index[k] || done.includes(k) || repeatsListing(index[k], reserved),
    )
      ? []
      : [...lines, ...missing.map((k) => index[k])],
  );
  const visible = $derived(
    showUpcoming
      ? nextMatches
      : groupActive
        ? groupedHits.rows
        : q.trim()
          ? results
          : deals,
  );
  $effect(() => {
    if (data) {
      const currentFilters = JSON.stringify([stores, settings]);
      const firstLoad = previousFilters === undefined;
      if (previousFilters === currentFilters) return;
      previousFilters = currentFilters;
      if (firstLoad) return;
      remember("stores", stores);
      remember("filterSettings", settings);
      remember("all-stores", stores.length === Object.keys(data.stores).length);
    }
  });
  $effect(() => {
    if (!data) return;
    const labels = Object.fromEntries(
      Object.keys(cart).map((k) => {
        const row = index[k];
        return [
          k,
          row
            ? [lineTitle(row), amount(row), data.stores[row.store]]
                .filter(Boolean)
                .join(" · ")
            : cartLabels[k] || k,
        ];
      }),
    );
    if (JSON.stringify(labels) !== JSON.stringify(cartLabels)) {
      cartLabels = labels;
      remember("cartLabels", labels);
    }
  });
  function applyCart(value, undo = false) {
    undoCart = undo ? null : { ...cart };
    cart = { ...value };
    remember("cart", cart);
  }
  let undoButton = $state();
  async function applyComparison(value) {
    applyCart(value);
    await tick();
    undoButton?.focus();
  }
  function change(i, n) {
    undoCart = null;
    if (n > 0 && repeatsListing(i, reserved)) {
      alert(
        translate(
          "Samme stregkode fra butikken er allerede i kurven. Ret antallet dér.",
        ),
      );
      return;
    }
    if (n > 0 && i.limit && !i.over && (cart[i.id] || 0) + n > i.limit) {
      alert(
        translate("Maks. ") + i.limit + " " + translate("til denne pris") + ".",
      );
      return;
    }
    const k = i.id;
    cart = { ...cart, [k]: (cart[k] || 0) + n };
    if (cart[k] < 1) {
      delete cart[k];
      done = done.filter((x) => x !== k);
      remember("done", done);
    }
    remember("cart", cart);
  }
  function setTarget(id, price) {
    const value = { ...targets };
    if (price) value[id] = price;
    else delete value[id];
    targets = value;
    remember("targets", targets);
  }
  function toggle(i) {
    if (saved.includes(i.id)) {
      saved = saved.filter((k) => k !== i.id);
      const old = { ...bookmarks };
      delete old[i.id];
      bookmarks = old;
      if (targets[i.id]) setTarget(i.id, null);
    } else {
      saved = [i.id, ...saved];
      bookmarks = { ...bookmarks, [i.id]: bookmark(i, data.stores, day) };
    }
    remember("saved", saved);
    remember("bookmarks", bookmarks);
  }
  function stop() {
    controls?.stop();
    video?.srcObject?.getTracks().forEach((x) => x.stop());
  }
  function dismiss() {
    stop();
    modal = "";
    overview = "";
    selected = null;
    dialog?.close();
  }
  function close() {
    if (modal === "sharedBasket") {
      incoming = null;
      navigation.replaceState("/", {});
    }
    if (modal === "details" && !portable) {
      if (productDepth) history.go(-productDepth);
      else navigation.replaceState(searchPath(), {});
    }
    dismiss();
  }
  async function show(
    dialogName,
    i = null,
    fromURL = false,
    packs = 0,
    pieces = null,
    key = "",
  ) {
    if (i && !portable && !fromURL) {
      const path = key ? overviewPath(key) : itemPath(i, packs);
      if (modal !== "details" || !selected) {
        navigation.replaceState(searchPath(), {});
        navigation.pushState(path, { product: 1 });
      } else if (selected.id !== i.id || overview !== key) {
        const depth = productDepth || 1;
        const previous = {
          product: depth,
          detail: {
            id: selected.id,
            productView,
            scroll: dialog.scrollTop,
            comparison: comparison?.currentView(),
          },
        };
        // A shared link has no in-app search entry yet. Give the close button
        // a safe destination on this origin before following a second item.
        if (!productDepth) {
          navigation.replaceState(searchPath(), {});
          navigation.pushState(detailPath, previous);
        } else navigation.replaceState(detailPath, previous);
        // Leave headroom for the search entry on browsers with a small history.
        if (depth < 24) navigation.pushState(path, { product: depth + 1 });
        else navigation.replaceState(path, { product: depth });
      } else {
        navigation.replaceState(path, {
          product: productDepth,
        });
      }
    }
    const restored = fromURL && i && navigation.detail();
    const detail = restored && restored.id === i?.id ? restored : null;
    initialComparison = detail?.comparison ?? null;
    sharedPacks = packs;
    sharedPieces = pieces;
    showQR = false;
    if (i) missingProduct = "";
    overview = key;
    productView = detail?.productView ?? "mine";
    selected = i;
    modal = dialogName;
    manual = "";
    scanError = "";
    await tick();
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = detail?.scroll ?? 0;
  }
  function go(destination) {
    close();
    opening = "";
    if (destination === "scan") {
      show("scan");
      return;
    }
    missingProduct = "";
    page = destination;
    mode = "now";
    q = "";
    max = 40;
    sort = "best";
    fat = 0;
    size = "";
    flavour = "";
    window.scrollTo(0, 0);
    if (!portable) navigation.replaceState("/", {});
  }
  function search(text) {
    go("search");
    q = text;
    if (!portable) navigation.replaceState(searchPath(), {});
  }
  async function camera() {
    scanError = "";
    if (!navigator.mediaDevices?.getUserMedia) {
      scanError =
        "Livekamera kræver HTTPS. Tag et billede af stregkoden eller indtast nummeret.";
      return;
    }
    try {
      const { BrowserMultiFormatReader } = await import("@zxing/browser");
      controls = await new BrowserMultiFormatReader().decodeFromConstraints(
        { video: { facingMode: { ideal: "environment" } } },
        video,
        (r, e, c) => {
          if (r && numericCode(r.getText())) {
            c.stop();
            search(r.getText());
          }
        },
      );
      if (modal !== "scan") stop();
    } catch {
      scanError =
        "Kameraet kunne ikke åbnes. Brug et billede eller indtast koden.";
    }
  }
  async function photo(e) {
    const f = e.target.files[0];
    if (!f) return;
    const url = URL.createObjectURL(f);
    try {
      const { BrowserMultiFormatReader } = await import("@zxing/browser");
      const r = await new BrowserMultiFormatReader().decodeFromImageUrl(url);
      if (!numericCode(r.getText())) throw Error();
      search(r.getText());
    } catch {
      scanError = "Koden kunne ikke læses. Prøv igen tættere på.";
    } finally {
      URL.revokeObjectURL(url);
      e.target.value = "";
    }
  }
  const pack = $derived(
    page === "search" && !showUpcoming && q.trim()
      ? packRequest(results, q, (kind) =>
          (table.kinds.get(kind) || []).filter(
            (row) => sellerSet.has(row.store) && eligible(row, criteria),
          ),
        )
      : null,
  );
  const pieceItems = $derived(
    namedDrink(selected)
      ? (table.families.get(selected.family) || []).filter(
          (row) => sellerSet.has(row.store) && eligible(row, criteria),
        )
      : [],
  );
  const selectedPieces = $derived(
    pieceRequest(selected, pieceItems, sharedPieces),
  );
  const matches = $derived(
    selected
      ? alternatives(
          selected,
          comparisonPool(table, allowed, selected, criteria),
          sellerSet,
        )
      : null,
  );
  const futurePrices = $derived(
    selected ? alternatives(selected, nextList, stores) : null,
  );
  const category = $derived(comparisonCategory(selected));
  const comparisonScope = $derived(
    [
      storeCount < available.length
        ? storeCount +
          translate(" af ") +
          available.length +
          translate(" butikker")
        : "",
      settings.channel === "store"
        ? translate("Kun fysiske butikker")
        : settings.channel === "online"
          ? translate("Kun online")
          : "",
      settings.onlyOffers ? translate("Kun tilbud") : "",
    ]
      .filter(Boolean)
      .join(" · "),
  );
  function expandStores() {
    settings.channel = "all";
    settings.onlyOffers = false;
    stores = Object.keys(data.stores);
  }
  function openCategory() {
    const text = category.name;
    const maxFat = selected.kind === "beef" && beef ? fat : 0;
    dismiss();
    search(text);
    fat = maxFat;
    sort = "unit";
  }
  const hasComparisons = $derived(
    !!(selected && (category || comparisonScope)) ||
      [matches, futurePrices].some(
        (group) =>
          group &&
          (group.same.length ||
            group.related.length ||
            group.packs.length ||
            group.conflicts.length),
      ),
  );
  const indication = $derived(
    selected && !selected.upcoming && !selected.flyer
      ? gauge(recentChanges(selected, day, 365), selected.price)
      : null,
  );
  function openProduct(e, i, key = "") {
    if (
      !portable &&
      e &&
      (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button > 0)
    )
      return;
    e?.preventDefault();
    show("details", i, false, 0, null, key);
  }
  function scrollHistory() {
    historyPanel?.scrollIntoView({ block: "start", behavior: "instant" });
  }
</script>

<svelte:head>
  <title
    >{overview
      ? productName(selected) + " | PriceScout"
      : selected
        ? lineTitle(selected) +
          " · " +
          data.stores[selected.store] +
          " | PriceScout"
        : translate("PriceScout · Sammenlign dagligvarer")}</title
  >
</svelte:head>

{#snippet shelf(item, scan, same)}
  <ShelfCheck
    {item}
    {scan}
    {same}
    stores={sellerSet}
    retailers={data.stores}
    {physical}
    {day}
    {date}
    settings={criteria}
    {checks}
    onchange={setChecks}
    onremove={removeCheck}
  />
{/snippet}

<header>
  <div class="wrap bar">
    <button class="logo" onclick={() => go("search")}>
      <span><Compass size={27} /></span>PriceScout
    </button>
    <nav>
      {#each tabs as [tab, Icon]}<button
          class={{ active: tab === page }}
          onclick={() => go(tab)}
        >
          <Icon size={20} />{translate(
            viewLabels[tab],
          )}{#if tab === "basket" && count}<b>
              {count}
            </b>{:else if tab === "saved" && hits}<b aria-hidden="true">
              {hits}
            </b>{/if}
        </button>{/each}
    </nav>
    <div class="preferences">
      <label class="locale">
        <span>{language.current.toUpperCase()}</span>
        <select
          aria-label={translate("Sprog")}
          value={language.preference}
          onchange={(e) => chooseLanguage(e.currentTarget.value)}
        >
          <option value="auto">{translate("Automatisk")}</option>
          <option value="da">Dansk</option>
          <option value="en">English</option>
        </select>
      </label>
      <button
        class="region"
        title={area?.name || translate("Danmark")}
        onclick={() => show("stores")}
      >
        <i></i>
        <span>{area?.name || "DK"}</span>
        <ChevronDown size={16} />
      </button>
    </div>
  </div>
</header>
{#snippet updateNotice()}
  {#if pending && data && !portable}
    <div class="latest-prices" role="status">
      <span>
        {updateError
          ? translate("Ingen forbindelse. Tidligere priser vises stadig.")
          : translate("Der er nye priser klar.")}
      </span>
      <button class="pill" onclick={load} disabled={updating}>
        {updating ? translate("Henter…") : translate("Opdatér priser")}
      </button>
    </div>
  {/if}
{/snippet}

<main class="wrap">
  {#if !modal}{@render updateNotice()}{/if}
  {#if data && (portable || data.day < day)}
    <p class="notice">
      {translate("Priser fra")}
      {date(data.day)}
      {translate("· Udløbne tilbud med kendt slutdato er skjult.")}
    </p>
  {/if}
  {#if missingOverview}<p role="status">
      {translate("Varen findes ikke længere i kataloget.")}
    </p>{/if}
  {#if missingProduct && data}
    {#key missingProduct}
      <LastSeen
        id={missingProduct}
        datestamp={date}
        {day}
        {search}
        {portable}
        retailers={data.stores}
        local={data.items.find((r) => r.id === missingProduct) ||
          data.upcoming?.find((r) => r.id === missingProduct)}
      />
    {/key}
  {/if}
  {#if opening && !data}
    {#key opening}
      <SharedProduct id={opening} {date} close={() => go("search")} />
    {/key}
  {:else if page === "search"}
    <section class={["hero", { compact: q.trim() }]}>
      {#if !q.trim()}<h1>{translate("Find den bedste pris")}<span>.</span></h1>
        <p>
          {storeCount === 1
            ? translate("Viser priser fra ") +
              data.stores[available.find((k) => stores.includes(k))] +
              "."
            : storeCount
              ? translate("Sammenlign dagligvarer på tværs af ") +
                storeCount +
                translate(" butikker.")
              : translate("Sammenlign danske dagligvarepriser.")}
        </p>{/if}
      <form
        class="search"
        onsubmit={(e) => {
          e.preventDefault();
          searchbox.blur();
          if (!portable) navigation.replaceState(searchPath(), {});
        }}
      >
        <Search /><input
          bind:this={searchbox}
          bind:value={q}
          maxlength="100"
          enterkeyhint="search"
          oninput={() => {
            if (missingProduct) {
              missingProduct = "";
              if (!portable) navigation.replaceState("/", {});
            }
            max = 40;
            fat = 0;
            size = "";
            flavour = "";
          }}
          placeholder={translate("Søg efter varer eller stregkode")}
          aria-label={translate("Søg efter varer")}
        />
        {#if q}<button
            type="button"
            aria-label={translate("Ryd")}
            onclick={() => search("")}
          >
            <X />
          </button>{/if}
        <button
          type="button"
          class="scan"
          onclick={() => show("scan")}
          aria-label={translate("Scan stregkode")}
        >
          <ScanBarcode />
        </button>
      </form>
      {#if !q.trim()}<div class="chips">
          {#each popular as word}<button onclick={() => search(word)}>
              {translate(word)}
            </button>{/each}
        </div>{/if}
    </section>
  {/if}
  {#if error}<p>{translate(error)}</p>
    <button class="solid" onclick={load}>{translate("Prøv igen")}</button>
  {:else if !data}
    <div class="loading">
      <progress
        aria-label={translate("Henter priser")}
        max="100"
        value={loading || undefined}
      ></progress>
      <p>
        {opening
          ? translate("Henter sammenligninger…")
          : translate("Henter priser…")}{loading ? " " + loading + " %" : ""}
      </p>
    </div>
  {:else}
    {#if page === "basket"}
      <div class="row cart-heading">
        <h1>{translate("Indkøbskurv")}</h1>
        {#if !portable && Object.keys(cart).some((k) => !done.includes(k))}
          <button
            class="pill"
            aria-label={translate("Del kurv")}
            onclick={() => show("shareBasket")}
          >
            <ShareIcon size={16} />
            {translate("Del")}
          </button>
        {/if}
      </div>
      {#if missing.length}<p>
          {translate("Disse varer er udeladt af summen.")}
        </p>
        {#each missing as k}
          <div class="line">
            <span>
              {cart[k]} × {cartLabels[k] || k}
              <small>{translate(basketIssue(k))}</small>
            </span>
            {#if index[k]?.limit && cart[k] > index[k].limit && !index[k].stale && !index[k].upcoming}
              <button
                class="pill"
                onclick={() => change(index[k], index[k].limit - cart[k])}
              >
                {translate("Brug")}
                {index[k].limit}
              </button>
            {/if}
            <button class="pill" onclick={() => change({ id: k }, -cart[k])}>
              {translate("Fjern")}
            </button>
          </div>
        {/each}{/if}
      {#if lines.length}
        {const countStores = $derived(
          groups.filter(([, group]) => group.length).length,
        )}
        <div class="total">
          <div>
            <small>
              {translate("Varer med pris ·")}
              {lines.reduce((sum, row) => sum + cart[row.id], 0)}
              {translate("stk.")}
              · {countStores}
              {countStores === 1 ? translate("butik") : translate("butikker")}
            </small>
            <h2>{money(total)} kr.</h2>
          </div>
          <div class="charges">
            {#if fee}<div>
                {translate("Mine tillæg")} <span>+{money(fee)} kr.</span>
              </div>{/if}
            <div>{translate("Kendt pant")} <span>+{money(pant)} kr.</span></div>
            <strong>
              {missing.length ? translate("Delsum") : translate("I alt")}
              {money(total + fee + pant)} kr.
            </strong>
          </div>
        </div>
        <p>
          {Object.keys(fees).length
            ? translate(
                "Vejledende. Kun dine egne tillæg er medregnet. Tjek pant og minimumskøb.",
              )
            : translate(
                "Vejledende. Pant kan mangle, og fragt er ikke medregnet.",
              )}
        </p>
        {#if lines.some((i) => i.variants || i.member || i.limited)}<p
            class="notice"
          >
            {translate(
              "Tjek variant, butik og medlemskrav for de valgte tilbud.",
            )}
          </p>{/if}
        {#if undoCart}
          <div class="notice cart-updated" role="status">
            {translate("Kurv opdateret.")}
            <button
              bind:this={undoButton}
              class="pill"
              onclick={() => applyCart(undoCart, true)}
            >
              {translate("Fortryd")}
            </button>
          </div>
        {/if}
      {/if}
      {#if comparisonLines.length > 1 && comparisonLines.some((r) => !done.includes(r.id))}
        <BasketComparison
          lines={comparisonLines}
          {cart}
          {done}
          stores={available.filter((s) => sellerSet.has(s))}
          {table}
          settings={criteria}
          {fees}
          retailers={data.stores}
          onapply={applyComparison}
          onselect={(i) => show("details", i)}
          onfilters={() => show("stores")}
        />
      {/if}
      <ListPlanner
        {items}
        {table}
        {cart}
        {done}
        {settings}
        {stores}
        fees={extraFees}
        retailers={data.stores}
        bind:draft
        onapply={applyCart}
        onselect={(i) => show("details", i)}
        onfilters={() => show("stores")}
      />
      {#if !portable}<TripPlanner
          {cart}
          {done}
          {settings}
          {stores}
          {fees}
          {day}
          {draft}
          {index}
        />{/if}
      <StoreFees
        {fees}
        {lines}
        available={nearby}
        retailers={data.stores}
        onchange={(updated) => {
          fees = updated;
          remember("fees", updated);
        }}
      />
      {#if lines.length}
        <BasketPlans
          {lines}
          {cart}
          {done}
          {missing}
          {stores}
          {byCode}
          {settings}
          {day}
          total={total + fee}
          subtotal={total}
          {fees}
          retailers={data.stores}
          onapply={applyCart}
        />
        {#each groups as [s, group]}
          {#if group.length}<div class="row store-sum">
              <h2>
                {data.stores[s]}{#if fees[s]}<small>
                    + {money(fees[s])}
                    {translate("kr. i tillæg")}
                  </small>{/if}
              </h2>
              <strong>
                {money(group.reduce((sum, i) => sum + cost(i, cart[i.id]), 0))} kr.
              </strong>
            </div>
            {#each [...new Set(group
                  .map((row) => row.storeNotice)
                  .filter(Boolean))] as notice}
              <p class="notice">{notice}</p>
            {/each}
            {#each group as i}<div class="line">
                <button
                  class={["box", { checked: done.includes(i.id) }]}
                  aria-label={translate("Købt")}
                  aria-pressed={done.includes(i.id)}
                  onclick={() => {
                    undoCart = null;
                    done = done.includes(i.id)
                      ? done.filter((x) => x !== i.id)
                      : [...done, i.id];
                    remember("done", done);
                  }}
                >
                  {#if done.includes(i.id)}<Check size={18} />{/if}
                </button>
                <button
                  class={["desc", { strike: done.includes(i.id) }]}
                  onclick={() => show("details", i)}
                >
                  {lineTitle(i)}<small>
                    {amount(i)} · {money(cost(i, cart[i.id]))} kr.{i.member
                      ? translate(" · Medlem")
                      : ""}{i.variants ? translate(" · Tjek variant") : ""}
                  </small>
                </button>
                {@render step(i)}
              </div>{/each}{/if}
        {/each}
        <button
          class="pill"
          onclick={() => {
            if (confirm("Tøm kurven?")) {
              undoCart = null;
              cart = {};
              done = [];
              remember("cart", cart);
              remember("done", done);
            }
          }}
        >
          <Trash2 size={16} />{translate("Tøm kurv")}
        </button>
      {:else}<p>
          {translate(
            "Tilføj varer med plusknappen for at samle din indkøbsliste.",
          )}
        </p>
        <button class="solid" onclick={() => go("search")}>
          {translate("Find varer")}
        </button>{/if}
    {:else}
      <div class="row">
        {#if canGroup}
          <div
            class="group-results"
            role="group"
            aria-label={translate("Søgeresultater")}
          >
            <button aria-pressed={!grouped} onclick={() => groupResults(false)}>
              {translate("Alle")} <span>{results.length}</span>
            </button>
            <button aria-pressed={grouped} onclick={() => groupResults(true)}>
              {translate("Samlet")} <span>{groupedHits.rows.length}</span>
            </button>
          </div>
        {:else}
          <h2>
            {page === "saved"
              ? translate("Gemte varer")
              : showUpcoming
                ? translate("Kommende tilbud")
                : pack?.alternative
                  ? translate("Kombinationer")
                  : q.trim()
                    ? translate("Søgeresultater")
                    : showBest
                      ? translate("Bedste tilbud lige nu")
                      : translate("Aktuelle tilbud")}
            {#if !pack?.alternative}<small>
                {page === "saved"
                  ? saved.length + rules.length
                  : visible.length}
              </small>{/if}
          </h2>
        {/if}
        <button class="pill" onclick={() => show("stores")}>
          <SlidersHorizontal size={16} />
          {translate("Butikker ·")}
          {storeCount}
        </button>
      </div>
      {#if page === "search"}
        <div class={["view-toggle", { "offer-tabs": home }]}>
          {#if home}
            <button
              disabled={storeCount < 2}
              aria-pressed={showBest}
              onclick={() => chooseOffers("best")}
            >
              {translate("Bedste")}
            </button>
            <button
              aria-pressed={!showUpcoming && !showBest}
              onclick={() => chooseOffers("all")}
            >
              {translate("Alle tilbud")}
            </button>
          {:else}
            <button
              aria-pressed={!showUpcoming}
              onclick={() => {
                mode = "now";
                max = 40;
              }}
            >
              {translate("Nu")}
            </button>
          {/if}
          <button
            aria-pressed={showUpcoming}
            onclick={() => {
              mode = "later";
              max = 40;
            }}
          >
            <CalendarDays size={15} />
            {translate("Kommende ·")}
            {nextMatches.length}
          </button>
          {#if !home}<button
              aria-pressed={settings.onlyOffers}
              onclick={() => {
                settings.onlyOffers = !settings.onlyOffers;
                mode = "now";
                max = 40;
              }}
            >
              {translate("Kun tilbud")}
            </button>{/if}
        </div>
        {#if showBest}
          <details class="offer-help">
            <summary>
              {translate("Laveste pris i 30 eller 90 dage · Sådan vælger vi")}
            </summary>
            <p>
              {translate(
                "Samme stregkode og pakkestørrelse i mindst to valgte butikker. Vi sammenligner én pakke før pant og fragt. Prisen skal slå den næstbilligste butik og matche eller slå den laveste registrerede pris. Vi vægter forskellen til den historiske median og til næste butik. 90-dages lavpriser får ekstra vægt. Vi har ikke priser for alle dage.",
              )}
            </p>
            <p>
              {translate(
                "Fra venstre mod højre frem til i går viser høje grønne streger dage på eller under den viste pris. Korte grå streger viser højere priser. Huller betyder manglende data. Vi tæller priser, hvor du sparer højst 10 % ved at købe i dag, eller den tidligere lavpris, hvis dagens besparelse er større.",
              )}
            </p>
          </details>
        {:else if home && !showUpcoming && storeCount < 2}
          <p class="group-hint">
            {translate("Vælg mindst to butikker for at se de bedste tilbud.")}
          </p>
        {/if}
      {/if}
      {#if q.trim()}
        <div class="chips sorts">
          {#each [["best", "Relevans"], ["price", "Laveste pris"], ["unit", querySpec(q).kind === "egg" ? "Pr. æg" : "Kg / liter"]] as [v, l]}<button
              class={{ chosen: sort === v }}
              onclick={() => (sort = v)}
            >
              {translate(l)}
            </button>{/each}
          {#if beef}<select aria-label={translate("Fedt")} bind:value={fat}>
              <option value={0}>
                {translate("Alle fedtprocenter")}
              </option><option value={12}>
                {translate("Maks. 12 %")}
              </option><option value={7}>{translate("Maks. 7 %")}</option>
            </select>{/if}
        </div>
        {#if beerSwitch}
          <div
            class="chips beer-filter"
            role="group"
            aria-label={translate("Vælg øl")}
          >
            {#each [["Øl", "Øl"], ["Alkoholfri", "Alkoholfri øl"], ["Kun 0,0 %", "Øl 0,0 %"]] as [label, term], position}
              <button
                class={{ chosen: beerMode === position }}
                aria-pressed={beerMode === position}
                onclick={() => chooseBeer(term)}
              >
                {translate(label)}
              </button>
            {/each}
          </div>
        {/if}
        {#if facets.flavours.length > 1 || facets.sizes.length > 1}
          <div class="facets">
            {#if facets.flavours.length > 1}
              <select
                aria-label="Variant"
                bind:value={flavour}
                onchange={() => {
                  max = 40;
                  size = "";
                }}
              >
                <option value="">
                  {beerSwitch || spec.kind === "spirits" || norm(q) === "kaffe"
                    ? translate("Alle typer")
                    : translate("Alle varianter")}
                </option>
                {#each facets.flavours as option}
                  <option value={option}>{option}</option>
                {/each}
              </select>
            {/if}
            {#if facets.sizes.length > 1}
              <select
                aria-label={translate("Størrelse")}
                bind:value={size}
                onchange={() => (max = 40)}
              >
                <option value="">{translate("Alle størrelser")}</option>
                {#each facets.sizes as [k, row]}
                  <option value={k}>{amount(row)}</option>
                {/each}
              </select>
            {/if}
          </div>
        {/if}
        {#if q.trim().length > 1 && page === "search"}
          {#key ruleKey(searchRule)}
            <SearchWatch
              rule={searchRule}
              onchange={(value) => updateWatch(searchRule, value)}
            />
          {/key}
        {/if}
        {#if memberCount}
          <button
            class="member-toggle"
            aria-pressed={settings.member}
            onclick={() => {
              settings.member = !settings.member;
              max = 40;
            }}
          >
            <span>{settings.member ? "−" : "+"}</span>
            {settings.member ? translate("Skjul") : translate("Vis")}
            {memberCount}
            {memberCount === 1
              ? translate("medlemspris")
              : translate("medlemspriser")}
          </button>
        {/if}
        {#if spec.kind === "beer-free"}
          <p class="caption">
            {spec.zeroOnly
              ? translate("Kun varer med 0,0 % på butikkens prislinje.")
              : translate(
                  "Alkoholfri omfatter også øl mærket fx 0,5 %. Tjek etiketten.",
                )}
          </p>
        {/if}
        {#if /asparg/.test(q.toLowerCase())}<p>
            {translate(
              "Se efter drænet vægt. Vægt og emballage kan variere mellem butikker.",
            )}
          </p>{/if}
      {:else if showUpcoming}<p class="caption">
          {translate("Annoncerede tilbud efter")}
          {date(day)}{translate(". Priserne gælder fra den viste dato.")}
        </p>
      {:else if page === "search"}<p class="caption">
          {translate(
            showBest
              ? "Besparelse i forhold til næstbilligste butik ·"
              : "Udvalgte varer på tværs af butikker ·",
          )}
          {date(data.day)}
        </p>{/if}
      {#if scanned && page === "search" && !showUpcoming}
        {#key scanned}
          <BarcodeLookup
            code={scanned}
            found={!!byCode.get(codeKey(scanned))?.length}
            locations={Object.entries(data.areas || {}).filter(
              ([key]) =>
                key !== settings.area &&
                byCode.get(codeKey(scanned))?.some((r) => r.area === key),
            )}
            here={byCode
              .get(codeKey(scanned))
              ?.some((r) => !r.area || r.area === settings.area)}
            onarea={(key) => {
              chooseArea(key);
              resetFilters();
            }}
            visible={results.some((i) => hasCode(i.codes, scanned))}
            {portable}
            onfound={found}
            onreset={resetFilters}
          />
          {#if advertised.length}
            <section
              class="ad-matches"
              aria-label={translate("Tilbud på varianten")}
            >
              <strong>{translate("Tilbud på varianten")}</strong>
              <small>
                {translate(
                  "Samme variant og størrelse. Stregkoden står ikke i avisen.",
                )}
              </small>
              {#each advertised as ad (ad.id)}
                <a
                  class="row"
                  href={portable ? "#item" : itemPath(ad)}
                  onclick={(e) => openProduct(e, ad)}
                >
                  <span>
                    <b>
                      {data.stores[ad.store]}{ad.member
                        ? translate(" · Medlem")
                        : ""}
                    </b>
                    <small>
                      {ad.listedVariant || ad.picturedVariant} · {amount(ad)}
                    </small>
                    {#if ad.memberOffer}
                      <small class="bundle">
                        {ad.memberOffer.program} · {money(ad.memberOffer.price)} kr.
                      </small>
                    {/if}
                  </span>
                  <strong>{money(ad.price)} kr.</strong><ChevronRight
                    size={16}
                  />
                </a>
              {/each}
            </section>
          {/if}
          {#if !byCode.get(codeKey(scanned))?.length}
            {@render shelf(null, scanned, [])}
            <CommunityPrices
              index={community}
              codes={[scanned]}
              datestamp={date}
            />
          {/if}
        {/key}
      {/if}
      {#if watchError}<p class="notice" role="alert">
          {translate("Søgningen kan kun gemmes i denne fane.")}
        </p>{/if}
      {#if page === "saved"}
        {#if searchAlerts.length}
          <WatchedSearches
            matches={searchAlerts}
            retailers={data.stores}
            onchange={updateWatch}
            onsearch={reopenWatch}
            onopen={(row) => show("details", row)}
            {shortDate}
          />
        {/if}
        {#if checks.length}
          <details class="check-log">
            <summary>{translate("Mine hyldepriser ·")} {checks.length}</summary>
            <p>
              {translate(
                "Priser, du selv har noteret, før pant. Tryk på varen for at søge på stregkoden.",
              )}
            </p>
            <CheckLog
              rows={checks}
              retailers={data.stores}
              {date}
              onremove={removeCheck}
              onsearch={search}
            />
          </details>
        {/if}
        <Saved
          rows={watchRows}
          stores={data.stores}
          {picture}
          {step}
          href={(row) => (portable ? "#item" : itemPath(row))}
          {openProduct}
          {toggle}
          {setTarget}
          {shortDate}
          {search}
        />
      {:else}
        {#if pack?.alternative}
          <p class="caption">
            {translate(
              "Ingen samlet pakke i den størrelse. Se, hvordan du kan kombinere andre pakker og løse varer.",
            )}
          </p>
        {:else if !visible.length && (!scanned || showUpcoming)}<p>
            {memberCount && !settings.member
              ? translate("Kun medlemspriser matcher din søgning.")
              : q.trim()
                ? translate(
                    "Ingen match i de valgte butikker. Prøv et kortere navn eller vælg flere butikker.",
                  )
                : showUpcoming
                  ? translate("Ingen kommende tilbud i de valgte butikker.")
                  : showBest
                    ? translate(
                        "Ingen tilbud med nok prishistorik og en lavere pris end de andre butikker. Prøv Alle tilbud.",
                      )
                    : translate(
                        "Ingen markerede tilbud. Søg efter en vare for at se priser.",
                      )}
          </p>{/if}
        {#if !portable && !visible.length && !scanned && !showUpcoming && !settings.onlyOffers && q.trim().length >= 3 && q.trim().length <= 100}
          {#key JSON.stringify([q, stores, available])}
            <PreviousPrices
              query={q.trim()}
              shops={available.filter((k) => sellerSet.has(k))}
              labels={data.stores}
              {date}
              {money}
              onfound={found}
              {search}
            />
          {/key}
        {/if}
        {#if pack}
          {#key [pack.family, pack.container, pack.volumes, pack.count, pack.explicitCount].join(":")}
            <PackComparison
              request={pack}
              {index}
              settings={criteria}
              linkOrigin={portable ? "" : linkOrigin}
              fees={extraFees}
              items={(table.families.get(pack.family) || []).filter(
                (row) =>
                  eligible(row, criteria) &&
                  (!pack.container || row.container === pack.container),
              )}
              {stores}
              retailers={data.stores}
              {cart}
              {done}
              onselect={(o) => show("details", o)}
              onapply={(value) => {
                applyCart(value);
                go("basket");
              }}
            />
          {/key}
        {/if}
        {#if groupActive}
          <p class="group-hint">
            {translate(
              "Billigste pris pr. pakke. Åbn varen for at se butikker og prishistorik.",
            )}
          </p>
        {/if}
        <div class={q.trim() ? "results" : "grid"}>
          {#each visible.slice(0, max) as i (i.id)}
            {const key = $derived(
              groupActive && groupedHits.counts.has(i.id) ? i.productKey : "",
            )}
            {const lead = $derived(grouped && groupedHits?.savings.get(i.id))}
            {const deal = $derived(showBest ? ranked.get(i) : null)}
            <article>
              <a
                class="product"
                href={portable
                  ? "#item"
                  : key
                    ? overviewPath(key)
                    : itemPath(i)}
                data-sveltekit-preload-data="off"
                onclick={(e) => openProduct(e, i, key)}
              >
                {@render picture(i)}
                {#if deal}
                  <span class="deal-badge">
                    {translate(
                      deal.days === 90 ? "Lavest · 90 d." : "Lavest · 30 d.",
                    )}
                  </span>
                {:else if !q.trim() && !showUpcoming && dealBadge(i, day)}
                  <span class="deal-badge">{translate(dealBadge(i, day))}</span>
                {/if}
                <div class="copy">
                  <small class="seller">
                    <span class={"dot " + i.store}></span>{data.stores[
                      i.store
                    ]}{i.member
                      ? translate(" · Medlem")
                      : i.flyer
                        ? translate(" · Avis")
                        : i.online
                          ? " · Online"
                          : ""}{hasCode(i.possibleCodes, q.trim())
                      ? translate(" · Muligt match")
                      : ""}
                  </small>
                  {#if i.stale}<small class="starts">
                      {translate("Ældre pris ·")}
                      {date(i.sourceDay)}
                    </small>
                  {:else if i.upcoming}<small class="starts">
                      {translate("Fra")}
                      {shortDate(i.starts)}
                    </small>{/if}
                  <strong>{key ? productName(i) : lineTitle(i)}</strong>
                  {#if lead}<small class="bundle">
                      −{money(lead.saving)} kr. {lead.days === 1
                        ? translate("i morgen")
                        : translate("om ") + lead.days + translate(" dage")}
                    </small>{/if}
                  <small>
                    {#if key}
                      {i.productName
                        ? amount(i)
                        : i.weightBasis ||
                            i.kind === "pepsi-max" ||
                            i.preparedMl ||
                            i.kind === "beer" ||
                            i.kind === "spirits" ||
                            i.abv != null ||
                            i.kind === "beer-free"
                          ? lineDetail(i, translate)
                          : amount(i)} ·
                      <span class="seller-count">
                        {groupedHits.counts.get(i.id)}
                        {groupedHits.counts.get(i.id) === 1
                          ? translate("butik")
                          : translate("butikker")}
                      </span>
                    {:else}
                      {i.variantConflict === "caffeine"
                        ? translate("Tjek koffein på etiketten")
                        : i.variantConflict
                          ? translate("Tjek varianten på etiketten")
                          : i.sizeConflict
                            ? translate("Tjek pakkestørrelse")
                            : lineDetail(i, translate)}
                    {/if}
                  </small>
                  {#if deal}
                    <small class="deal-history">
                      {#if deal.changeFromLow === 0}
                        {translate(
                          deal.comparisonDays === 90
                            ? "Samme som 90-dages lavpris"
                            : "Samme som 30-dages lavpris",
                        )}
                      {:else}
                        <b>{money(Math.abs(deal.changeFromLow))} kr.</b>
                        {translate(deal.changeFromLow > 0 ? "over" : "under")}
                        {translate(
                          deal.comparisonDays === 90
                            ? "90-dages lavpris"
                            : "30-dages lavpris",
                        )}
                        {#if deal.priorLow !== deal.threshold}
                          <span>({money(deal.priorLow)} kr.)</span>
                        {/if}
                      {/if}
                    </small>
                    <svg
                      class="deal-timeline"
                      viewBox="0 0 {deal.comparisonDays} 14"
                      preserveAspectRatio="none"
                      aria-hidden="true"
                    >
                      {#each deal.timeline as low, index}
                        {#if low !== null}
                          <rect
                            x={index}
                            y={low ? 0 : 9}
                            width="0.88"
                            height={low ? 14 : 5}
                            fill={low ? "var(--green)" : "var(--grey)"}
                          />
                        {/if}
                      {/each}
                    </svg>
                    <small class="deal-frequency">
                      ≤ {money(deal.threshold)} kr. · {deal.lowDates}
                      {translate("ud af")}
                      {deal.observedDates}
                      {translate("registrerede dage")}
                    </small>
                    <small class="deal-gap">
                      {translate("Spar")}
                      {money(deal.other - i.price)} kr. · {deal.count}
                      {translate("butikker")}
                    </small>
                  {/if}
                  {#if i.bundle}<small class="bundle">
                      {i.bundle.count}
                      {translate("stk. for")}
                      {money(i.bundle.price)} kr.
                    </small>{/if}
                  {#if i.memberOffer}<small class="bundle member-note">
                      {i.memberOffer.program} · {money(i.memberOffer.price)} kr.
                    </small>{/if}
                </div>
                <div class="price">
                  <strong>
                    {i.fromPrice ? translate("Fra ") : ""}{money(i.price)}
                    <em>kr.</em>
                  </strong><small>
                    {unit(i) || amount(i)}
                  </small>
                </div>
              </a>
              <button
                class={["heart", { liked: saved.includes(i.id) }]}
                onclick={() => toggle(i)}
                aria-label={translate("Gem vare")}
              >
                <Heart
                  size={19}
                  fill={saved.includes(i.id) ? "currentColor" : "none"}
                />
              </button>
              {@render step(i)}
            </article>
          {/each}
        </div>
        {#if visible.length > max}<button
            class="solid more"
            onclick={() => (max += 40)}
          >
            {translate("Vis flere")}
          </button>{/if}
      {/if}
    {/if}
    <footer>
      <button onclick={() => show("stores")}>
        <Info size={16} />
        {translate("Kædepriser · Se kilder og datoer")}
      </button>{#if !portable}<a href="/docs">API ↗</a>{/if}
    </footer>
  {/if}
</main>
{#snippet picture(i)}
  <div class="pic">
    {#if i.image && !portable && photos}<img
        {@attach thumbnail(i.id)}
        src={undefined}
        alt=""
        referrerpolicy="no-referrer"
        onload={(e) => {
          e.currentTarget.dataset.loaded = "yes";
          e.currentTarget.style.display = "";
        }}
        loading="lazy"
        onerror={(e) => (e.currentTarget.style.display = "none")}
      />{/if}
    <ShoppingBag size={26} />
  </div>
{/snippet}
{#snippet step(i)}
  {#if !i.upcoming && !i.fromPrice && !i.variableWeight && !i.stale && !i.variantConflict && !i.strengthConflict && (!i.area || i.area === settings.area)}<div
      class={["step", { added: cart[i.id] }]}
    >
      {#if cart[i.id]}<button
          aria-label={translate("Fjern én")}
          onclick={() => change(i, -1)}
        >
          <Minus size={16} />
        </button>{cart[i.id]}{/if}
      <button
        aria-label={translate("Tilføj til kurv")}
        onclick={() => change(i, 1)}
      >
        <Plus size={19} />
      </button>
    </div>{/if}
{/snippet}
<dialog
  class={{ "compare-prices": hasComparisons }}
  aria-label={overview
    ? productName(selected)
    : selected
      ? lineTitle(selected) + " · " + data.stores[selected.store]
      : translate(viewLabels[modal])}
  bind:this={dialog}
  onclose={stop}
  oncancel={(e) => {
    e.preventDefault();
    close();
  }}
>
  <div class="row">
    {#if selected && productDepth > 1}
      <button
        class="pill product-back"
        aria-label={translate("Tilbage til forrige vare")}
        onclick={() => history.back()}
      >
        <ChevronLeft size={18} />
        {translate("Tilbage")}
      </button>
    {:else}
      <h2 style="margin-right:auto">
        {overview ? translate("Priser") : translate(viewLabels[modal])}
      </h2>
    {/if}
    {#if selected && !portable}
      {#if !overview}<button
          class="pill save-detail"
          aria-pressed={saved.includes(selected.id)}
          aria-label={saved.includes(selected.id)
            ? translate("Fjern fra gemte")
            : translate("Gem vare")}
          onclick={() => toggle(selected)}
        >
          <Heart
            size={17}
            fill={saved.includes(selected.id) ? "currentColor" : "none"}
          />
        </button>
      {/if}
      {#if phoneLink}
        <button
          class="pill qr-toggle"
          aria-label={translate("Vis QR-kode")}
          aria-expanded={showQR}
          onclick={() => {
            showQR = !showQR;
            dialog.scrollTop = 0;
          }}
        >
          <QrCode size={17} />
        </button>
      {/if}
      {#key detailPath}
        <Share
          title={overview
            ? productName(selected)
            : lineTitle(selected) + " · " + data.stores[selected.store]}
          url={linkOrigin + detailPath}
        />
      {/key}
    {/if}
    <button class="pill" aria-label={translate("Luk")} onclick={close}>
      <X size={20} />
    </button>
  </div>
  {#if showQR && phoneLink && (selected || modal === "stores")}
    {#key linkOrigin + detailPath}
      <PhoneLink url={linkOrigin + detailPath} />
    {/key}
  {/if}
  {#if modal === "stores" || selected}{@render updateNotice()}{/if}
  {#if modal === "shareBasket"}
    {#if sharePath}
      <p>
        {translate(
          "Linket indeholder kun varenumre og antal for de varer, du mangler at købe. Åbn det på samme Wi-Fi, mens computeren er tændt.",
        )}
      </p>
      {#key linkOrigin + sharePath}
        <Share
          basket
          title={translate("Min indkøbskurv · PriceScout")}
          url={linkOrigin + sharePath}
        />
        {#if phoneLink}
          <PhoneLink url={linkOrigin + sharePath} />
        {:else}
          <p>{translate("Dette link virker kun på denne computer.")}</p>
        {/if}
      {/key}
    {:else}
      <p>
        {translate(
          "Kurven er for stor til et kort link. Prøv med færre varer.",
        )}
      </p>
    {/if}
  {:else if modal === "sharedBasket" && data}
    <SharedBasket
      {incoming}
      {index}
      {cart}
      {done}
      {settings}
      fees={extraFees}
      stores={data.stores}
      areas={data.areas || {}}
      onarea={chooseArea}
      onapply={(value) => {
        applyCart(value);
        close();
      }}
    />
  {/if}
  {#if modal === "sources" && data && !portable}
    <SourceHealth query={q} stores={data.stores} />
  {:else if modal === "stores" && data}
    {#if !portable}<button class="pill" onclick={() => show("sources")}>
        {translate("Kildestatus og tilbudsarkiv")} →
      </button>{/if}
    <label class="row area-choice">
      <strong>{translate("Tema")}</strong>
      <select
        aria-label={translate("Tema")}
        value={theme.preference}
        onchange={(e) => chooseTheme(e.currentTarget.value)}
      >
        <option value="auto">{translate("Følg systemet")}</option>
        <option value="light">{translate("Lyst")}</option>
        <option value="dark">{translate("Mørkt")}</option>
      </select>
    </label>
    {#if Object.keys(data.areas || {}).length}
      <label class="row area-choice">
        <strong>{translate("Område")}</strong>
        <select
          aria-label={translate("Område")}
          value={settings.area}
          onchange={(e) => chooseArea(e.currentTarget.value)}
        >
          <option value="">{translate("Danmark")}</option>
          {#each Object.entries(data.areas).sort( (a, b) => a[1].name.localeCompare(b[1].name, "da") ) as [key, details]}
            <option value={key}>{details.name}</option>
          {/each}
        </select>
      </label>
      <small class="area-help">
        {area
          ? translate("Tjek afhentning, leveringsområde og gebyrer.")
          : translate("Vælg en by for lokale priser og afhentning.")}
      </small>
    {/if}
    <div
      class="chips channel"
      role="group"
      aria-label={translate("Vis priser fra")}
    >
      {#each [["all", "Alle"], ["store", "Fysisk butik"], ["online", "Online"]] as [key, text]}
        <button
          class={{ chosen: settings.channel === key }}
          aria-pressed={settings.channel === key}
          onclick={() => chooseChannel(key)}
        >
          {translate(text)}
        </button>
      {/each}
    </div>
    <label class="line membership">
      <input type="checkbox" bind:checked={settings.member} />{translate(
        "Vis også medlemspriser",
      )}
    </label>
    {#if data.directory?.branches.length && day >= data.directory.day && Date.parse(day) - Date.parse(data.directory.day) <= 35 * 86400000}
      <Branches
        directory={data.directory}
        names={data.stores}
        {physical}
        {date}
        choose={(ids) => {
          stores = [...ids];
          settings.channel = "store";
        }}
      />
    {/if}
    <Stores
      bind:stores
      {available}
      hits={shopHits}
      term={q.trim()}
      upcoming={showUpcoming}
      names={data.stores}
      dates={data.dates}
      totals={coverage}
      {area}
      {date}
      count={storeCount}
      onall={() => (stores = Object.keys(data.stores))}
    />
    {#if !portable}
      {#if phoneLink}
        <button
          class="pill offline show-mobile"
          aria-expanded={showQR}
          onclick={() => {
            showQR = !showQR;
            dialog.scrollTop = 0;
          }}
        >
          <QrCode size={17} />{showQR
            ? translate("Skjul QR-kode")
            : translate("Åbn PriceScout på telefonen")}
        </button>
      {/if}
      <button class="pill offline" disabled={downloading} onclick={offlineCopy}>
        {downloading
          ? translate("Henter …")
          : translate("Hent offlinekopi med min liste")}
      </button>
      <p>
        {translate(
          "Indeholder priser, din kurv, hyldepriser, gemte varer og filtre. Åbn filen i en browser før du går. Ændringer bliver i kopien.",
        )}
      </p>
      <a href="/offline.html" download="PriceScout.html">
        {translate("Hent kun kataloget")}
      </a>
      {#if failedDownload}<p role="status">
          {translate(
            "Kunne ikke hente din liste. Prøv igen eller hent kun kataloget.",
          )}
        </p>{/if}
    {/if}
    <details class="store-sources">
      <summary>{translate("Privatliv og produktbilleder")}</summary>
      <p>
        {translate(
          "Ingen sporingscookies, annoncer eller besøgsstatistik. Kurv, gemte varer, filtre, gebyrer og egne hyldepriser gemmes i denne browser. Du kan slette dem ved at rydde webstedsdata.",
        )}
      </p>
      <p>
        {translate(
          "Stregkodebilleder aflæses på enheden. Når du beder om et eksternt opslag, kan stregkoden sendes til Madpris.",
        )}
      </p>
      {#if !portable}
        <label class="line membership">
          <input
            type="checkbox"
            checked={photos}
            onchange={(e) => {
              photos = e.currentTarget.checked;
              remember("photos", photos);
            }}
          />{translate("Vis produktbilleder")}
        </label>
        <p>
          {translate(
            "PriceScout henter billeder fra udvalgte leverandører via den lokale server. Den sender hverken din søgning eller browserens cookies videre.",
          )}
        </p>
      {/if}
    </details>
    <details class="store-sources">
      <summary>{translate("Om priser og kilder")}</summary>
      <p>
        {translate(
          "Danmark · DKK · Datoen viser den seneste registrering i kilden. Butikken kan være udsolgt. Tjek tilbud, pant og begrænsninger.",
        )}
      </p>
      <p>
        {translate(
          "Priser fra butikkernes egne kataloger og tilbudsaviser, Coop Medlem, Netto+, Hverdag, Tilbudsugen, MineTilbud, Madpris og Daglige Priser. Lokale netpriser fra blandt andre Wolt, SPARtid og Min Købmand Klik & Hent. Vareudvalg og dækning varierer. Åbn en vare for at se kilden.",
        )}
      </p>
    </details>
    <div class="store-actions">
      <button class="solid" onclick={close}>{translate("Vis varer")}</button>
    </div>
  {:else if modal === "scan"}
    {#if liveCamera}<video bind:this={video} autoplay muted playsinline></video>
      <button class="solid" onclick={camera}>
        <ScanBarcode />{translate("Start kamera")}
      </button>{:else}<p>
        {translate(
          "Tag et skarpt billede af hele stregkoden, eller indtast nummeret. Livekamera kræver HTTPS.",
        )}
      </p>{/if}
    <label class="pill">
      <Camera />{translate("Tag eller vælg billede")}<input
        hidden
        type="file"
        accept="image/*"
        onchange={photo}
      />
    </label>
    {#if scanError}<p>{translate(scanError)}</p>{/if}
    <form
      class="search"
      onsubmit={(e) => {
        e.preventDefault();
        if (!numericCode(manual.trim())) {
          scanError = "Indtast 8, 12, 13 eller 14 cifre.";
          return;
        }
        search(manual.trim());
      }}
    >
      <input
        aria-label={translate("Stregkode")}
        inputmode="numeric"
        pattern={"[0-9]{8,14}"}
        required
        placeholder={translate("Indtast stregkode")}
        bind:value={manual}
      /><button><Search /></button>
    </form>
    <p>
      {translate(
        "Søger i registrerede stregkoder. Ikke alle butikker oplyser stregkoder. Billeder læses kun på din enhed. Du kan vælge et eksternt opslag, hvis varen mangler.",
      )}
    </p>
  {:else if selected && overview && products.get(overview)}
    <ProductOverview
      rows={products.get(overview)}
      settings={criteria}
      stores={sellerSet}
      retailers={data.stores}
      {day}
      {date}
      href={(o) => (portable ? "#item" : itemPath(o))}
      onselect={openProduct}
      {picture}
      {step}
      bind:view={productView}
    />
  {:else if selected}
    <div class="product-view">
      <div class="product-summary">
        <div class="detail">
          {@render picture(i)}
          <div>
            <small>
              {data.stores[i.store]} · {date(
                i.sourceDay || data.dates[i.store],
              )}
            </small>
            <h2>
              {i.drinkName ||
              (i.kind === "pepsi-max" && !i.groupOffer) ||
              (i.source === "madpris" && (i.packSource || i.ratePack)) ||
              i.family === "monster ultra white" ||
              i.family === "monster ultra vice guava"
                ? lineTitle(i)
                : i.name}
            </h2>
            <p>
              {amount(i)}
              {i.container === "bottle"
                ? translate(" · Flaske")
                : i.container === "can"
                  ? translate(" · Dåse")
                  : ""}
              {i.limited ? translate("· Ikke i alle butikker") : ""}
            </p>
          </div>
        </div>
        {#if i.area}<p class="notice">
            {translate("Lokal pris ·")}
            {i.branch}{translate(
              ". Tjek afhentning, levering og dagens pris hos butikken.",
            )}
            {#if i.area !== settings.area && data.areas[i.area]}
              <button class="pill" onclick={() => chooseArea(i.area)}>
                {translate("Vælg")}
                {data.areas[i.area].name}
              </button>
            {/if}
          </p>{/if}
        {#if i.variantConflict === "caffeine"}
          <p class="notice">
            {translate(
              "Butikken kalder varen koffeinfri, men andre butikker oplyser koffein for samme stregkode. Tjek etiketten. Vi udelader denne pris fra kurven.",
            )}
          </p>
        {:else if i.variantConflict}
          <p class="notice">
            {translate(
              "Butikkens varenavn og producentens stregkode peger på forskellige varianter. Tjek etiketten. Vi udelader denne pris fra kurven.",
            )}
          </p>
        {:else if i.strengthConflict}
          <p class="notice">
            {translate(
              "Forskellige oplysninger om alkoholindholdet. Tjek etiketten.",
            )}
          </p>
        {:else if i.kind === "beer-free" && i.abv !== 0}
          <p class="notice">
            {#if i.freeSource === "gtin"}
              {translate(
                "En anden butik viser samme stregkode som alkoholfri.",
              )}
            {:else}
              {translate("Vist som alkoholfri hos butikken.")}
            {/if}
            {#if i.abv != null}
              {translate("Oplyst alkoholindhold er")}
              {String(i.abv).replace(".", ",")} %.
            {:else}
              {translate("Den præcise alkoholprocent er ukendt.")}
            {/if}
            {translate("Tjek etiketten.")}
          </p>
        {/if}
        {#if i.preparedMl}<p class="notice">
            {translate("Giver")}
            {amount({ qty: i.preparedMl, unit: "ml" })}
            {translate("efter opblanding.")}
            {#if i.qty && !i.sizeConflict}
              {translate("Literprisen gælder koncentratet i flasken.")}
            {:else}
              {translate(
                "Flaskens indhold er ukendt, så vi viser kun prisen pr. pakke.",
              )}
            {/if}
          </p>{/if}
        {#if i.weightBasis}<p class="notice">
            {#if i.weightBasis === "drained"}
              {i.totalWeightG}
              {translate("g i alt ·")}
              {i.qty}
              {translate(
                "g drænet. Kilopris og indkøbsliste bruger den drænede vægt.",
              )}
            {:else if i.weightBasis === "retailer"}
              {i.totalWeightG}
              {translate("g i alt. Butikkens kilopris er beregnet på")}
              {i.qty}
              {translate("g. Listen bruger denne vægt.")}
            {:else}
              {translate("Butikken oplyser")}
              {i.totalWeightG}
              {translate(
                "g. Drænet vægt er ukendt, så vi viser kun prisen pr. pakke.",
              )}
            {/if}
          </p>{/if}
        {#if i.stale}<p class="notice">
            {translate("Ældre pris fra")}
            {date(i.sourceDay)}{translate(
              ". Tjek den i butikken. Prisen er udeladt af kurvens beregninger.",
            )}
          </p>{/if}
        {#if i.reportedMeasure && i.sizeConflict}<p class="notice">
            {translate("Wolt oplyser")}
            {amount(i.reportedMeasure)}{translate(
              ". Mængden er usikker, så vi udelader enhedsprisen. Tjek etiketten i butikken.",
            )}
          </p>
        {:else if i.reportedMeasure && i.sizeSource === "volume-gtin"}<p>
            {translate("Wolt oplyser")}
            {amount(i.reportedMeasure)}{translate(". Vi bruger")}
            {amount({ qty: i.qty, unit: i.unit })}
            {translate("i alt fra samme stregkode hos en anden butik.")}
          </p>
        {:else if i.ratePack && i.sizeConflict}<p class="notice">
            {translate(
              "Butikkens enhedspris og mængde passer ikke sammen. Tjek pakkestørrelsen i butikken.",
            )}
          </p>
        {:else if i.sizeConflict}<p class="notice">
            {translate(
              "Uenighed om pakkestørrelse. Tjek etiketten før du sammenligner.",
            )}
          </p>{/if}
        {#if i.packSource && !i.sizeConflict}<p>
            {i.packCount}
            {translate("stk. i pakken ·")}
            {amount({ qty: i.qty, unit: i.unit })}
            {translate("i alt.")}
            {#if i.packSource === "sku-rate"}
              {translate(
                "Antallet er beregnet ud fra den samlede mængde og kontrolleret med butikkens enhedspris.",
              )}
            {:else if i.packSource === "gtin-rate"}
              {translate(
                "Mængden er kontrolleret med stregkoden og butikkens enhedspris.",
              )}
            {:else if i.packSource === "photo-rate"}
              {translate(
                "Antallet er tjekket på butikkens billede og med enhedsprisen.",
              )}
            {/if}
          </p>
        {:else if i.reportedUnitMl && !i.sizeConflict}<p>
            {translate("Butikken angiver")}
            {i.reportedUnitMl}
            {translate(
              "ml pr. stk. Pakken er knyttet til samme stregkode hos andre butikker. Tjek antallet.",
            )}
          </p>{/if}
        {#if i.scheduled}<p class="notice">
            {translate("Planlagt pris fra")}
            {date(i.starts)}{translate(". Tjek den i butikken.")}
          </p>{/if}
        {#if i.upcoming}<p class="notice">
            {translate("Kommende tilbud · Gælder først")}
            {date(i.starts)}
          </p>{/if}
        {#if i.listedVariant}
          <p>
            {i.picturedVariant
              ? translate("Varianten er vist i avisen.")
              : translate("Varianten står i appens liste.")}
            {translate("Tjek lageret i din butik.")}
          </p>
        {:else if i.picturedVariant}
          <p class="notice">
            {translate("Avisen viser")}
            {i.picturedVariant}{translate(
              ". Tilbuddet gælder flere varianter. Kontrollér pakken i butikken.",
            )}
          </p>
        {/if}
        {#if i.source === "coop-member" || i.source === "netto-plus"}<p>
            {sourceName(i, data.stores)}
            {translate("· Fra")}
            {date(i.starts)}{translate(
              ". Tjek variant og pakning hos butikken.",
            )}
          </p>
        {:else if i.flyer}<p>
            {translate("Tilbudsavis via")}
            {sourceName(i, data.stores)}
            {translate("· Fra")}
            {date(i.starts)}{translate(". Tjek variant og pakning i avisen.")}
          </p>{:else if coop.includes(i.store)}<p>
            {translate(
              "Udvalgt tilbud. Kontrollér varianter, betingelser og dato i avisen.",
            )}
          </p>{/if}
        {#if i.storeNotice}<p class="notice">{i.storeNotice}</p>{/if}
        {#if i.machineRead}<small>
            {translate(
              "Automatisk aflæst fra avisen. Kontrollér pris og vilkår på side",
            )}
            {i.flyerPage}.
          </small>{/if}
        {#if i.variableWeight}<small>
            {translate(
              "Vej selv eller variabel vægt. Slutprisen afhænger af pakken.",
            )}
          </small>{/if}
        {#if i.online || onlineStores.includes(i.store)}<p>
            {translate("Onlinepris før levering og gebyrer.")}
          </p>{/if}
        {#if i.preorder}<p class="notice">
            {translate(
              "Bestil på forhånd. Aftal tidspunkt for afhentning eller levering med butikken.",
            )}
          </p>{/if}
        <div class="row">
          <div>
            <h2>{i.fromPrice ? translate("Fra ") : ""}{money(i.price)} kr.</h2>
            {unit(i)}
            {i.deposit ? " + " + money(i.deposit) + translate(" kr. pant") : ""}
          </div>
          {#if !i.member || settings.member}{@render step(i)}{/if}
        </div>
        {#if i.minimumUnits}
          <p>
            {translate("Mindstekøb på")}
            {i.minimumUnits}
            {translate("stk. Butikken viser")}
            {money(i.listedUnitPrice)}
            {translate("kr. pr. stk. inkl. pant. Hele købet koster")}
            {money(i.price + i.deposit)}
            {translate("kr. inkl. pant.")}
          </p>
        {:else if i.depositIncluded}
          <p>
            {translate("Butikken viser")}
            {money(i.price + i.deposit)}
            {translate("kr. inkl. pant. Her vises panten separat.")}
          </p>
        {:else if i.depositSource === "no-dk-pant"}
          <p>
            {translate("Butikken oplyser, at varen sælges uden dansk pant.")}
          </p>
        {:else if i.expectedDeposit}
          <p class="notice">
            {translate("Tjek pant ved betaling. Butikken viser")}
            {money(i.deposit)}
            {translate("kr. Ud fra emballagen forventer vi")}
            {money(i.expectedDeposit)}
            {translate("kr. Kurven bruger butikkens beløb.")}
          </p>
        {:else if i.depositSource === "pant-rate"}
          <small>
            {translate(
              "Pant beregnet ud fra emballage og antal. Tjek beløbet ved betaling.",
            )}
          </small>
        {/if}
        {#if i.memberOffer && index[i.memberOffer.id]}
          <button
            class="alt-evidence"
            onclick={() => show("details", index[i.memberOffer.id])}
          >
            {i.memberOffer.program} · {money(i.memberOffer.price)}
            {translate("kr. med appen")}
            <ChevronRight size={16} />
          </button>
        {:else if i.publicOffer && index[i.publicOffer.id]}
          <button
            class="alt-evidence"
            onclick={() => show("details", index[i.publicOffer.id])}
          >
            {translate("Uden app ·")}
            {money(i.publicOffer.price)} kr.
            <ChevronRight size={16} />
          </button>
        {/if}
        {#if i.flyerChoices?.length}
          <label class="ad-choice">
            <span>{translate("Varianter i tilbuddet")}</span>
            <select
              value={i.id}
              onchange={(e) => show("details", index[e.currentTarget.value])}
            >
              {#if !i.listedVariant}<option value={i.id} disabled>
                  {translate("Vælg variant")}
                </option>{/if}
              {#each i.flyerChoices as id}
                {#if index[id]?.listedVariant}<option value={id}>
                    {index[id].listedVariant}
                  </option>{/if}
              {/each}
            </select>
          </label>
        {/if}
        {#if i.crate && i.deposit == null}
          <small>
            {translate(
              "Pant for både kasse og flasker kan komme oveni. Beløbet er ukendt.",
            )}
          </small>
        {/if}
        {#if saved.includes(i.id) && !i.variants && !i.groupOffer && !i.fromPrice && !i.variableWeight && !i.sizeConflict && !i.variantConflict && !i.strengthConflict}
          {#key i.id}
            <TargetPrice
              target={targets[i.id]}
              onchange={(v) => setTarget(i.id, v)}
            />
          {/key}
        {/if}
        {#if !i.flyer && !i.upcoming}
          <button class="jump-history" onclick={scrollHistory}>
            <span>
              {translate(indication?.label) || translate("Se prishistorik")}
            </span>
            {#if indication || i.drops?.window_365_ends === day}<small>
                {#if indication}{translate("1 år · Median")}
                  {money(indication.mid)} kr.{/if}
                {#if i.drops?.window_365_ends === day && !i.stale}<span
                    class="low-usual"
                  >
                    {translate("Typisk ved prisfald ·")}
                    {money(i.drops.typical_low)} kr.
                  </span>{/if}
              </small>{/if}
            <ChevronDown size={16} />
          </button>
        {/if}
        {#if i.drops?.estimate && i.drops.window_365_ends === day && !i.stale}
          <button class="estimate-link" onclick={scrollHistory}>
            {translate("Skøn · Muligt prisfald")}
            {shortDate(i.drops.estimate.from)} – {shortDate(
              i.drops.estimate.through,
            )}
            <ChevronDown size={14} />
          </button>
        {/if}
        {#if i.suggestedListing && index[i.suggestedListing]}
          <button
            class="alt-evidence"
            onclick={() => show("details", index[i.suggestedListing])}
          >
            {translate("Se længere historik for muligt match hos")}
            {data.stores[i.store]}
            <ChevronRight size={16} />
          </button>
        {/if}
        {#if i.bestBefore}<p class="notice">
            {translate("Bedst før")}
            {date(i.bestBefore)}{translate(
              ". Tjek dato og vilkår hos butikken.",
            )}
          </p>{/if}
        {#if i.discountThreshold}<p>
            {translate("Butikken viser mængderabat fra")}
            {i.discountThreshold}
            {translate(
              "stk. Den præcise rabat er ukendt. Kurven bruger enkeltprisen.",
            )}
          </p>{/if}
        {#if i.member}
          <p class="notice">
            {translate("Medlemspris.")}
            {i.memberProgram
              ? translate("Kræver ") + i.memberProgram + translate(" appen.")
              : i.source === "coop-member"
                ? translate("Kræver medlemskab af Coop.")
                : i.source === "netto-plus"
                  ? translate("Kræver Netto+ appen.")
                  : translate("Kræver medlemskab.")}
            {#if !settings.member}
              <button class="pill" onclick={() => (settings.member = true)}>
                {translate("Vis også medlemspriser")}
              </button>
            {/if}
          </p>
        {/if}
        {#if i.bundle}<p class="bundle">
            {i.bundle.count}
            {translate("stk. for")}
            {money(i.bundle.price)} kr. · {money(
              i.bundle.price / i.bundle.count,
            )}
            {translate("kr. pr. stk. ved køb af")}
            {i.bundle.count}
          </p>{/if}
        {#if i.otherObservation}<small>
            {translate("En anden kilde, Madpris, viste")}
            {money(i.otherObservation.price)}
            {translate("kr. den")}
            {date(i.otherObservation.day)}{translate(
              ". Priser kan variere lokalt.",
            )}
          </small>{/if}
        {#if i.fromPrice}<small>
            {translate(
              "Fra-pris · Vælg variant i butikken for at se den præcise pris.",
            )}
          </small>{/if}
        {#if i.limitEvidence}
          <p>
            {translate(
              "En avis med samme navn, størrelse og pris angiver maks.",
            )}
            {i.limit}
            {translate("stk. Vi bruger den grænse i kurven til og med")}
            {date(i.limitEvidence.through)}{translate(
              ". Tjek variant og vilkår.",
            )}
          </p>
          {#if index[i.limitEvidence.id]}
            <button
              class="alt-evidence"
              onclick={() => show("details", index[i.limitEvidence.id])}
            >
              {translate("Se tilbuddet i avisen")}
              <ChevronRight size={16} />
            </button>
          {/if}
        {:else if i.limit}<p>
            {translate("Maks.")}
            {i.limit}
            {translate("stk. til prisen.")}
            {i.over
              ? translate("Derefter ") +
                money(i.over) +
                translate(" kr. pr. stk.")
              : ""}
          </p>{/if}
        {#if i.ends && i.ends < "2099"}<p>
            {translate("Registreret til")}
            {date(i.ends)}
          </p>{/if}
        {#each i.future || [] as f}<p>
            {translate("Fra")}
            {date(f.day)} · {money(f.price)} kr.
          </p>{/each}
        {#if i.flyerLink || i.machineRead}<a
            href={i.flyerLink || i.link}
            target="_blank"
            rel="noreferrer"
          >
            {translate("Se side")}
            {i.flyerPage}
            {translate("i avisen ↗")}
          </a>
        {:else if i.link}<a href={i.link} target="_blank" rel="noreferrer">
            {i.shelfLink
              ? translate("Se hylden hos butikken")
              : i.link.startsWith("https://etilbudsavis.dk/")
                ? "eTilbudsavis"
                : i.source === "tilbudsugen"
                  ? translate("Se tilbuddet")
                  : translate("Se hos butikken")} ↗
          </a>{/if}
        {#if i.flyer && !i.upcoming && weeklyFlyers[i.store]}
          <p>
            <a href={weeklyFlyers[i.store]} target="_blank" rel="noreferrer">
              {translate("Denne uges avis hos")}
              {data.stores[i.store]} ↗
            </a>
          </p>
        {/if}
        {#key i.id}
          <QuantityPrice
            item={i}
            fees={extraFees}
            initialPacks={sharedPacks}
            onquantity={setSharedPacks}
            same={matches.same}
            future={futurePrices.same}
            {cart}
            {index}
            {day}
            {shortDate}
            settings={criteria}
            stores={sellerSet}
            retailers={data.stores}
            onselect={(row, n) => show("details", row, false, n)}
            onapply={(value) => {
              applyCart(value);
              dismiss();
              go("basket");
            }}
          />
          {#if selectedPieces}
            <PackComparison
              request={selectedPieces}
              {index}
              settings={criteria}
              anchor={i}
              items={pieceItems}
              onpieces={setSharedPieces}
              fees={extraFees}
              {stores}
              retailers={data.stores}
              {cart}
              {done}
              onselect={(row) => show("details", row)}
              onapply={(value) => {
                applyCart(value);
                dismiss();
                go("basket");
              }}
            />
          {/if}
          {@render shelf(i, scanned, matches.same)}
        {/key}
      </div>
      {#key i.id}
        <Compare
          bind:this={comparison}
          initialView={initialComparison}
          item={i}
          exactFirst={groupActive && groupedHits.counts.has(i.id)}
          {category}
          scope={comparisonScope}
          oncategory={openCategory}
          onexpand={expandStores}
          {matches}
          future={futurePrices}
          retailers={data.stores}
          href={(o) => (portable ? "#item" : itemPath(o))}
          onselect={openProduct}
        />
        {#if !i.flyer && !i.upcoming}
          <div class="history-panel" bind:this={historyPanel}>
            <History
              item={i}
              same={matches.same}
              stores={data.stores}
              {day}
              onselect={(o) => show("details", o)}
            />
          </div>
        {/if}
      {/key}
      <div class="product-source">
        {#key i.id}
          <CommunityPrices
            index={community}
            codes={i.codes.filter((c) => !i.localCodes?.includes(c))}
            datestamp={date}
          />
        {/key}
        <p class="evidence">
          {translate("Kilde ·")}
          {sourceName(i, data.stores)}
          {i.codeSource === "madpris-sku"
            ? translate(" · Stregkode fra Madpris")
            : ""}
        </p>
        <small>{i.codes.join(" · ") || i.id}</small>
        {#if i.packLabels?.length}
          <small>
            {translate("Emballage og variant ·")}
            {#each i.packLabels as label, n}
              {n ? " · " : ""}
              <a href={label.url} target="_blank" rel="noreferrer">
                {label.source} (PDF)
              </a>
            {/each}
          </small>
        {/if}
        {#if i.possibleCodes?.length}<small>
            {translate("Mulig stregkode ·")}
            {i.possibleCodes.join(" · ")}{translate(
              ". Matchet på navn, mærke og størrelse.",
            )}
          </small>{/if}
        {#if i.name !== lineTitle(i)}<small>{i.name}</small>{/if}
        {#key i.id}<OfferReport item={i} {day} />{/key}
        {#if i.choiceSource}<small>Variant · {i.choiceSource}</small>{/if}
        {#if i.variantLink}<small>
            <a href={i.variantLink} target="_blank" rel="noreferrer">
              {translate("Se varianten hos Tilbudsugen ↗")}
            </a>
          </small>{/if}
      </div>
    </div>
  {/if}
</dialog>
