import { build } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { writeFileSync } from "node:fs";
const [{ output }] = await build({
  configFile: false,
  plugins: [svelte()],
  define: { "process.env.NODE_ENV": '"production"' },
  build: {
    write: false,
    lib: {
      cssFileName: "portable",
      entry: "src/portable.js",
      name: "PriceScout",
      formats: ["iife"],
    },
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
});
const js = output
  .find((x) => x.type === "chunk")
  .code.replace(/<\/script/gi, "<\\/script");
const css = output.find((x) => x.fileName.endsWith(".css")).source;
writeFileSync(
  ".svelte-kit/staged/portable.template",
  `<!doctype html><html lang="da"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src blob: data:; media-src blob:; worker-src blob:; base-uri 'none'"><meta name="viewport" content="width=device-width, initial-scale=1"><style>${css}</style><body><!--pricescout-preferences--><script>window.portableCommunity="__COMMUNITY__";window.portableCatalogue="__SNAPSHOT__"</script><div id="app"></div><script>${js}</script></body></html>`,
);
