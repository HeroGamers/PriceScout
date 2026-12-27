// Clients may still need lazy chunks from an earlier version. Publish the
// entry point last, and never wipe the live directory during a build.
import {
  cpSync,
  mkdirSync,
  renameSync,
  readdirSync,
  readFileSync,
  writeFileSync,
} from "node:fs";
const stage = ".svelte-kit/staged";
// /docs must also work on the LAN without a public CDN or a validator.
mkdirSync(stage + "/swagger", { recursive: true });
for (const name of [
  "swagger-ui-bundle.js",
  "swagger-ui-bundle.js.LICENSE.txt",
  "swagger-ui.css",
  "NOTICE",
  "LICENSE",
]) {
  cpSync("node_modules/swagger-ui-dist/" + name, stage + "/swagger/" + name);
}
// This local FastAPI route only exists after prerendering. Start fetching the
// snapshot alongside the application code on the first LAN navigation.
const entry = stage + "/index.html";
writeFileSync(
  entry,
  readFileSync(entry, "utf8").replace(
    "<head>",
    '<head><link rel="preload" href="/api/v1/catalog?compact=true" as="fetch" crossorigin="anonymous">',
  ),
);
mkdirSync("build", { recursive: true });
for (const name of readdirSync(stage)) {
  if (name !== "index.html" && name !== "portable.template")
    cpSync(stage + "/" + name, "build/" + name, { recursive: true });
}
for (const name of ["portable.template", "index.html"])
  renameSync(stage + "/" + name, "build/" + name);
