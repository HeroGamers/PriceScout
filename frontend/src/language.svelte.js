import danish from "./da.json";

let key = "ps-language";
let initial = "en";
export const language = $state({ preference: "en", current: "en" });
const supportedChoice = (value) => ["en", "da", "auto"].includes(value);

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

export function startLanguage(prefix = "ps-", preference = "en") {
  key = prefix + "language";
  initial = supportedChoice(preference) ? preference : "en";
  function restore() {
    let saved;
    try {
      saved = localStorage.getItem(key);
    } catch {}
    language.preference = supportedChoice(saved) ? saved : initial;
    apply();
  }
  const sync = (event) => {
    if (event.key === key || event.key === null) restore();
  };
  restore();
  window.addEventListener("languagechange", apply);
  window.addEventListener("storage", sync);
  return () => {
    window.removeEventListener("languagechange", apply);
    window.removeEventListener("storage", sync);
  };
}

export function chooseLanguage(value) {
  if (!supportedChoice(value)) return;
  language.preference = value;
  apply();
  try {
    if (value === initial) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {}
}

export function translate(text) {
  if (language.current === "en" || !text) return text;
  const label = text.trim();
  return Object.hasOwn(danish, label)
    ? text.replace(label, () => danish[label])
    : text;
}
export const dateLocale = () => (language.current === "en" ? "en-GB" : "da-DK");
