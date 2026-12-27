// Keep browser scenarios independent of image CDNs, including server-side downloads.
export async function skipImages(page, locale = "da-DK") {
  if (locale)
    await page.addInitScript(
      (lang) =>
        Object.defineProperty(navigator, "languages", { value: [lang] }),
      locale,
    );
  await page.route("https://**", (r) => r.abort());
  await page.route("**/api/v1/photos/**", (r) => r.abort());
}
