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
import { createHash } from "node:crypto";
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
// Load OCR only after choosing a receipt photo. No third-party worker, CDN,
// persistent training cache or receipt images in the PWA shell.
const reader = stage + "/receipt-ocr";
mkdirSync(reader, { recursive: true });
for (const name of ["worker.min.js", "worker.min.js.LICENSE.txt"]) {
  cpSync("node_modules/tesseract.js/dist/" + name, reader + "/" + name);
}
for (const name of ["tesseract.js", "tesseract.js-core"]) {
  cpSync(
    "node_modules/" +
      name +
      "/LICENSE" +
      (name === "tesseract.js" ? ".md" : ""),
    reader + "/" + name + "-LICENSE.txt",
  );
}
for (const variant of ["", "-simd", "-relaxedsimd"]) {
  const name = "tesseract-core" + variant + "-lstm.wasm.js";
  cpSync("node_modules/tesseract.js-core/" + name, reader + "/" + name);
}
cpSync(
  "node_modules/@tesseract.js-data/dan/4.0.0_best_int/dan.traineddata.gz",
  reader + "/dan.traineddata.gz",
);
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
const shell = [
  "/index.html",
  "/icon.svg",
  "/icon-192.png",
  "/icon-512.png",
  "/manifest.webmanifest",
  ...readdirSync(stage + "/_app/immutable", { recursive: true })
    .filter((name) => /\.(js|css|woff2|svg)$/.test(name))
    .sort()
    .map((name) => "/_app/immutable/" + name.replaceAll("\\", "/")),
];
const hash = createHash("sha256");
for (const path of shell) hash.update(path).update(readFileSync(stage + path));
writeFileSync(
  stage + "/worker.js",
  "self.release=" +
    JSON.stringify(hash.digest("hex")) +
    ";\n" +
    "self.shell=" +
    JSON.stringify(shell) +
    ";\n" +
    readFileSync("src/worker.js", "utf8"),
);
mkdirSync("build", { recursive: true });
for (const name of readdirSync(stage)) {
  if (name !== "index.html" && name !== "portable.template")
    cpSync(stage + "/" + name, "build/" + name, { recursive: true });
}
for (const name of ["portable.template", "index.html"])
  renameSync(stage + "/" + name, "build/" + name);
