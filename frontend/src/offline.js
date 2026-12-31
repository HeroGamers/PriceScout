// Download personal state entirely in the browser. The server sees a request
// for the same generic HTML file as a shopper with an empty basket.
export function personalized(html, values, stamp = Date.now().toString(36)) {
  const marker = "<!--pricescout-preferences-->";
  if (!html.includes(marker))
    throw Error("The offline copy has changed. Reload the page.");
  const data = JSON.stringify({ stamp, values })
    .replaceAll("<", "\\u003c")
    .replaceAll(">", "\\u003e")
    .replaceAll("&", "\\u0026");
  return html.replace(
    marker,
    () => "<script>window.portablePrefs=" + data + "</script>",
  );
}
export async function downloadOffline(values) {
  const res = await fetch("/offline.html", { cache: "no-store" });
  if (!res.ok) throw Error();
  const file = personalized(await res.text(), values);
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([file], { type: "text/html;charset=utf-8" }),
  );
  a.download = "PriceScout.html";
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}
