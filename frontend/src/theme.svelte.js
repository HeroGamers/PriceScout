const key = "ps-theme";
export const theme = $state({ preference: "auto" });

function apply(dark) {
  const mode =
    theme.preference === "auto" ? (dark ? "dark" : "light") : theme.preference;
  document.documentElement.dataset.theme = mode;
  const tint = document.querySelector('meta[name="theme-color"]');
  if (tint)
    tint.content = getComputedStyle(document.documentElement).backgroundColor;
}

export function startTheme() {
  const system = matchMedia("(prefers-color-scheme: dark)");
  const update = () => apply(system.matches);
  function restore() {
    try {
      const saved = localStorage.getItem(key);
      theme.preference = saved === "light" || saved === "dark" ? saved : "auto";
    } catch {}
    update();
  }
  const sync = (event) => {
    if (event.key === key || event.key === null) restore();
  };
  restore();
  system.addEventListener("change", update);
  window.addEventListener("storage", sync);
  return () => {
    system.removeEventListener("change", update);
    window.removeEventListener("storage", sync);
  };
}

export function chooseTheme(value) {
  theme.preference = value;
  apply(matchMedia("(prefers-color-scheme: dark)").matches);
  try {
    if (value === "auto") localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {}
}
