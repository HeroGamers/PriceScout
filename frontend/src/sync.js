// Capability tokens stay in the fragment (invitations) or this browser.
// Send only in a header to the same-origin API, never a request URL.
export function newToken() {
  return Array.from(crypto.getRandomValues(new Uint8Array(32)), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
}

export async function exchange(path, token, body, signal) {
  const response = await fetch("/api/v1/" + path, {
    method: "POST",
    mode: "same-origin",
    redirect: "error",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      "X-PriceScout-Token": token,
    },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok)
    throw Object.assign(new Error("Sync failed"), { status: response.status });
  return response.json();
}
