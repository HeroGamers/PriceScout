// Private collector entry point. This file is never part of the static site.
import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { generateVAPIDKeys, sendNotification } from "web-push";
import { prepare } from "./src/snapshot.js";
import { alertDevice } from "./src/alertEngine.js";

async function main() {
  if (process.argv[2] === "keys") return generateVAPIDKeys();
  if (process.argv[2] !== "deliver") throw Error();
  const { file, day, devices, vapid } = JSON.parse(readFileSync(0, "utf8"));
  const data = JSON.parse(gunzipSync(readFileSync(file)));
  if (data.day !== day || !data.items.length) throw Error();
  const active = prepare(data, day);
  const results = [];
  let next = 0;
  async function run() {
    while (next < devices.length) {
      const index = next++;
      try {
        results[index] = await alertDevice(
          devices[index],
          active,
          vapid,
          sendNotification,
        );
      } catch {
        results[index] = { retry: true };
      }
    }
  }
  await Promise.all(Array.from({ length: 4 }, run));
  return results;
}
main()
  .then((result) => process.stdout.write(JSON.stringify(result)))
  .catch(() => {
    process.exitCode = 1;
  });
