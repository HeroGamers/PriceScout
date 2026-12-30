// Regenerate the shared 1200 x 630 preview with node social-card.mjs.
import { readFile } from "node:fs/promises";
import { chromium } from "playwright";

const icon = await readFile("static/icon.svg", "utf8");
const font = await readFile(
  "node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2",
  "base64",
);
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || "/run/current-system/sw/bin/chromium",
});
try {
  const page = await browser.newPage({
    viewport: { width: 1200, height: 630 },
  });
  await page.setContent(`<!doctype html>
    <style>
      @font-face { font-family: Inter; src: url(data:font/woff2;base64,${font}); }
      body { background:#062e27; color:#f2fff9; margin:0; font-family:Inter; }
      header { display:flex; align-items:center; gap:24px; padding:90px 80px 26px; font-size:86px; letter-spacing:-5px; font-weight:850; }
      header svg { width:106px; height:106px; transform:rotate(-7deg); }
      p { margin:0 84px; font-size:44px; line-height:1.26; letter-spacing:-1.6px; font-weight:540; }
      strong { color:#91f5d6; font-weight:700; }
      .chart { position:absolute; bottom:0; left:0; }
    </style>
    <header>${icon}PriceScout</header>
    <p>Search and <strong>compare prices</strong><br>for everyday goods across stores.</p>
    <svg class="chart" width="1200" height="630">
      <defs>
        <linearGradient id="fill" x2="0" y2="1">
          <stop stop-color="#35e4ac" stop-opacity=".36"/>
          <stop offset="1" stop-color="#35e4ac" stop-opacity=".04"/>
        </linearGradient>
        <pattern id="grid" width="60" height="60" patternUnits="userSpaceOnUse">
          <circle cx="30" cy="30" r="2" fill="#9be5cb" opacity=".22"/>
        </pattern>
      </defs>
      <path d="M0 400H730V0H1200V630H0Z" fill="url(#grid)"/>
      <path d="M-5 516H144V472H332V541H463V491H660V420H799V338H908V218H1040V438H1210V655H-5" fill="url(#fill)" stroke="#82f7ce" stroke-width="9" stroke-linejoin="round"/>
      <circle cx="1040" cy="438" r="49" fill="#82f7ce" opacity=".2"/>
      <circle cx="1040" cy="438" r="20" fill="#062e27" stroke="#82f7ce" stroke-width="10"/>
    </svg>`);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: "static/social.png" });
} finally {
  await browser.close();
}
