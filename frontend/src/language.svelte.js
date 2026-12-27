import english from "./en.json";

const key = "ps-language";
export const language = $state({ preference: "auto", current: "da" });

function apply() {
  const preferred = navigator.languages?.length
    ? navigator.languages
    : [navigator.language];
  const supported = preferred
    .map((s) => s?.toLowerCase().split("-")[0])
    .find((s) => s === "da" || s === "en");
  language.current =
    language.preference === "auto" ? supported || "en" : language.preference;
  document.documentElement.lang = language.current;
}

export function startLanguage() {
  try {
    const saved = localStorage.getItem(key);
    if (saved === "da" || saved === "en") language.preference = saved;
  } catch {}
  apply();
  window.addEventListener("languagechange", apply);
  return () => window.removeEventListener("languagechange", apply);
}

export function chooseLanguage(value) {
  language.preference = value;
  apply();
  try {
    if (value === "auto") localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {}
}

export function translate(text) {
  if (language.current === "da" || !text) return text;
  const label = text.trim();
  return Object.hasOwn(english, label)
    ? text.replace(label, english[label])
    : text;
}
export const dateLocale = () => (language.current === "en" ? "en-GB" : "da-DK");
