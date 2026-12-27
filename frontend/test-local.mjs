// Keep browser scenarios independent of image CDNs, including server-side downloads.
export async function skipImages(page) {
  await page.route("https://**", (r) => r.abort());
  await page.route("**/api/v1/photos/**", (r) => r.abort());
}
