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
  import { recentChanges } from "../history.js";
  import SourceHealth from "../SourceHealth.svelte";
  import History from "../History.svelte";
  import {
    bestOffers,
    currentDeals,
    dealBadge,
    recentStock,
  } from "../deals.js";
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
  import ShelfFilters from "../ShelfFilters.svelte";
  import FoodLabel from "../FoodLabel.svelte";
  import {
    shelfRows,
    labelEvidence,
    labels as shelfLabels,
  } from "../shelves.js";
  import BarcodeLookup from "../BarcodeLookup.svelte";
  import ShelfCheck from "../ShelfCheck.svelte";
  import CheckLog from "../CheckLog.svelte";
  import { cleanChecks } from "../shelf.js";
  import { marketDay, priceAgeLimits } from "../calendar.js";
  import { mergeDiscoveries, prepare } from "../snapshot.js";
  import { downloadOffline } from "../offline.js";
  import {
    forgetPrices,
    prices,
    registerWorker,
    supported,
  } from "../localApp.js";
  import {
    checkSources,
    numericCode,
    validCode,
    localCode,
  } from "../barcode.js";
  import Share from "../Share.svelte";
  import LiveBasket from "../LiveBasket.svelte";
  import RetailerLinks from "../RetailerLinks.svelte";
  import { inviteToken } from "../liveBasket.js";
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
  import BackgroundAlerts from "../BackgroundAlerts.svelte";
  import WatchedSearches from "../WatchedSearches.svelte";
  import { evaluateWatches, ruleKey, validRules } from "../searchWatches.js";
  import Saved from "../Saved.svelte";
  import Receipts from "../Receipts.svelte";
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
    const invitation = inviteToken(location.hash);
    if (invitation) {
      liveInvite = invitation;
      page = "basket";
      q = "";
      missingProduct = "";
      navigation.replaceState("/", {});
      return;
    }
    if (location.hash === "#saved") {
      page = "saved";
      return;
    }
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
    norm,
    cost,
    gauge,
  } from "../search.js";
  import { amount, unit, lineDetail } from "../display.js";
  import "./style.css";
  let data = $state.raw();
  let publicPrices = $state(false);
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
  let liveInvite = $state("");
  let liveMode = $state(false);
  function showLive(value) {
    liveMode = !!value;
    undoCart = null;
    cart = value?.cart ?? restore("cart", {});
    done = value?.done ?? restore("done", []);
    cartLabels = value ? {} : restore("cartLabels", {});
  }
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
  let canInstall = $state(false);
  let keepPrices = $state(false);
  let offlineBusy = $state(false);
  let offlineError = $state(false);
  let offlineSnapshot = $state(false);

  async function toggleOffline() {
    offlineBusy = true;
    offlineError = false;
    try {
      if (keepPrices) {
        await forgetPrices();
        keepPrices = false;
        localStorage.removeItem("ps-keep-prices");
      } else {
        await registerWorker();
        keepPrices = true;
        if (!(await load()) || !remember("keep-prices", true)) {
          keepPrices = false;
          await forgetPrices();
          offlineError = true;
        }
      }
    } catch {
      offlineError = true;
    } finally {
      offlineBusy = false;
    }
  }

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
      if (previous && previous === version && info.catalogueETag && !updating) {
        pending = info.catalogueETag !== version;
        if (keepPrices && (pending || offlineSnapshot)) await load();
      }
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
    search: "Search",
    saved: "Saved",
    scan: "Scan",
    basket: "Basket",
    details: "Details",
    sharedBasket: "Shared basket",
    shareBasket: "Share basket",
    stores: "Stores",
    sources: "Price sources",
  };
  const tabs = [
    ["search", Search],
    ["saved", Heart],
    ["scan", ScanBarcode],
    ["basket", ShoppingBasket],
  ];
  const popular = [
    "beef",
    "monster",
    "butter",
    "asparagus-tips",
    "pepsi-max",
    "coffee",
  ].map((kind) => comparisonCategory({ kind }));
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
  function stockLabel(stock) {
    return translate("In stock at {count} of {total} locations")
      .replace("{count}", stock.inStock)
      .replace("{total}", stock.checked);
  }
  const prefs = portable ? window.portablePrefs : null;
  const prefix = portable
    ? "ps-offline-" + (prefs?.stamp || "base") + "-"
    : "ps-";
  const remember = (key, value) => {
    if (liveMode && ["cart", "cartLabels", "done"].includes(key)) return true;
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
  onMount(() => startLanguage(prefix, prefs?.values?.language));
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
    autoCheck = !portable && restore("auto-check", true) === true;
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
      canInstall = supported();
      keepPrices = canInstall && restore("keep-prices", false) === true;
      if (keepPrices) registerWorker().catch(() => (offlineError = true));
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
    if (extra?.items?.length) active = mergeDiscoveries(d, extra, active);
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
        language: language.preference,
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
      let release = "";
      const current = async () => {
        if (portable) {
          const bytes = Uint8Array.from(atob(window.portableCatalogue), (c) =>
            c.charCodeAt(0),
          );
          return new Response(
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
          return fetch(info.catalog);
        } else return fetch("/api/v1/catalog?compact=true");
      };
      const {
        data: d,
        ready,
        offline,
        stored,
        version: tag,
        publicPrices: isPublic,
      } = await prices(
        current,
        day,
        (value) => {
          if (first) loading = value;
        },
        keepPrices,
        first,
      );
      offlineSnapshot = offline;
      if (keepPrices) offlineError = !stored;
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
      version = (offline ? "" : release) || tag;
      publicPrices = !!isPublic || !!offline;
      pending = offline;
      updateError = offline;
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
      return stored;
    } catch {
      if (first) error = "Could not load prices. Check your connection.";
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
  let department = $state("");
  let productLabel = $state("");
  const browsing = $derived(
    page === "search" && !scanned && !!(department || productLabel),
  );
  function chooseShelf(category, label) {
    department = category;
    productLabel = label;
    size = "";
    flavour = "";
    max = 40;
  }
  function matchingShelf(rows) {
    return browsing ? shelfRows(rows, department, productLabel) : rows;
  }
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
    matchingShelf(
      q.trim().length > 1
        ? lookup(nextList, q, sort, stores, beef ? fat : 0)
        : nextList,
    ),
  );
  const currentMatches = $derived(
    q.trim().length > 1
      ? displayOffers(
          matchingShelf(
            lookup(
              searchPool(table, allowed, q, criteria),
              q,
              sort,
              sellerSet,
              beef ? fat : 0,
            ),
          ),
        )
      : browsing
        ? displayOffers(
            matchingShelf(allowed)
              .filter((i) => sellerSet.has(i.store))
              .sort(
                (a, b) =>
                  Number(!!a.stale) - Number(!!b.stale) ||
                  Number(!!a.fromPrice) - Number(!!b.fromPrice) ||
                  a.price - b.price,
              ),
          )
        : [],
  );
  const showUpcoming = $derived(mode === "later" && page === "search");
  const facets = $derived(
    q.trim()
      ? searchFacets([...currentMatches, ...futureMatches], q)
      : { flavours: [], sizes: [] },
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
    const offers = matchingShelf(
      lookup(
        pool.filter((row) => eligible(row, includeMember)),
        q,
        sort,
        sellerSet,
        beef ? fat : 0,
      ),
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
      const hits = matchingShelf(
        lookup(pool, q, sort, available, beef ? fat : 0),
      );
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
    !scanned && !browsing && page === "search" && !showUpcoming && q.trim()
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
  const home = $derived(page === "search" && !q.trim() && !browsing);
  const ranked = $derived(bestOffers(items, byCode, sellerSet, criteria, day));
  const showBest = $derived(
    home && !showUpcoming && offerView === "best" && storeCount >= 2,
  );
  const deals = $derived(
    showBest ? [...ranked.keys()] : currentDeals(allowed, sellerSet, day),
  );
  function chooseOffers(view) {
    mode = "now";
    offerView = view;
    max = 40;
  }
  const reserved = $derived(listingReservations(cart, index));
  function basketIssue(k) {
    const row = index[k];
    if (!row && data?.soldOut?.[k])
      return translate("Sold out online") + " · " + date(data.soldOut[k]);
    return (
      unavailable(row, cart[k], settings.area, translate) ||
      (row && repeatsListing(row, reserved)
        ? translate("Duplicate barcode at this store. Keep one price.")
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
        : q.trim() || browsing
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
        translate("Already in basket from this store. Edit quantity there."),
      );
      return;
    }
    if (n > 0 && i.limit && !i.over && (cart[i.id] || 0) + n > i.limit) {
      alert(
        translate("Max. ") + i.limit + " " + translate("at this price") + ".",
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
  let scanSession = 0;
  function stop() {
    scanSession++;
    controls?.stop();
    controls = null;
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
    if (dialogName === "scan" && autoCheck) checkSources().catch(() => {});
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
    chooseShelf("", "");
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
  let autoCheck = $state(false);
  let scanCount = $state(0);
  let pendingScan = "";
  function scanSearch(text) {
    pendingScan = text;
    scanCount++;
    search(text);
  }
  function takeScan(code) {
    const run = !!pendingScan && code === pendingScan;
    pendingScan = "";
    return run;
  }
  async function camera() {
    scanError = "";
    stop();
    const session = scanSession;
    if (!navigator.mediaDevices?.getUserMedia) {
      scanError =
        "Live scanning requires HTTPS. Take a photo or enter the barcode.";
      return;
    }
    try {
      const { BrowserMultiFormatReader } = await import("@zxing/browser");
      if (session !== scanSession || modal !== "scan") return;
      const active = await new BrowserMultiFormatReader().decodeFromConstraints(
        { video: { facingMode: { ideal: "environment" } } },
        video,
        (r, e, c) => {
          if (
            r &&
            numericCode(r.getText()) &&
            session === scanSession &&
            modal === "scan"
          ) {
            c.stop();
            scanSearch(r.getText());
          }
        },
      );
      if (session !== scanSession || modal !== "scan") active.stop();
      else controls = active;
    } catch {
      if (session === scanSession)
        scanError = "Camera unavailable. Use a photo or enter the barcode.";
    }
  }
  async function photo(e) {
    const f = e.target.files[0];
    if (!f) return;
    stop();
    const session = scanSession;
    const url = URL.createObjectURL(f);
    try {
      const { BrowserMultiFormatReader } = await import("@zxing/browser");
      const r = await new BrowserMultiFormatReader().decodeFromImageUrl(url);
      if (!numericCode(r.getText())) throw Error();
      if (session === scanSession && modal === "scan") scanSearch(r.getText());
    } catch {
      if (session === scanSession)
        scanError = "Could not read the code. Try moving closer.";
    } finally {
      URL.revokeObjectURL(url);
      e.target.value = "";
    }
  }
  const pack = $derived(
    page === "search" && !browsing && !showUpcoming && q.trim()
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
          translate(" out of ") +
          available.length +
          translate(" stores")
        : "",
      settings.channel === "store"
        ? translate("Physical stores only")
        : settings.channel === "online"
          ? translate("Online only")
          : "",
      settings.onlyOffers ? translate("Offers only") : "",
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
    const text = translate(category.name);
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
        : translate("PriceScout · Compare groceries")}</title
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
          aria-label={translate("Language")}
          value={language.preference}
          onchange={(e) => chooseLanguage(e.currentTarget.value)}
        >
          <option value="en" lang="en">English</option>
          <option value="da" lang="da">Dansk</option>
          <option value="auto">{translate("Automatic")}</option>
        </select>
      </label>
      <button
        class="region"
        title={area?.name || translate("Denmark")}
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
          ? translate("Offline. Showing previous prices.")
          : translate("New prices available.")}
      </span>
      <button class="pill" onclick={load} disabled={updating}>
        {updating ? translate("Loading…") : translate("Update prices")}
      </button>
    </div>
  {/if}
{/snippet}

<main class="wrap">
  {#if !modal}{@render updateNotice()}{/if}
  {#if data && (portable || offlineSnapshot || data.day < day)}
    <p class="notice">
      {translate("Prices from")}
      {date(data.day)}
      {#if table.agedOut.length}
        · {translate(
          "Prices last checked over {days} days ago are hidden unless the offer has fixed dates.",
        ).replace("{days}", priceAgeLimits.visibleDays)}
      {:else}
        {translate("· Expired offers with known end dates are hidden.")}
      {/if}
    </p>
  {/if}
  {#if missingOverview}<p role="status">
      {translate("This item is no longer listed.")}
    </p>{/if}
  {#if missingProduct && data}
    {#key missingProduct}
      <LastSeen
        id={missingProduct}
        soldOut={Object.hasOwn(data.soldOut || {}, missingProduct)
          ? data.soldOut[missingProduct]
          : null}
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
      {#if !q.trim()}<h1>{translate("Find the best price")}<span>.</span></h1>
        <p>
          {storeCount === 1
            ? translate("Showing prices from ") +
              data.stores[available.find((k) => stores.includes(k))] +
              "."
            : storeCount
              ? translate("Compare groceries across ") +
                storeCount +
                translate(" stores.")
              : translate("Compare Danish grocery prices.")}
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
          oninput={(event) => {
            if (numericCode(event.currentTarget.value.trim()))
              chooseShelf("", "");
            if (missingProduct) {
              missingProduct = "";
              if (!portable) navigation.replaceState("/", {});
            }
            max = 40;
            fat = 0;
            size = "";
            flavour = "";
          }}
          placeholder={translate("Search products or barcodes")}
          aria-label={translate("Search products")}
        />
        {#if q}<button
            type="button"
            aria-label={translate("Clear")}
            onclick={() => search("")}
          >
            <X />
          </button>{/if}
        <button
          type="button"
          class="scan"
          onclick={() => show("scan")}
          aria-label={translate("Scan barcode")}
        >
          <ScanBarcode />
        </button>
      </form>
      {#if !q.trim()}<div class="chips">
          {#each popular as { name }}<button
              onclick={() => search(translate(name))}
            >
              {translate(name)}
            </button>{/each}
        </div>{/if}
    </section>
  {/if}
  {#if error}<p>{translate(error)}</p>
    <button class="solid" onclick={load}>{translate("Retry")}</button>
  {:else if !data}
    <div class="loading">
      <progress
        aria-label={translate("Loading prices")}
        max="100"
        value={loading || undefined}
      ></progress>
      <p>
        {opening
          ? translate("Loading comparisons…")
          : translate("Loading prices…")}{loading ? " " + loading + " %" : ""}
      </p>
    </div>
  {:else}
    {#if page === "basket"}
      <div class="row cart-heading">
        <h1>{translate("Shopping basket")}</h1>
        {#if !portable && Object.keys(cart).some((k) => !done.includes(k))}
          <button
            class="pill"
            aria-label={translate("Share basket")}
            onclick={() => show("shareBasket")}
          >
            <ShareIcon size={16} />
            {translate("Share")}
          </button>
        {/if}
      </div>
    {/if}
    {#if !portable}
      <LiveBasket
        visible={page === "basket"}
        {publicPrices}
        invite={liveInvite}
        {cart}
        {done}
        {index}
        onactive={showLive}
        ondismiss={() => (liveInvite = "")}
      />
    {/if}
    {#if page === "basket"}
      {#if missing.length}<p>
          {translate("These items are excluded from the total.")}
        </p>
        {#each missing as k}
          <div class="line">
            <span>
              {cart[k]} × {cartLabels[k] || k}
              <small>{basketIssue(k)}</small>
            </span>
            {#if index[k]?.limit && cart[k] > index[k].limit && !index[k].stale && !index[k].upcoming}
              <button
                class="pill"
                onclick={() => change(index[k], index[k].limit - cart[k])}
              >
                {translate("Use")}
                {index[k].limit}
              </button>
            {/if}
            <button class="pill" onclick={() => change({ id: k }, -cart[k])}>
              {translate("Remove")}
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
              {translate("Priced items ·")}
              {lines.reduce((sum, row) => sum + cart[row.id], 0)}
              {translate("pcs.")}
              · {countStores}
              {countStores === 1 ? translate("store") : translate("stores")}
            </small>
            <h2>{money(total)} kr.</h2>
          </div>
          <div class="charges">
            {#if fee}<div>
                {translate("My fees")} <span>+{money(fee)} kr.</span>
              </div>{/if}
            <div>
              {translate("Known deposits")} <span>+{money(pant)} kr.</span>
            </div>
            <strong>
              {missing.length ? translate("Subtotal") : translate("Total")}
              {money(total + fee + pant)} kr.
            </strong>
          </div>
        </div>
        <p>
          {Object.keys(fees).length
            ? translate(
                "Estimate including your own fees. Check deposits and minimum orders.",
              )
            : translate(
                "Estimate. Deposits may be missing and delivery is excluded.",
              )}
        </p>
        {#if lines.some((i) => i.variants || i.member || i.limited)}<p
            class="notice"
          >
            {translate("Check variant, store and membership requirements.")}
          </p>{/if}
        {#if undoCart}
          <div class="notice cart-updated" role="status">
            {translate("Basket updated.")}
            <button
              bind:this={undoButton}
              class="pill"
              onclick={() => applyCart(undoCart, true)}
            >
              {translate("Undo")}
            </button>
          </div>
        {/if}
      {/if}
      {#if !portable && lines.length}
        <RetailerLinks
          {lines}
          {cart}
          {done}
          {index}
          {stores}
          {byCode}
          settings={criteria}
          retailers={data.stores}
        />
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
                    {translate("kr. in fees")}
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
                  aria-label={translate("Bought")}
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
                      ? translate(" · Member")
                      : ""}{i.variants ? translate(" · Check variant") : ""}
                  </small>
                </button>
                {@render step(i)}
              </div>{/each}{/if}
        {/each}
        <button
          class="pill"
          onclick={() => {
            if (confirm(translate("Empty the basket?"))) {
              undoCart = null;
              cart = {};
              done = [];
              remember("cart", cart);
              remember("done", done);
            }
          }}
        >
          <Trash2 size={16} />{translate("Empty basket")}
        </button>
      {:else}<p>
          {translate("Use the plus button to add items to your shopping list.")}
        </p>
        <button class="solid" onclick={() => go("search")}>
          {translate("Find products")}
        </button>{/if}
    {:else}
      {#if scanned && page === "search" && !showUpcoming}
        {#key scanned + "-" + scanCount}
          <BarcodeLookup
            code={scanned}
            indexed={byCode.get(codeKey(scanned)) || []}
            {stores}
            {takeScan}
            {autoCheck}
            areas={data.areas}
            {day}
            retailers={data.stores}
            dates={data.dates}
            onopen={(row) => show("details", row)}
            onscan={() => show("scan")}
            channel={settings.channel}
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
        {/key}
      {/if}
      <div class="row">
        {#if canGroup}
          <div
            class="group-results"
            role="group"
            aria-label={translate("Search results")}
          >
            <button aria-pressed={!grouped} onclick={() => groupResults(false)}>
              {translate("All")} <span>{results.length}</span>
            </button>
            <button aria-pressed={grouped} onclick={() => groupResults(true)}>
              {translate("Grouped")} <span>{groupedHits.rows.length}</span>
            </button>
          </div>
        {:else}
          <h2>
            {page === "saved"
              ? translate("Saved items")
              : showUpcoming
                ? translate("Upcoming offers")
                : pack?.alternative
                  ? translate("Combinations")
                  : scanned
                    ? translate("Filtered catalogue")
                    : q.trim() || browsing
                      ? translate("Search results")
                      : showBest
                        ? translate("Best offers right now")
                        : translate("Current offers")}
            {#if !pack?.alternative}<small>
                {page === "saved"
                  ? saved.length + rules.length
                  : visible.length}
              </small>{/if}
          </h2>
        {/if}
        <button class="pill" onclick={() => show("stores")}>
          <SlidersHorizontal size={16} />
          {translate("Stores ·")}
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
              {translate("Best")}
            </button>
            <button
              aria-pressed={!showUpcoming && !showBest}
              onclick={() => chooseOffers("all")}
            >
              {translate("All offers")}
            </button>
          {:else}
            <button
              aria-pressed={!showUpcoming}
              onclick={() => {
                mode = "now";
                max = 40;
              }}
            >
              {translate("Now")}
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
            {translate("Upcoming ·")}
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
              {translate("Offers only")}
            </button>{/if}
        </div>
        {#if !scanned}
          <ShelfFilters
            {department}
            label={productLabel}
            onchoose={chooseShelf}
          />
        {/if}
        {#if showBest}
          <details class="offer-help">
            <summary>
              {translate("30- or 90-day lows · How we rank offers")}
            </summary>
            <p>
              {translate(
                "We compare one pack with the same barcode and size at two or more selected stores, before deposits and delivery. Savings are against the next cheapest store. Prices must match or beat the recorded low. We rank by the gap to the historical median and the next store, with extra weight for 90-day lows. Some days have no observations.",
              )}
            </p>
            <p>
              {translate(
                "Read left to right through yesterday. Tall green bars show days at or below the price shown. Short grey bars show higher prices. Gaps mean no data. We count prices where buying today saves up to 10%, or the previous low if today saves more.",
              )}
            </p>
          </details>
        {:else if home && !showUpcoming && storeCount < 2}
          <p class="group-hint">
            {translate("Select at least two stores to see the best offers.")}
          </p>
        {/if}
      {/if}
      {#if q.trim()}
        <div class="chips sorts">
          {#each [["best", "Relevance"], ["price", "Lowest price"], ["unit", querySpec(q).kind === "egg" ? "Per egg" : "Kg / litre"]] as [v, l]}<button
              class={{ chosen: sort === v }}
              onclick={() => (sort = v)}
            >
              {translate(l)}
            </button>{/each}
          {#if beef}<select aria-label={translate("Fat")} bind:value={fat}>
              <option value={0}>
                {translate("All fat levels")}
              </option><option value={12}>
                {translate("Max. 12%")}
              </option><option value={7}>{translate("Max. 7%")}</option>
            </select>{/if}
        </div>
        {#if beerSwitch}
          <div
            class="chips beer-filter"
            role="group"
            aria-label={translate("Choose beer")}
          >
            {#each [["Beer", "Beer"], ["Alcohol-free", "Alcohol-free beer"], ["Only 0.0%", "0.0% beer"]] as [label, term], position}
              <button
                class={{ chosen: beerMode === position }}
                aria-pressed={beerMode === position}
                onclick={() => chooseBeer(translate(term))}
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
                    ? translate("All types")
                    : translate("All variants")}
                </option>
                {#each facets.flavours as option}
                  <option value={option}>{option}</option>
                {/each}
              </select>
            {/if}
            {#if facets.sizes.length > 1}
              <select
                aria-label={translate("Size")}
                bind:value={size}
                onchange={() => (max = 40)}
              >
                <option value="">{translate("All sizes")}</option>
                {#each facets.sizes as [k, row]}
                  <option value={k}>{amount(row)}</option>
                {/each}
              </select>
            {/if}
          </div>
        {/if}
        {#if q.trim().length > 1 && page === "search" && !browsing}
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
            {settings.member ? translate("Hide") : translate("Show")}
            {memberCount}
            {memberCount === 1
              ? translate("member price")
              : translate("member prices")}
          </button>
        {/if}
        {#if spec.kind === "beer-free"}
          <p class="caption">
            {spec.zeroOnly
              ? translate("Only items listed as 0.0% by the store.")
              : translate(
                  "Alcohol-free includes beer labelled 0.5%. Check the label.",
                )}
          </p>
        {/if}
        {#if /asparg/.test(q.toLowerCase())}<p>
            {translate(
              "Check drained weight. Weight and packaging may vary by store.",
            )}
          </p>{/if}
      {:else if showUpcoming}<p class="caption">
          {translate("Announced offers after")}
          {date(day)}{translate(". Prices apply from the date shown.")}
        </p>
      {:else if page === "search"}<p class="caption">
          {translate(
            showBest
              ? "Savings vs. the next cheapest store ·"
              : "Selected items across stores ·",
          )}
          {date(data.day)}
        </p>{/if}
      {#if scanned && page === "search" && !showUpcoming}
        {#key scanned + "-" + scanCount}
          {#if advertised.length}
            <section
              class="ad-matches"
              aria-label={translate("Variant offers")}
            >
              <strong>{translate("Variant offers")}</strong>
              <small>
                {translate("Same variant and size. The flyer has no barcode.")}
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
                        ? translate(" · Member")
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
      {#if !portable}
        <BackgroundAlerts
          visible={page === "saved"}
          {publicPrices}
          {stores}
          {settings}
          {targets}
          {rules}
          {saved}
        />
      {/if}
      {#if watchError}<p class="notice" role="alert">
          {translate("This search could only be saved in this tab.")}
        </p>{/if}
      {#if page === "saved"}
        {#if !portable}<Receipts today={day} />{/if}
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
            <summary>{translate("My shelf prices ·")} {checks.length}</summary>
            <p>
              {translate(
                "Prices you recorded before deposits. Tap an item to search its barcode.",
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
          soldOut={data.soldOut}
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
              "No single pack of that size. See combinations of packs and singles.",
            )}
          </p>
        {:else if !visible.length && (!scanned || showUpcoming)}<p>
            {memberCount && !settings.member
              ? translate("Only member prices match your search.")
              : browsing
                ? translate(
                    "No matches for these filters. Try another category or label.",
                  )
                : q.trim()
                  ? translate(
                      "No matches in selected stores. Try a shorter name or more stores.",
                    )
                  : showUpcoming
                    ? translate("No upcoming offers at selected stores.")
                    : showBest
                      ? translate(
                          "No offers beat the other stores with enough price history. Try All offers.",
                        )
                      : translate(
                          "No marked offers. Search for an item to see prices.",
                        )}
          </p>{/if}
        {#if !portable && !visible.length && !scanned && !browsing && !showUpcoming && !settings.onlyOffers && q.trim().length >= 3 && q.trim().length <= 100}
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
              "Lowest price per pack. Open a product for stores and price history.",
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
                      deal.days === 90 ? "Low · 90 days" : "Low · 30 days",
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
                      ? translate(" · Member")
                      : i.flyer
                        ? translate(" · Flyer")
                        : i.online
                          ? " · Online"
                          : ""}{hasCode(i.possibleCodes, q.trim())
                      ? translate(" · Possible match")
                      : ""}
                  </small>
                  {#if i.stale}<small class="starts">
                      {translate("Older price ·")}
                      {date(i.sourceDay)}
                    </small>
                  {:else if i.upcoming}<small class="starts">
                      {translate("From")}
                      {shortDate(i.starts)}
                    </small>{/if}
                  <strong>{key ? productName(i) : lineTitle(i)}</strong>
                  {#if recentStock(i, day) && i.stock.inStock < i.stock.checked}
                    <small class="bundle">
                      {stockLabel(i.stock)} · {shortDate(i.stock.day)}
                    </small>
                  {/if}
                  {#if browsing && productLabel}
                    <small class="bundle">
                      {translate(shelfLabels[productLabel].title)} · {translate(
                        labelEvidence(i, productLabel) === "retailer"
                          ? "Retailer label"
                          : "In product name",
                      )}
                    </small>
                  {/if}
                  {#if lead}<small class="bundle">
                      −{money(lead.saving)} kr. {lead.days === 1
                        ? translate("tomorrow")
                        : translate("in ") + lead.days + translate(" days")}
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
                          ? lineDetail(i)
                          : amount(i)} ·
                      <span class="seller-count">
                        {groupedHits.counts.get(i.id)}
                        {groupedHits.counts.get(i.id) === 1
                          ? translate("store")
                          : translate("stores")}
                      </span>
                    {:else}
                      {i.variantConflict === "caffeine"
                        ? translate("Check caffeine on the label")
                        : i.variantConflict
                          ? translate("Check variant on the label")
                          : i.sizeConflict
                            ? translate("Check pack size")
                            : lineDetail(i)}
                    {/if}
                  </small>
                  {#if deal}
                    <small class="deal-history">
                      {#if deal.changeFromLow === 0}
                        {translate(
                          deal.comparisonDays === 90
                            ? "Matches 90-day low"
                            : "Matches 30-day low",
                        )}
                      {:else}
                        <b>{money(Math.abs(deal.changeFromLow))} kr.</b>
                        {translate(deal.changeFromLow > 0 ? "above" : "below")}
                        {translate(
                          deal.comparisonDays === 90
                            ? "90-day low"
                            : "30-day low",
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
                      {translate("of")}
                      {deal.observedDates}
                      {translate("tracked days")}
                    </small>
                    <small class="deal-gap">
                      {translate("Save")}
                      {money(deal.other - i.price)} kr. · {deal.count}
                      {translate("stores")}
                    </small>
                  {/if}
                  {#if i.bundle}<small class="bundle">
                      {i.bundle.count}
                      {translate("for")}
                      {money(i.bundle.price)} kr.
                    </small>{/if}
                  {#if i.memberOffer}<small class="bundle member-note">
                      {i.memberOffer.program} · {money(i.memberOffer.price)} kr.
                    </small>{/if}
                </div>
                <div class="price">
                  <strong>
                    {i.fromPrice ? translate("From ") : ""}{money(i.price)}
                    <em>kr.</em>
                  </strong><small>
                    {unit(i) || amount(i)}
                  </small>
                </div>
              </a>
              <button
                class={["heart", { liked: saved.includes(i.id) }]}
                onclick={() => toggle(i)}
                aria-label={translate("Save item")}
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
            {translate("Show more")}
          </button>{/if}
      {/if}
    {/if}
    <footer>
      <button onclick={() => show("stores")}>
        <Info size={16} />
        {translate("Chain prices · Sources and dates")}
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
          aria-label={translate("Remove one")}
          onclick={() => change(i, -1)}
        >
          <Minus size={16} />
        </button>{cart[i.id]}{/if}
      <button
        aria-label={translate("Add to basket")}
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
        aria-label={translate("Back to previous item")}
        onclick={() => history.back()}
      >
        <ChevronLeft size={18} />
        {translate("Back")}
      </button>
    {:else}
      <h2 style="margin-right:auto">
        {overview ? translate("Prices") : translate(viewLabels[modal])}
      </h2>
    {/if}
    {#if selected && !portable}
      {#if !overview}<button
          class="pill save-detail"
          aria-pressed={saved.includes(selected.id)}
          aria-label={saved.includes(selected.id)
            ? translate("Remove from saved")
            : translate("Save item")}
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
          aria-label={translate("Show QR code")}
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
    <button class="pill" aria-label={translate("Close")} onclick={close}>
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
          "This link only contains IDs and quantities for items left to buy. Open it on the same Wi-Fi while the computer is on.",
        )}
      </p>
      {#key linkOrigin + sharePath}
        <Share
          basket
          title={translate("My basket · PriceScout")}
          url={linkOrigin + sharePath}
        />
        {#if phoneLink}
          <PhoneLink url={linkOrigin + sharePath} />
        {:else}
          <p>{translate("This link only works on this computer.")}</p>
        {/if}
      {/key}
    {:else}
      <p>
        {translate("Basket too large for a short link. Try fewer items.")}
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
    {#key day}
      <SourceHealth query={q} stores={data.stores} />
    {/key}
  {:else if modal === "stores" && data}
    {#if !portable}<button class="pill" onclick={() => show("sources")}>
        {translate("Source health and flyer archive")} →
      </button>{/if}
    <label class="row area-choice">
      <strong>{translate("Theme")}</strong>
      <select
        aria-label={translate("Theme")}
        value={theme.preference}
        onchange={(e) => chooseTheme(e.currentTarget.value)}
      >
        <option value="auto">{translate("Use system setting")}</option>
        <option value="light">{translate("Light")}</option>
        <option value="dark">{translate("Dark")}</option>
      </select>
    </label>
    {#if Object.keys(data.areas || {}).length}
      <label class="row area-choice">
        <strong>{translate("Area")}</strong>
        <select
          aria-label={translate("Area")}
          value={settings.area}
          onchange={(e) => chooseArea(e.currentTarget.value)}
        >
          <option value="">{translate("Denmark")}</option>
          {#each Object.entries(data.areas).sort( (a, b) => a[1].name.localeCompare(b[1].name, "da") ) as [key, details]}
            <option value={key}>{details.name}</option>
          {/each}
        </select>
      </label>
      <small class="area-help">
        {area
          ? translate("Check pickup, delivery area and fees.")
          : translate("Choose a city for local prices and pickup.")}
      </small>
    {/if}
    <div
      class="chips channel"
      role="group"
      aria-label={translate("Show prices from")}
    >
      {#each [["all", "All"], ["store", "In store"], ["online", "Online"]] as [key, text]}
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
        "Include member prices",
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
            ? translate("Hide QR code")
            : translate("Open PriceScout on your phone")}
        </button>
      {/if}
      {#if canInstall}
        <details class="store-sources offline-app">
          <summary>{translate("Install and use offline")}</summary>
          <p>
            {translate(
              "Choose Install app or Add to Home Screen in your browser. On iPhone, open the Share menu first.",
            )}
          </p>
          <p>
            {translate(
              "Save public prices on this device. PriceScout updates them when open and connected. Live tools need a connection.",
            )}
          </p>
          <button
            class="pill"
            disabled={offlineBusy || updating}
            onclick={toggleOffline}
          >
            {translate(
              offlineBusy
                ? "Loading…"
                : keepPrices
                  ? "Remove offline prices"
                  : "Keep prices offline",
            )}
          </button>
          {#if offlineError}
            <p role="status">
              {translate(
                "Could not save offline prices. Check storage and use the public catalogue.",
              )}
            </p>
          {:else if keepPrices && !offlineBusy}
            <p role="status">{translate("Prices saved for offline use.")}</p>
          {/if}
        </details>
      {/if}
      <button class="pill offline" disabled={downloading} onclick={offlineCopy}>
        {downloading
          ? translate("Downloading…")
          : translate("Download offline copy with my list")}
      </button>
      <p>
        {translate(
          "Includes prices, basket, shelf prices, saved items and filters. Open in a browser before leaving. Changes stay in the copy.",
        )}
      </p>
      <a href="/offline.html" download="PriceScout.html">
        {translate("Download catalogue only")}
      </a>
      {#if failedDownload}<p role="status">
          {translate(
            "Could not download your list. Retry or download just the catalogue.",
          )}
        </p>{/if}
    {/if}
    <details class="store-sources">
      <summary>{translate("Privacy and product images")}</summary>
      <p>
        {translate(
          "No tracking cookies, ads or visitor analytics. Personal baskets, receipts and shopping preferences are stored in this browser. Live baskets and price notifications use the server when you opt in.",
        )}
      </p>
      <p>
        {translate(
          "Barcode and receipt photos stay on your device. By default, Scan sends barcodes to external services to check missing prices. You can turn this off in Scan.",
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
          />{translate("Show product images")}
        </label>
        <p>
          {translate(
            "PriceScout retrieves images from selected suppliers via the local server. It never forwards your search or browser cookies.",
          )}
        </p>
      {/if}
    </details>
    <details class="store-sources">
      <summary>{translate("Prices and sources")}</summary>
      <p>
        {translate(
          "Denmark · DKK · Dates show the latest source observation. Items may sell out. Check offers, deposits and limits.",
        )}
      </p>
      <p>
        {translate(
          "Prices come from stores, flyers, loyalty programmes and price comparison services. Local prices may vary by delivery or pickup location. Open an item to see its source.",
        )}
      </p>
    </details>
    <div class="store-actions">
      <button class="solid" onclick={close}>
        {translate("Show products")}
      </button>
    </div>
  {:else if modal === "scan"}
    {#if !portable}
      <label class="auto-check">
        <input
          type="checkbox"
          checked={autoCheck}
          onchange={(e) => {
            autoCheck = e.currentTarget.checked;
            remember("auto-check", autoCheck);
          }}
        />
        {translate("Check all stores when I scan")}
      </label>
      <p>
        {translate(
          "To find missing prices, we send only the barcode to external services. Photos stay on this device.",
        )}
      </p>
    {/if}
    {#if liveCamera}<video bind:this={video} autoplay muted playsinline></video>
      <button class="solid" onclick={camera}>
        <ScanBarcode />{translate("Start camera")}
      </button>{:else}<p>
        {translate(
          "Take a clear picture of the entire barcode or enter its number. Live scanning requires HTTPS.",
        )}
      </p>{/if}
    <label class="pill">
      <Camera />{translate("Take or choose photo")}<input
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
          scanError = "Enter 8, 12, 13 or 14 digits.";
          return;
        }
        scanSearch(manual.trim());
      }}
    >
      <input
        aria-label={translate("Barcode")}
        inputmode="numeric"
        pattern={"[0-9]{8,14}"}
        required
        placeholder={translate("Enter barcode")}
        bind:value={manual}
      /><button><Search /></button>
    </form>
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
                ? translate(" · Bottle")
                : i.container === "can"
                  ? translate(" · Can")
                  : ""}
              {i.limited ? translate("· Selected stores only") : ""}
            </p>
          </div>
        </div>
        {#if i.area}<p class="notice">
            {translate("Local price ·")}
            {i.branch}{translate(
              ". Check pickup, delivery and current price with the store.",
            )}
            {#if i.area !== settings.area && data.areas[i.area]}
              <button class="pill" onclick={() => chooseArea(i.area)}>
                {translate("Choose")}
                {data.areas[i.area].name}
              </button>
            {/if}
          </p>{/if}
        {#if i.variantConflict === "caffeine"}
          <p class="notice">
            {translate(
              "The store lists this as caffeine-free. Others list caffeine for this barcode. Check the label. Excluded from basket calculations.",
            )}
          </p>
        {:else if i.variantConflict}
          <p class="notice">
            {translate(
              "Store name and manufacturer barcode suggest different variants. Check the label. Excluded from basket calculations.",
            )}
          </p>
        {:else if i.strengthConflict}
          <p class="notice">
            {translate("Conflicting alcohol content. Check the label.")}
          </p>
        {:else if i.kind === "beer-free" && i.abv !== 0}
          <p class="notice">
            {#if i.freeSource === "gtin"}
              {translate("Another store lists this barcode as alcohol-free.")}
            {:else}
              {translate("Listed as alcohol-free by the store.")}
            {/if}
            {#if i.abv != null}
              {translate("Reported alcohol content is")}
              {String(i.abv).replace(".", ",")} %.
            {:else}
              {translate("Exact alcohol content unknown.")}
            {/if}
            {translate("Check the label.")}
          </p>
        {/if}
        {#if i.preparedMl}<p class="notice">
            {translate("Makes")}
            {amount({ qty: i.preparedMl, unit: "ml" })}
            {translate("after dilution.")}
            {#if i.qty && !i.sizeConflict}
              {translate("Price per litre refers to concentrate.")}
            {:else}
              {translate("Bottle volume unknown. Showing pack price only.")}
            {/if}
          </p>{/if}
        {#if i.weightBasis}<p class="notice">
            {#if i.weightBasis === "drained"}
              {i.totalWeightG}
              {translate("g total ·")}
              {i.qty}
              {translate("g drained. Unit price and list use drained weight.")}
            {:else if i.weightBasis === "retailer"}
              {i.totalWeightG}
              {translate("g total. The store bases its unit price on")}
              {i.qty}
              {translate("g. The list uses this weight.")}
            {:else}
              {translate("The store reports")}
              {i.totalWeightG}
              {translate("g. Drained weight unknown. Showing pack price only.")}
            {/if}
          </p>{/if}
        {#if i.stale}<p class="notice">
            {translate("Older price from")}
            {date(i.sourceDay)}{translate(
              ". Check in store. Excluded from basket calculations.",
            )}
            {#if !portable && i.codes.length === 1 && validCode(i.codes[0]) && !localCode(i.codes[0]) && !i.localCodes?.includes(i.codes[0])}
              <button
                class="pill"
                onclick={() => {
                  const code = i.codes[0];
                  dismiss();
                  search(code);
                }}
              >
                {translate("Find same barcode")}
              </button>
            {/if}
          </p>{/if}
        {#if i.reportedMeasure && i.sizeConflict}<p class="notice">
            {translate("Wolt reports")}
            {amount(i.reportedMeasure)}{translate(
              ". Uncertain quantity. Unit price omitted. Check the label.",
            )}
          </p>
        {:else if i.reportedMeasure && i.sizeSource === "volume-gtin"}<p>
            {translate("Wolt reports")}
            {amount(i.reportedMeasure)}{translate(". We use")}
            {amount({ qty: i.qty, unit: i.unit })}
            {translate("total from another store with the same barcode.")}
          </p>
        {:else if i.ratePack && i.sizeConflict}<p class="notice">
            {translate(
              "Store quantity and unit price disagree. Check pack size in store.",
            )}
          </p>
        {:else if i.sizeConflict}<p class="notice">
            {translate(
              "Conflicting pack sizes. Check the label before comparing.",
            )}
          </p>{/if}
        {#if i.packSource && !i.sizeConflict}<p>
            {i.packCount}
            {translate("per pack ·")}
            {amount({ qty: i.qty, unit: i.unit })}
            {translate("total.")}
            {#if i.packSource === "sku-rate"}
              {translate(
                "Count calculated from total quantity and checked against the unit price.",
              )}
            {:else if i.packSource === "gtin-rate"}
              {translate("Quantity checked against barcode and unit price.")}
            {:else if i.packSource === "photo-rate"}
              {translate(
                "Count verified against the store photo and unit price.",
              )}
            {/if}
          </p>
        {:else if i.reportedUnitMl && !i.sizeConflict}<p>
            {translate("Store lists")}
            {i.reportedUnitMl}
            {translate(
              "ml each. Other stores share this barcode. Check the count.",
            )}
          </p>{/if}
        {#if i.scheduled}<p class="notice">
            {translate("Scheduled price from")}
            {date(i.starts)}{translate(". Check in store.")}
          </p>{/if}
        {#if i.upcoming}<p class="notice">
            {translate("Upcoming offer · Starts")}
            {date(i.starts)}
          </p>{/if}
        {#if i.listedVariant}
          <p>
            {i.picturedVariant
              ? translate("Variant pictured in flyer.")
              : translate("Variant listed in the app.")}
            {translate("Check local availability.")}
          </p>
        {:else if i.picturedVariant}
          <p class="notice">
            {translate("Flyer shows")}
            {i.picturedVariant}{translate(
              ". Multiple variants included. Check the pack in store.",
            )}
          </p>
        {/if}
        {#if i.source === "coop-member" || i.source === "netto-plus"}<p>
            {sourceName(i, data.stores)}
            {translate("· From")}
            {date(i.starts)}{translate(". Check variant and pack in store.")}
          </p>
        {:else if i.flyer}<p>
            {translate("Flyer via")}
            {sourceName(i, data.stores)}
            {translate("· From")}
            {date(i.starts)}{translate(". Check variant and pack in flyer.")}
          </p>{:else if coop.includes(i.store)}<p>
            {translate(
              "Selected offer. Check variants, terms and date in the flyer.",
            )}
          </p>{/if}
        {#if i.storeNotice}<p class="notice">{i.storeNotice}</p>{/if}
        {#if i.machineRead}<small>
            {translate(
              "Automatically extracted. Check price and terms on page",
            )}
            {i.flyerPage}.
          </small>{/if}
        {#if i.variableWeight}<small>
            {translate("Variable weight. Final price depends on pack.")}
          </small>{/if}
        {#if i.online || onlineStores.includes(i.store)}<p>
            {translate("Online price before delivery and fees.")}
            {#if recentStock(i, day)}
              <br /><span class="bundle">{stockLabel(i.stock)}</span> · {date(
                i.stock.day,
              )}
            {:else if i.store === "bilkatogo"}
              {translate("Check stock at your pickup location.")}
            {/if}
          </p>{/if}
        {#if i.preorder}<p class="notice">
            {translate("Preorder. Arrange pickup or delivery with the store.")}
          </p>{/if}
        <div class="row">
          <div>
            <h2>{i.fromPrice ? translate("From ") : ""}{money(i.price)} kr.</h2>
            {unit(i)}
            {i.deposit
              ? " + " + money(i.deposit) + translate(" kr. deposit")
              : ""}
          </div>
          {#if !i.member || settings.member}{@render step(i)}{/if}
        </div>
        {#if i.minimumUnits}
          <p>
            {translate("Minimum purchase of")}
            {i.minimumUnits}
            {translate("units. Store lists")}
            {money(i.listedUnitPrice)}
            {translate("kr. each incl. deposit. Total")}
            {money(i.price + i.deposit)}
            {translate("kr. incl. deposit.")}
          </p>
        {:else if i.depositIncluded}
          <p>
            {translate("Store shows")}
            {money(i.price + i.deposit)}
            {translate("kr. incl. deposit. We show the deposit separately.")}
          </p>
        {:else if i.depositSource === "no-dk-pant"}
          <p>
            {translate("Sold without a Danish deposit according to the store.")}
          </p>
        {:else if i.expectedDeposit}
          <p class="notice">
            {translate("Check deposit at checkout. Store lists")}
            {money(i.deposit)}
            {translate("kr. Packaging suggests")}
            {money(i.expectedDeposit)}
            {translate("kr. Basket uses the store amount.")}
          </p>
        {:else if i.depositSource === "pant-rate"}
          <small>
            {translate(
              "Deposit estimated from packaging and count. Check at checkout.",
            )}
          </small>
        {/if}
        {#if i.memberOffer && index[i.memberOffer.id]}
          <button
            class="alt-evidence"
            onclick={() => show("details", index[i.memberOffer.id])}
          >
            {i.memberOffer.program} · {money(i.memberOffer.price)}
            {translate("kr. with app")}
            <ChevronRight size={16} />
          </button>
        {:else if i.publicOffer && index[i.publicOffer.id]}
          <button
            class="alt-evidence"
            onclick={() => show("details", index[i.publicOffer.id])}
          >
            {translate("Without app ·")}
            {money(i.publicOffer.price)} kr.
            <ChevronRight size={16} />
          </button>
        {/if}
        {#if i.flyerChoices?.length}
          <label class="ad-choice">
            <span>{translate("Offer variants")}</span>
            <select
              value={i.id}
              onchange={(e) => show("details", index[e.currentTarget.value])}
            >
              {#if !i.listedVariant}<option value={i.id} disabled>
                  {translate("Choose variant")}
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
            {translate("Crate and bottle deposits may apply. Amount unknown.")}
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
              {translate(indication?.label) || translate("View price history")}
            </span>
            {#if indication || i.drops?.window_365_ends === day}<small>
                {#if indication}{translate("1 year · Median")}
                  {money(indication.mid)} kr.{/if}
                {#if i.drops?.window_365_ends === day && !i.stale}<span
                    class="low-usual"
                  >
                    {translate("Typical discounted price ·")}
                    {money(i.drops.typical_low)} kr.
                  </span>{/if}
              </small>{/if}
            <ChevronDown size={16} />
          </button>
        {/if}
        {#if i.drops?.estimate && i.drops.window_365_ends === day && !i.stale}
          <button class="estimate-link" onclick={scrollHistory}>
            {translate("Estimate · Possible price drop")}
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
            {translate("More history for possible match at")}
            {data.stores[i.store]}
            <ChevronRight size={16} />
          </button>
        {/if}
        {#if i.bestBefore}<p class="notice">
            {translate("Best before")}
            {date(i.bestBefore)}{translate(
              ". Check date and conditions with store.",
            )}
          </p>{/if}
        {#if i.discountThreshold}<p>
            {translate("Quantity discount from")}
            {i.discountThreshold}
            {translate("units. Discount unknown. Basket uses single price.")}
          </p>{/if}
        {#if i.member}
          <p class="notice">
            {translate("Member price.")}
            {i.memberProgram
              ? translate("Requires ") + i.memberProgram + translate(" app.")
              : i.source === "coop-member"
                ? translate("Requires Coop membership.")
                : i.source === "netto-plus"
                  ? translate("Requires Netto+ app.")
                  : translate("Membership required.")}
            {#if !settings.member}
              <button class="pill" onclick={() => (settings.member = true)}>
                {translate("Include member prices")}
              </button>
            {/if}
          </p>
        {/if}
        {#if i.bundle}<p class="bundle">
            {i.bundle.count}
            {translate("for")}
            {money(i.bundle.price)} kr. · {money(
              i.bundle.price / i.bundle.count,
            )}
            {translate("kr. each when buying")}
            {i.bundle.count}
          </p>{/if}
        {#if i.otherObservation}<small>
            {translate("Another source, Madpris, showed")}
            {money(i.otherObservation.price)}
            {translate("kr. on")}
            {date(i.otherObservation.day)}{translate(
              ". Prices may vary locally.",
            )}
          </small>{/if}
        {#if i.fromPrice}<small>
            {translate(
              "Starting price · Choose variant in store to see exact price.",
            )}
          </small>{/if}
        {#if i.limitEvidence}
          <p>
            {translate(
              "A flyer with matching name, size and price specifies a limit of",
            )}
            {i.limit}
            {translate("units. Basket applies this limit through")}
            {date(i.limitEvidence.through)}{translate(
              ". Check variant and terms.",
            )}
          </p>
          {#if index[i.limitEvidence.id]}
            <button
              class="alt-evidence"
              onclick={() => show("details", index[i.limitEvidence.id])}
            >
              {translate("View flyer offer")}
              <ChevronRight size={16} />
            </button>
          {/if}
        {:else if i.limit}<p>
            {translate("Max.")}
            {i.limit}
            {translate("at this price.")}
            {i.over
              ? translate("Then ") + money(i.over) + translate(" kr. each")
              : ""}
          </p>{/if}
        {#if i.ends && i.ends < "2099"}<p>
            {translate("Recorded at")}
            {date(i.ends)}
          </p>{/if}
        {#each i.future || [] as f}<p>
            {translate("From")}
            {date(f.day)} · {money(f.price)} kr.
          </p>{/each}
        {#if i.flyerLink || i.machineRead}<a
            href={i.flyerLink || i.link}
            target="_blank"
            rel="noreferrer"
          >
            {translate("See page")}
            {i.flyerPage}
            {translate("in flyer ↗")}
          </a>
        {:else if i.link}<a href={i.link} target="_blank" rel="noreferrer">
            {i.shelfLink
              ? translate("View store shelf")
              : i.link.startsWith("https://etilbudsavis.dk/")
                ? "eTilbudsavis"
                : i.source === "tilbudsugen"
                  ? translate("View offer")
                  : translate("Visit store")} ↗
          </a>{/if}
        {#if i.flyer && !i.upcoming && weeklyFlyers[i.store]}
          <p>
            <a href={weeklyFlyers[i.store]} target="_blank" rel="noreferrer">
              {translate("This week’s flyer at")}
              {data.stores[i.store]} ↗
            </a>
          </p>
        {/if}
        {#key i.id}
          {#if !portable && !i.variantConflict && !i.groupOffer && !i.variants && !i.sizeConflict && i.codes.some((code) => validCode(code) && !localCode(code) && !i.localCodes?.includes(code))}
            <FoodLabel item={i} {date} />
          {/if}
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
          {translate("Source ·")}
          {sourceName(i, data.stores)}
          {i.codeSource === "madpris-sku"
            ? translate(" · Barcode from Madpris")
            : ""}
        </p>
        <small>{i.codes.join(" · ") || i.id}</small>
        {#if i.packLabels?.length}
          <small>
            {translate("Packaging and variant ·")}
            {#each i.packLabels as label, n}
              {n ? " · " : ""}
              <a href={label.url} target="_blank" rel="noreferrer">
                {label.source} (PDF)
              </a>
            {/each}
          </small>
        {/if}
        {#if i.possibleCodes?.length}<small>
            {translate("Possible barcode ·")}
            {i.possibleCodes.join(" · ")}{translate(
              ". Matched by name, brand and size.",
            )}
          </small>{/if}
        {#if i.name !== lineTitle(i)}<small>{i.name}</small>{/if}
        {#key i.id}<OfferReport item={i} {day} />{/key}
        {#if i.choiceSource}<small>Variant · {i.choiceSource}</small>{/if}
        {#if i.variantLink}<small>
            <a href={i.variantLink} target="_blank" rel="noreferrer">
              {translate("View variant on Tilbudsugen ↗")}
            </a>
          </small>{/if}
      </div>
    </div>
  {/if}
</dialog>
