export const numericCode = (code) => /^(?:\d{8}|\d{12,14})$/.test(code);
export function validCode(code) {
  if (!numericCode(code) || /^0+$/.test(code)) return false;
  return (
    [...code]
      .reverse()
      .reduce((s, d, j) => s + Number(d) * (j % 2 ? 3 : 1), 0) %
      10 ===
    0
  );
}
export function localCode(code) {
  return /^.(?:02|04|2)/.test(code.padStart(14, "0"));
}
export async function checkCode(code, signal, refresh = false) {
  if (!validCode(code) || localCode(code)) throw Error("Ugyldig stregkode.");
  for (let n = 0; n < 6; n++) {
    const r = await fetch("/api/v1/checks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(refresh ? { code, refresh } : { code }),
      signal,
    });
    if (!r.ok) throw Error("Opslaget mislykkedes.");
    const result = await r.json();
    if (result.status !== "pending") return result;
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  return { status: "pending", items: [] };
}
