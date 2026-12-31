export const inviteToken = (hash) =>
  /^#live=([a-f0-9]{64})$/.exec(hash)?.[1] || "";
export function listItems(cart, done) {
  const checked = new Set(done);
  return Object.fromEntries(
    Object.entries(cart).map(([id, count]) => [
      id,
      { count, done: checked.has(id) },
    ]),
  );
}
export function cartState(items) {
  const lines = Object.entries(items);
  return {
    cart: Object.fromEntries(lines.map(([id, line]) => [id, line.count])),
    done: lines.filter(([, line]) => line.done).map(([id]) => id),
  };
}
const same = (a, b) => a?.count === b?.count && a?.done === b?.done;
export function unchanged(left, right) {
  return (
    Object.keys(left).length === Object.keys(right).length &&
    Object.keys(left).every((id) => same(left[id], right[id]))
  );
}

// Preserve independent additions, edits and removals. When two shoppers
// change the same line differently, let the shopper resolve just that line.
export function mergeLists(before, local, remote) {
  const items = Object.create(null);
  const conflicts = [];
  for (const id of new Set([
    ...Object.keys(before),
    ...Object.keys(local),
    ...Object.keys(remote),
  ])) {
    const mine = local[id],
      theirs = remote[id];
    let choice = mine;
    if (same(before[id], mine)) choice = theirs;
    else if (!same(theirs, before[id]) && !same(mine, theirs))
      conflicts.push(id);
    if (choice) items[id] = choice;
  }
  return { items, conflicts };
}
export function validSession(record) {
  const token = /^[a-f0-9]{64}$/;
  if (
    !record ||
    !token.test(record.token) ||
    (record.owner && !token.test(record.owner)) ||
    !Number.isSafeInteger(record.revision) ||
    record.revision < 1
  )
    return false;
  if (
    record.conflicts !== undefined &&
    (!Array.isArray(record.conflicts) ||
      !record.conflicts.every(
        (id) =>
          typeof id === "string" &&
          (Object.hasOwn(record.base ?? {}, id) ||
            Object.hasOwn(record.pending ?? {}, id)),
      ))
  )
    return false;
  return [record.base, record.pending].every(
    (items) =>
      items &&
      typeof items === "object" &&
      !Array.isArray(items) &&
      Object.entries(items).every(
        ([id, item]) =>
          /^[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}$/.test(id) &&
          !Object.hasOwn(Object.prototype, id) &&
          Number.isInteger(item?.count) &&
          item.count >= 1 &&
          item.count <= 999 &&
          typeof item.done === "boolean",
      ),
  );
}
