// When replaying a dated snapshot, match the day used by the test API.
export async function replayDay(page) {
  if (process.env.TEST_DAY)
    await page.clock.setFixedTime(
      new Date(process.env.TEST_DAY + "T12:00:00Z"),
    );
}

// Keep browser scenarios independent of image CDNs, including server-side downloads.
export async function skipImages(page, locale = "da-DK") {
  await replayDay(page);
  if (locale)
    await page.addInitScript((lang) => {
      Object.defineProperty(navigator, "languages", { value: [lang] });
      // Danish scenarios explicitly opt in. Pass null to test a fresh visit.
      if (lang.startsWith("da")) {
        const key =
          location.protocol === "file:"
            ? "ps-offline-base-language"
            : "ps-language";
        localStorage.setItem(key, "da");
      }
    }, locale);
  await page.route("https://**", (r) => r.abort());
  await page.route("**/api/v1/photos/**", (r) => r.abort());
}
