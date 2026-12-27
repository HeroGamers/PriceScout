import { skipImages } from "./test-local.mjs";
import { chromium } from "playwright";
import assert from "node:assert/strict";
import regional from "../shared/dk-wolt-branches.json" with { type: "json" };
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
  args: ["--no-sandbox"],
});
try {
  const base = process.env.TEST_URL || "http://127.0.0.1:8765";
  const p = await browser.newPage({
    viewport: { width: 360, height: 800 },
    hasTouch: true,
  });
  const errors = [];
  p.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  p.setDefaultTimeout(16000);
  await skipImages(p);
  const barcode = "5741000119037";
  const api = async (path) => {
    const result = await p.request.get(base + "/api/v1/" + path);
    assert.equal(result.status(), 200);
    return await result.json();
  };
  const national = await api("barcodes/" + barcode);
  assert.ok(national.items.length >= 2 && !national.items.some((i) => i.area));
  const sellers = await api("stores");
  assert.equal(
    (await p.request.get(base + "/api/v1/search?q=cola&area=unknown")).status(),
    422,
  );
  console.log("areas", Object.keys(sellers.areas).length);
  const cityLinks = [];
  for (const [location, spec] of Object.entries(regional)) {
    const branch = "wolt-" + location;
    const store = sellers.stores.find((item) => item.id === branch);
    if (!store) continue; // Only areas with current observations are offered.
    assert.equal(sellers.areas[spec.area]?.branches[branch], spec.name);
    assert.ok(store.current > 0 && store.channels.join(",") === "online");
    const q =
      "search?q=" +
      (spec.chain === "hasle" ? "ris" : "cola") +
      "&stores=" +
      branch;
    const listed = await api(q + "&area=" + spec.area);
    assert.ok(listed.items.length, location);
    assert.ok(
      listed.items.every(
        (r) =>
          r.area === spec.area && r.store === branch && r.channel === "online",
      ),
    );
    assert.equal((await api(q)).total, 0);
    cityLinks.push({ spec, path: listed.items[0].product_path });
  }
  console.log("additional branches verified", cityLinks.length);
  for (const key of ["kobenhavn", "aarhus", "aalborg", "odense"]) {
    const scoped = await api("barcodes/" + barcode + "?area=" + key);
    const localRows = scoped.items.filter((i) => i.area);
    assert.ok(localRows.some((i) => i.store === "wolt-" + key));
    assert.ok(localRows.every((i) => i.area === key));
  }
  for (const [area, branch] of [
    ["herning", "wolt-superbrugsen-hammerum"],
    ["ringsted", "wolt-brugsen-hom"],
    ["kobenhavn", "wolt-meny-borups-alle"],
    ["kobenhavn", "wolt-spar-frederiksberg-alle"],
    ["aarhus", "wolt-spar-risskov"],
    ["aarhus", "spar-risskov-web"],
    ["aalborg", "wolt-spar-saltumvej"],
    ["vejle", "wolt-min-kobmand-daugard"],
    ["kobenhavn", "spar-glostrup-web"],
    ["aalborg", "spar-kastetvej-web"],
    ["kobenhavn", "minkobmand-rodovre-web"],
    ["sonderborg", "minkobmand-blans-web"],
    ["aarhus", "smau"],
    ["kobenhavn", "mxevent"],
    ["kobenhavn", "skafte"],
    ["grindsted", "fadoelslageret"],
  ]) {
    assert.ok(sellers.areas[area]?.branches[branch]);
    const q =
      "search?q=" +
      encodeURIComponent(
        branch === "smau"
          ? "ris"
          : ["mxevent", "skafte", "fadoelslageret"].includes(branch)
            ? "Pepsi Max"
            : "mælk",
      ) +
      "&stores=" +
      branch;
    const listed = await api(q + "&area=" + area);
    assert.ok(listed.items.length);
    assert.ok(
      listed.items.every(
        (i) => i.area === area && i.store === branch && i.channel === "online",
      ),
    );
    for (const suffix of [
      "",
      area === "kobenhavn" ? "&area=aarhus" : "&area=kobenhavn",
      "&area=" + area + "&channel=store",
    ]) {
      assert.equal((await api(q + suffix)).items.length, 0);
    }
  }
  await p.goto(base + "/?q=" + barcode);
  await p.locator("article").first().waitFor();
  const local = p.locator("article").filter({ hasText: "Wolt Market" });
  assert.equal(await local.count(), 0);
  async function select(key) {
    await p.locator("button.region").click();
    await p.getByLabel("Område", { exact: true }).selectOption(key);
    await p.getByRole("button", { name: "Vis varer", exact: true }).click();
  }
  await select("kobenhavn");
  await local.waitFor();
  assert.equal(await local.count(), 1);
  assert.match(await local.innerText(), /København/);
  await local.locator(".product").click();
  const dialog = p.locator("dialog");
  await dialog.getByText(/Lokal pris/).waitFor();
  assert.match(await dialog.innerText(), /Roskildevej/);
  assert.match(await dialog.innerText(), /6,00 kr. pant/);
  await dialog.getByRole("button", { name: "Tilføj til kurv" }).click();
  const link = await p.getByLabel("Varelink").inputValue();
  for (const width of [320, 375, 430, 810, 1440]) {
    await p.setViewportSize({ width, height: 844 });
    assert.ok(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
      "overflow " + width,
    );
    assert.ok(
      await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
      "dialog overflow " + width,
    );
    if (width === 375) await p.screenshot({ path: "/tmp/ps2/local-price.png" });
  }
  await p.getByLabel("Luk", { exact: true }).click();
  await p.waitForURL(/\?q=/);
  await p.reload();
  await local.waitFor();
  assert.match(await local.innerText(), /København/);
  await select("aarhus");
  assert.match(await local.innerText(), /Aarhus/);
  await p.locator("nav button").last().click();
  await p.getByText("Uden for valgt område").waitFor();
  assert.equal(await p.locator(".total").count(), 0);
  await p.goto(base + new URL(link).search);
  await dialog.getByRole("button", { name: "Vælg København" }).click();
  assert.match(await p.locator("button.region").innerText(), /København/);
  const pepsi = "5741000123676";
  const aroundCopenhagen = await api("barcodes/" + pepsi + "?area=kobenhavn");
  const aroundBlans = await api("barcodes/" + pepsi + "?area=sonderborg");
  assert.ok(
    aroundCopenhagen.items.some((i) => i.store === "spar-glostrup-web"),
  );
  assert.ok(
    aroundCopenhagen.items.some((i) => i.store === "minkobmand-rodovre-web"),
  );
  assert.ok(
    aroundCopenhagen.items.every((i) => i.store !== "minkobmand-blans-web"),
  );
  const blans = aroundBlans.items.find(
    (i) => i.store === "minkobmand-blans-web",
  );
  assert.equal(blans.qty, 1500);
  assert.equal(blans.channel, "online");
  await p.setViewportSize({ width: 320, height: 740 });
  await p.goto(base + blans.product_path);
  await dialog.getByRole("button", { name: "Vælg Sønderborg" }).click();
  assert.match(await dialog.innerText(), /Klik & Hent/);
  assert.match(await p.locator("button.region").innerText(), /Sønderborg/);
  assert.ok(
    await p.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth + 1,
    ),
  );
  const longest = cityLinks.sort(
    (a, b) => b.spec.city.length - a.spec.city.length,
  )[0];
  if (longest) {
    await p.goto(base + longest.path);
    await dialog
      .getByRole("button", { name: "Vælg " + longest.spec.city, exact: true })
      .click();
    assert.equal(
      (await p.locator("button.region").innerText()).trim(),
      longest.spec.city,
    );
    for (const width of [320, 365, 390, 721, 960]) {
      await p.setViewportSize({ width, height: 800 });
      assert.ok(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        "page overflow " + width,
      );
      assert.ok(
        await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
        "offer overflow " + width,
      );
      assert.ok(
        await p
          .locator("button.region")
          .evaluate((el) => el.offsetWidth >= 70 && el.offsetHeight <= 50),
        "header " + width,
      );
    }
  }
  assert.deepEqual(errors, []);
  console.log(
    "Cities, shared local link, source deposit and area-specific baskets passed",
  );
} finally {
  await browser.close();
}
