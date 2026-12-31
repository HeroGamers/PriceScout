import { asOf } from "./calendar.js";
import { addRow, registers } from "./catalogue.js";
import { searchKey } from "./search.js";

function stage(day) {
  const table = registers();
  const available = [],
    later = [];
  function add(rows) {
    const active = asOf(rows, [], day);
    for (const row of active.available) {
      addRow(table, row);
      available.push(row);
    }
    for (const row of active.later) {
      row.key = searchKey(row);
      table.byId[row.id] = row;
      later.push(row);
    }
  }
  return { day, table, available, later, add };
}

export function prepare(data, day) {
  const ready = stage(day);
  ready.add(data.items);
  ready.add(data.upcoming || []);
  return ready;
}

// Split at real LF only. Labels, URLs and histories are JSON-escaped. Decode
// across byte boundaries so a Danish letter may span two network packets.
export async function* lines(stream) {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const reader = stream.getReader();
  let carry = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const parts = decoder.decode(value, { stream: true }).split("\n");
      if (parts.length === 1) {
        carry += parts[0];
        continue;
      }
      yield carry + parts[0];
      for (let j = 1; j < parts.length - 1; j++) yield parts[j];
      carry = parts.at(-1);
    }
    carry += decoder.decode();
    if (carry) yield carry;
  } finally {
    reader.releaseLock();
  }
}

function pause() {
  // A boosted scheduler.yield() continuation can repeatedly run ahead of
  // pending fetch callbacks, including the small shared-product preview.
  if (globalThis.scheduler?.postTask)
    return globalThis.scheduler.postTask(() => {});
  return new Promise((resolve) => setTimeout(resolve, 0));
}

// Parse and index in small batches as bytes arrive. Only hand over a complete
// result. An interrupted update leaves the current index and basket intact.
export async function readSnapshot(response, day, onProgress = () => {}) {
  if (!response.body?.getReader) {
    const data = await response.json();
    return { data, ready: prepare(data, day) };
  }
  let data;
  const ready = stage(day);
  let more = true,
    closed = false,
    previous = 0;
  let start = performance.now();
  for await (const line of lines(response.body)) {
    if (!data) {
      // The uncompressed shape is also accepted from old, single-line exports.
      if (!line.endsWith(',"items":[')) {
        const original = JSON.parse(line);
        return { data: original, ready: prepare(original, day) };
      }
      data = JSON.parse(line + "]}");
      if (!Number.isSafeInteger(data.itemCount) || data.itemCount <= 0)
        throw Error("Invalid catalogue size");
      continue;
    }
    if (!more) {
      if (line !== "]}" || closed) throw Error("Invalid catalogue trailer");
      closed = true;
      continue;
    }
    more = line.endsWith(",");
    const batch = JSON.parse("[" + (more ? line.slice(0, -1) : line) + "]");
    if (!batch.length || data.items.length + batch.length > data.itemCount)
      throw Error("Invalid catalogue block");
    ready.add(batch);
    data.items.push(...batch);
    if (performance.now() - start > 16) {
      const percent = Math.floor((100 * data.items.length) / data.itemCount);
      if (percent > previous) {
        onProgress(percent);
        previous = percent;
      }
      await pause();
      start = performance.now();
    }
  }
  if (!closed || data.items.length !== data.itemCount)
    throw Error("Incomplete catalogue");
  ready.add(data.upcoming || []);
  return { data, ready };
}
